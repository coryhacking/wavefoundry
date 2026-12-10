"""Executable-review event authority, validation, and projection helpers.

Runtime state lives only in a wave's fixed sibling ``events.jsonl``, the sole
machine authority for review evidence. The validator is semantic-fact agnostic:
it does not decide whether a finding is true or approve a wave; it validates
canonical bytes and relationships, derives actionability from the moderator's
finite facts, and renders the rebuildable Markdown current-state view.

There is deliberately no receipt ledger, checkpoint record, or hash chain: a
checksum stored alongside (or inside) the same local log cannot prove that its
own tail was not deleted, so restoring a complete older but internally valid
ledger is not locally detectable. Git or backups are the appropriate optional
historical authority when rollback investigation matters; ordinary corruption,
interruption, and concurrency are covered by canonical parsing, schema and
relationship validation, atomic replacement, cross-process locking, and
idempotent exact replay. Unmarked pre-protocol consumer waves remain prose-only
legacy records and are not rewritten by upgrade.
"""

from __future__ import annotations

import errno
import difflib
import json
import hashlib
import os
import tempfile
import re
import stat
import threading
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import change_doc_checklist
import vocabulary_profile as _vocab  # record markers are vocabulary (wave 1z8mm)
import review_policy  # the pure lane helper is called through the module (wave 1zlu1)
from test_worker_guard import refuse_publication
from operator_identity import LOCAL_USER_SOURCE, local_user_name_problem
from typing import Any, Iterable, Mapping, Sequence
from runtime_lock import (
    RuntimeFileLock,
    RuntimeLockBusy,
    RuntimeLockError,
    process_hold,
    process_hold_guard,
)
from review_policy import (
    GENESIS_RECEIPT_PARENT,
    ProjectLanesConfigError,
    REVIEW_POLICY_RECEIPT_RECORD_TYPE,
    current_policy_receipt,
    derive_receipt_id,
    normalize_wave_review_policy,
    receipt_semantic_fields,
    validate_policy_receipt,
)


_ENV_EPHEMERAL_ARTIFACT_ROOTS = tuple(filter(None, (os.environ.get("TEMP"), os.environ.get("TMP"))))
EPHEMERAL_ARTIFACT_ROOTS = tuple(dict.fromkeys(
    root for root in (
        "/tmp", "/private/tmp", "/var/tmp", "/var/folders",
        tempfile.gettempdir(), os.path.realpath(tempfile.gettempdir()),
        *_ENV_EPHEMERAL_ARTIFACT_ROOTS,
    ) if root
))


def artifact_path_tokens(artifact_or_test_id: str) -> tuple[str, ...]:
    """Extract the evidence grammar's delimited path-like tokens."""
    tokens = []
    for raw in re.split(r"[\s,;]+", artifact_or_test_id):
        token = raw.rstrip(".,;:!?)]}\"'`")
        token = token.lstrip("([{\"'`")
        if token and ("/" in token or "\\" in token or token.startswith("~")
                      or re.match(r"^[A-Za-z]:", token)):
            tokens.append(token)
    return tuple(tokens)


def ephemeral_artifact_tokens(artifact_or_test_id: str) -> tuple[str, ...]:
    """Return ephemeral path tokens; classification is advisory, never validity."""
    ephemeral = []
    for token in artifact_path_tokens(artifact_or_test_id):
        path = token.replace("\\", "/")
        if "scratchpad" in path.casefold().split("/"):
            ephemeral.append(token)
            continue
        for root in EPHEMERAL_ARTIFACT_ROOTS:
            normalized_root = root.replace("\\", "/").rstrip("/")
            candidate = path
            if re.match(r"^[A-Za-z]:", normalized_root) or root in _ENV_EPHEMERAL_ARTIFACT_ROOTS:
                candidate, normalized_root = candidate.casefold(), normalized_root.casefold()
            if candidate == normalized_root or candidate.startswith(normalized_root + "/"):
                ephemeral.append(token)
                break
    return tuple(ephemeral)


PROTOCOL_VERSION = 1


class ProjectPublicationUnavailable(RuntimeError):
    """The project publication boundary could not be owned immediately.

    Wave 1zls7: ``str()`` may carry absolute lock paths for local logs;
    ``detail`` is the path-free reason (repository-relative lock names and the
    cause class) that tool responses show, read through
    :func:`publication_unavailable_detail`.
    """

    def __init__(self, message: str, *, detail: str | None = None) -> None:
        super().__init__(message)
        self.detail = detail


def _lock_cause(exc: BaseException) -> str:
    """The exception class and errno name, without the exception's text."""
    code = errno.errorcode.get(getattr(exc, "errno", None) or 0)
    return f"{type(exc).__name__} {code}" if code else type(exc).__name__


def publication_unavailable_detail(exc: BaseException) -> str:
    """Path-free reason for a publication refusal, for tool responses.

    Never renders ``str(exc)``: the lock messages embed absolute paths.
    """
    detail = getattr(exc, "detail", None)
    if isinstance(detail, str) and detail:
        return detail
    return (
        f"the project publication lock "
        f"({PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()}) could not be owned "
        f"({type(exc).__name__})"
    )
FINDING_SYNTHESIS_MARKER_BEGIN = "<!-- wave:finding-synthesis begin -->"
FINDING_SYNTHESIS_MARKER_END = "<!-- wave:finding-synthesis end -->"
REVIEW_STATUS_MARKER_BEGIN = "<!-- wave:review-status begin -->"
REVIEW_STATUS_MARKER_END = "<!-- wave:review-status end -->"
_LEGACY_FINDING_SYNTHESIS_MARKER_BEGIN = (
    "<!-- waveframework:finding-synthesis begin -->"
)
_LEGACY_FINDING_SYNTHESIS_MARKER_END = (
    "<!-- waveframework:finding-synthesis end -->"
)
# Wave 1tb4z: the `<details>` wrapper survives ONLY on legacy inline-authority
# projections in ARCHIVES, where it collapses an embedded ```jsonl fence of
# machine records in rendered views. External-ledger projections (records in
# events.jsonl) emit a plain italic summary line instead — no HTML in a
# human-first document. Nothing renders the inline form anymore (wave 1to78
# deleted that machinery); the begin constant survives solely so the
# canonicalizer can normalize the legacy `wavefoundry-` class spelling on
# archived bodied blocks without rewriting them.
REVIEW_EVIDENCE_DETAILS_BEGIN = '<details class="wave-review-evidence">'
_LEGACY_REVIEW_EVIDENCE_DETAILS_BEGIN = '<details class="wavefoundry-review-evidence">'
# A BODYLESS details block (summary-close immediately followed by
# details-close, whitespace only) is the retired external-projection form;
# collapse it to the plain line. A bodied inline block always carries the
# jsonl fence between the two closes and is never matched.
_BODYLESS_DETAILS_RE = re.compile(
    r"<details class=\"wave(?:foundry)?-review-evidence\">\s*\n"
    r"<summary>(?P<summary>[^\n]*)</summary>\s*\n\s*</details>"
)
_LEGACY_REVIEW_SUMMARY_RE = re.compile(
    r"Machine review evidence — \d+ records; \d+ runs; "
    r"(?P<findings>\d+) findings; current: "
    r"(?P<current>do_now \d+, maybe_later \d+, dont_do_later \d+, not_issue \d+)"
)
# The adoption-shaped basename is an opaque compatibility ABI: 1.14+ processes
# coordinate on this exact path, so renaming it would silently break same-path
# cross-process serialization during upgrade. The symbol describes what the
# lock actually guards: project-global lifecycle/state publication.
PROJECT_STATE_PUBLICATION_LOCK_REL = Path(
    ".wavefoundry/locks/review-evidence-adoptions.lock"
)
# The lifecycle lock the publication wait probes. These equal
# ``lifecycle_lock.LIFECYCLE_MUTATION_LOCK_REL`` and
# ``LIFECYCLE_MUTATION_LOCK_SENTINEL`` (a test pins it); ``lifecycle_lock``
# imports this module, so importing them here would be a cycle.
_LIFECYCLE_MUTATION_LOCK_REL = Path(".wavefoundry/lifecycle-mutation.lock")
_LIFECYCLE_MUTATION_LOCK_SENTINEL = 1 << 30
EVENTS_FILENAME = "events.jsonl"
REVIEW_EVIDENCE_SOURCE = EVENTS_FILENAME
REVIEW_EVIDENCE_SOURCE_DECLARATION = f"review-evidence-source: {REVIEW_EVIDENCE_SOURCE}"
EVENT_IDENTITY_FIELD = "event_identity"
REQUEST_DIGEST_FIELD = "request_digest"

_WRITE_THREAD_LOCK = threading.RLock()
_WRITE_LOCK_STATE = threading.local()

_MARKER_RE = re.compile(
    r"(?mi)^review-evidence-protocol:\s*`?(?P<version>\d+)`?\s*$"
)
_SOURCE_LINE_RE = re.compile(
    r"(?mi)^review-evidence-source:[ \t]*(?P<source>[^ \t\r\n]+)[ \t]*$"
)
_LIFECYCLE_PREFIX_RE = re.compile(r"^(?P<prefix>[0-9a-z]{5,6})(?:[-\s])")
_SECTION_RE = re.compile(
    r"(?ms)^## Finding Synthesis[ \t\r]*$\n(?P<body>.*?)(?=^##\s|\Z)"
)
_JSONL_FENCE_RE = re.compile(
    r"(?ms)^```jsonl\s*$\n(?P<body>.*?)^```\s*$"
)


def _canonicalize_finding_synthesis_markers(text: str) -> str:
    """Accept legacy projections while emitting only the canonical namespace."""

    text = text.replace(
        _LEGACY_FINDING_SYNTHESIS_MARKER_BEGIN,
        FINDING_SYNTHESIS_MARKER_BEGIN,
    ).replace(
        _LEGACY_FINDING_SYNTHESIS_MARKER_END,
        FINDING_SYNTHESIS_MARKER_END,
    )
    # Wave 1tb4z: collapse the retired bodyless-details external form to the
    # plain summary line, and normalize the legacy class spelling on bodied
    # inline blocks — archives validate as-is, never rewritten on disk.
    text = _BODYLESS_DETAILS_RE.sub(
        lambda m: review_evidence_plain_summary(m.group("summary")), text
    )
    # The former summary exposed record/run bookkeeping. It is equivalent to
    # the current-state-only form when the derived finding/disposition values
    # agree, so archived projections stay valid without a historical rewrite.
    text = _LEGACY_REVIEW_SUMMARY_RE.sub(
        lambda m: f"Machine review state — {m.group('findings')} findings; current: {m.group('current')}",
        text,
    )
    return text.replace(
        _LEGACY_REVIEW_EVIDENCE_DETAILS_BEGIN, REVIEW_EVIDENCE_DETAILS_BEGIN
    )


def review_evidence_plain_summary(summary_text: str) -> str:
    """The external-ledger projection's summary form (wave 1tb4z): plain markdown."""

    return f"*{summary_text}*"


def canonicalize_finding_synthesis_markers(text: str) -> str:
    """Normalize legacy presentation forms for validation without rewriting history."""

    return _canonicalize_finding_synthesis_markers(text)

REVIEW_EVENT_TYPES = ("approval", "finding", "run", "list")
REVIEW_WRITE_EVENT_TYPES = frozenset(REVIEW_EVENT_TYPES[:-1])
REVIEW_LIST_EVENT = REVIEW_EVENT_TYPES[-1]
RUN_KINDS = frozenset(
    {"readiness", "initial_delivery", "repair_start", "reverification", "convergence_checkpoint"}
)
EVIDENCE_PHASES = frozenset({"readiness", "delivery"})
APPROVAL_PHASES = EVIDENCE_PHASES

# Wave 1zyb4 (1zxnx): the council signoff keys are tier-neutral. New approvals
# carry ``council-readiness`` / ``council-delivery``; the earlier spellings stay
# readable forever because ledgers and wave records are never rewritten, so
# every comparison of a signoff key goes through ``canonical_signoff_key``.
# Recorded history is rendered as recorded, never canonicalized.
COUNCIL_READINESS_SIGNOFF_KEY = "council-readiness"
COUNCIL_DELIVERY_SIGNOFF_KEY = "council-delivery"
COUNCIL_SIGNOFF_KEYS = (COUNCIL_READINESS_SIGNOFF_KEY, COUNCIL_DELIVERY_SIGNOFF_KEY)
# The framework's own earlier spellings. ``review_policy`` maps only these in
# its digest copy, so a distribution's extra spellings never change a digest.
BUILTIN_LEGACY_COUNCIL_SIGNOFF_KEYS = {
    "wave-council-readiness": COUNCIL_READINESS_SIGNOFF_KEY,
    "wave-council-delivery": COUNCIL_DELIVERY_SIGNOFF_KEY,
}
# Wave 200ey (change 200ew): plus a distribution's own earlier spellings from
# the vocabulary profile (validated there at import).
LEGACY_COUNCIL_SIGNOFF_KEYS = {
    **BUILTIN_LEGACY_COUNCIL_SIGNOFF_KEYS,
    **_vocab.EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS,
}
# Wave 200ey (change 200ew): the council moderator actor and role are
# ``council-chair``. Approvals recorded under an earlier actor name stay valid
# forever (ledgers are never rewritten), so every council actor comparison
# accepts ``COUNCIL_ACTORS``; new records carry ``COUNCIL_ACTOR`` only.
COUNCIL_ACTOR = "council-chair"
BUILTIN_LEGACY_COUNCIL_ACTORS: tuple[str, ...] = ("wave-council",)
LEGACY_COUNCIL_ACTORS: tuple[str, ...] = tuple(dict.fromkeys(
    actor for actor in (*BUILTIN_LEGACY_COUNCIL_ACTORS, *_vocab.EXTRA_LEGACY_COUNCIL_ACTORS)
    if actor != COUNCIL_ACTOR
))
COUNCIL_ACTORS: tuple[str, ...] = (COUNCIL_ACTOR, *LEGACY_COUNCIL_ACTORS)
# Frozen literal, not derived from the actor: it keeps the earlier keys and a
# distribution's own ``wave-council-<x>`` key council keys forever. No prefix
# is derived from ``COUNCIL_ACTOR``.
_LEGACY_COUNCIL_KEY_PREFIX = "wave-council-"


def is_council_actor(actor: Any) -> bool:
    """True for the council actor under its current or any earlier name."""

    return isinstance(actor, str) and actor in COUNCIL_ACTORS


def canonical_council_actor(actor: Any) -> Any:
    """``COUNCIL_ACTOR`` for any council actor name; ``actor`` unchanged otherwise."""

    return COUNCIL_ACTOR if is_council_actor(actor) else actor


def legacy_council_actor_spellings(actor: Any) -> tuple[str, ...]:
    """Earlier council actor names when ``actor`` is the council actor; else empty.

    Used only to recognize a replay of an event first recorded under an
    earlier actor name (its stored identity hashed that name).
    """

    return LEGACY_COUNCIL_ACTORS if is_council_actor(actor) else ()


def canonical_signoff_key(key: Any) -> str:
    """Map an earlier council key spelling to its current key; identity otherwise."""

    text = str(key) if key is not None else ""
    return LEGACY_COUNCIL_SIGNOFF_KEYS.get(text, text)


def legacy_signoff_key_spellings(key: Any) -> tuple[str, ...]:
    """Earlier spellings that canonicalize to ``key``; empty for other keys.

    Used only to recognize a replay of an approval first recorded under the
    earlier spelling (its stored event identity and request digest hashed that
    spelling). Recorded history is never rewritten.
    """

    canonical = canonical_signoff_key(key)
    return tuple(
        legacy for legacy, current in LEGACY_COUNCIL_SIGNOFF_KEYS.items()
        if current == canonical
    )


def is_council_signoff_key(key: Any) -> bool:
    """True for a council key in any spelling, or a custom ``wave-council-*`` key.

    The frozen prefix rule is kept for distributions that configured their own
    ``wave-council-<x>`` key, so its expected actor is the council actor. A
    distribution's ``EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS`` spellings count too.
    """

    text = str(key) if key is not None else ""
    return (
        text in COUNCIL_SIGNOFF_KEYS
        or text in LEGACY_COUNCIL_SIGNOFF_KEYS
        or text.startswith(_LEGACY_COUNCIL_KEY_PREFIX)
    )


def canonical_approval_claim_id(claim_id: Any) -> str:
    """``approval:<key>`` with the key canonicalized; other claims unchanged."""

    text = str(claim_id) if claim_id is not None else ""
    if not text.startswith("approval:"):
        return text
    return "approval:" + canonical_signoff_key(text.removeprefix("approval:"))


def requires_intent_fit(signoff_key: Any) -> bool:
    """True for the two council keys in any recognized spelling.

    Not ``is_council_signoff_key``: a custom ``wave-council-<x>`` key keeps the
    council actor but is outside the intent verdict (wave 21j63).
    """

    return canonical_signoff_key(signoff_key) in COUNCIL_SIGNOFF_KEYS


def _intent_fit_errors(
    signoff_key: Any,
    approval_phase: Any,
    values: Mapping[str, Any],
    label: str,
    *,
    require_present: bool = True,
) -> list[str]:
    """The intent-verdict rules shared by write and ledger.

    ``require_present`` is False on read: approvals recorded before the
    verdict existed carry no field and stay valid.
    """

    errors: list[str] = []
    if requires_intent_fit(signoff_key):
        allowed = INTENT_FIT_VALUES_BY_PHASE.get(str(approval_phase), INTENT_FIT_VALUES)
        value = values.get(INTENT_FIT_FIELD)
        if INTENT_FIT_FIELD not in values:
            if require_present:
                errors.append(
                    f"{label} for `{signoff_key}` requires evidence `{INTENT_FIT_FIELD}`: "
                    f"one of {', '.join(allowed)} (the worst verdict across every "
                    f"admitted {_vocab.tier_noun('item')} and the {_vocab.tier_noun('container')} Objective)"
                )
        elif value == INTENT_FIT_NOT_ESTABLISHED and value not in allowed:
            errors.append(
                f"{label} for `{signoff_key}` cannot carry `{INTENT_FIT_FIELD}: "
                f"{INTENT_FIT_NOT_ESTABLISHED}`: a plan that will not establish its "
                "intent is not approvable; record a finding instead and repair the plan"
            )
        elif value not in allowed:
            errors.append(
                f"{label} `{INTENT_FIT_FIELD}` must be one of {', '.join(allowed)}"
            )
    elif INTENT_FIT_FIELD in values:
        errors.append(
            f"{label} `{INTENT_FIT_FIELD}` is recorded only on council-readiness "
            "and council-delivery approvals"
        )
    return errors


def _council_approval_phase(key: Any) -> str:
    """Phase a council-or-other signoff key defaults to when none is given."""

    return (
        "readiness"
        if canonical_signoff_key(key) == COUNCIL_READINESS_SIGNOFF_KEY
        else "delivery"
    )


EVIDENCE_STATUSES =frozenset({"executed", "inferred", "unverified", "not_applicable"})
# Change 242k4: a finding may state how its claim was verified in
# `evidence.execution_status`; an omitted status stays `executed`. This map is
# the one source for the per-status meaning. Seed 209's field table row and the
# rendered review-evidence carrier block state each entry verbatim, and tests
# compare both with it.
EXECUTION_STATUS_FIELD = "execution_status"
EXECUTION_STATUS_DEFAULT = "executed"
EXECUTION_STATUS_MEANINGS = {
    "executed": "a command, test, probe or handler call ran, and its result is the observation",
    "inferred": (
        "the actor read code, documents or earlier output, or ran a read-only "
        "search such as `grep` or `code_read`"
    ),
    "unverified": "neither: the claim was not run, and was not read far enough to conclude",
    "not_applicable": (
        "the state or path the claim concerns does not exist, and the record "
        "cites the contract fact that proves it"
    ),
}
EVIDENCE_CLAIM_KINDS = frozenset(
    {"finding", "approval", "dedup", "lane_reassessment", "census"}
)
PROBE_CLASSES = frozenset({"local_safe", "external_or_destructive", "none"})
AUTHORIZATION_STATUSES = frozenset({"authorized", "not_authorized", "not_required"})
VALIDATION_STATUSES = frozenset({"invalid", "conforming", "real"})
SCOPE_RELATIONS = frozenset({"admitted", "adjacent", "outside"})
CONTRACT_RELEVANCES = frozenset({"none", "important_ac", "required_ac", "public_contract"})
TRISTATE = frozenset({False, True, "unverified"})
AUTHORITY_DOMAINS = frozenset(
    {"none", "confidentiality", "integrity", "availability", "privilege", "unverified"}
)
AUTHORITY_DELTAS = frozenset({"none", "low", "material", "critical", "unverified"})
OBSERVABLE_IMPACTS = frozenset({"none", "low", "material", "critical", "unverified"})
CONTAINMENTS = frozenset({"preventive", "impact_bounding", "detect_only", "none", "unverified"})
FIX_RISKS = frozenset({"lower", "comparable", "higher", "unverified"})
OPTIONAL_VALUES = frozenset({"none", "positive", "unverified"})
REPAIR_SCOPE_BOUNDED = TRISTATE
REPAIR_SAFETIES = frozenset({"safe", "unsafe", "unverified"})
BENEFIT_VS_FIX_RISKS = frozenset({"greater", "equal", "less", "unverified"})
REJECTION_BASES = frozenset(
    {"none", "categorical", "insufficient_evidence", "unsupported_reachability", "disproportionate_repair"}
)
# The rejection bases that require a ``promotion_trigger``; every other basis refuses one. The
# trigger travels in a review event's ``evidence`` (wave 22u26, change 22r95).
PROMOTION_TRIGGER_REJECTION_BASES = frozenset(
    {"insufficient_evidence", "unsupported_reachability", "disproportionate_repair"}
)
DISPOSITIONS = frozenset(
    {"do_now", "maybe_later", "dont_do_later", "not_issue", "security_unsettled"}
)
# Wave 22upa (change 22ubf): a real security finding whose attacker reachability or
# authority delta is still `unverified` derives `security_unsettled`, which is NOT
# terminal: it stays `pending` and holds `operator-signoff` withheld until fresh evidence
# settles it or the operator closes it by name (`operator_waived`). Change 230k6 adds an
# `unverified` impact or containment on a record that names an authority domain.
SECURITY_UNSETTLED = "security_unsettled"
# The gate factors whose `unverified` value leaves a real finding unsettled. The first pair
# applies whatever the `authority_domain` (22ubf); the second only when the domain is not
# `none`, so a correctness-only unknown keeps its earlier disposition (change 230k6).
SECURITY_GATE_FACTORS_ANY_DOMAIN = ("attacker_reachability", "authority_delta")
SECURITY_GATE_FACTORS_SECURITY_DOMAIN = ("observable_impact", "containment")
# What the rule before 22ubf derived for a record that now derives `security_unsettled`:
# an open wave accepts either as written (`predates_security_rule`).
PRE_SECURITY_RULE_DISPOSITIONS = frozenset({"maybe_later", "dont_do_later"})
# Dispositions a repair cycle may start on and whose head is terminal only once its repair
# state is `completed` or `operator_waived`.
REPAIR_CHAIN_DISPOSITIONS = frozenset({"do_now", "maybe_later", SECURITY_UNSETTLED})
# The four counts every "Machine review state" line has always carried; the fifth is
# appended only when non-zero so every existing line re-renders byte for byte.
_SUMMARY_DISPOSITIONS = ("do_now", "maybe_later", "dont_do_later", "not_issue")
# The four risk-decision fields are shared by ordinary and security finding waivers.
OPERATOR_CLOSE_WAIVER_FIELDS = ("waiver_id", "waiver_scope", "waiver_reason", "waiver_risk")
DECISION_AUTHORITIES = frozenset({"moderator", "required_specialist", "operator"})
REVIEW_DEPTHS = frozenset({"none", "focused", "full"})
REPAIR_EXECUTION_STATES = frozenset({"not_required", "pending", "completed", "operator_waived"})

FULL_COUNCIL_TRIGGERS = (
    "contract_or_required_ac_semantics_changed",
    "trust_boundary_changed",
    "architecture_or_ownership_changed",
    "cross_component_protocol_or_state_changed",
    "failure_or_readiness_semantics_changed",
)

_RUN_REQUIRED = frozenset(
    {
        "record_type",
        "review_run_id",
        "run_kind",
        "cycle",
        "candidate_finding_ids",
        "source_record_ids",
        "dedup_evidence_id",
    }
)
_RUN_OPTIONAL = frozenset(
    {
        "frozen_boundary",
        "deviation_ids",
        "reopened_finding_ids",
        "verification_context",
        EVENT_IDENTITY_FIELD,
        REQUEST_DIGEST_FIELD,
    }
)

_EVIDENCE_REQUIRED = frozenset(
    {
        "record_type",
        "evidence_record_id",
        "claim_id",
        "claim_kind",
        "required_for_approval",
        "phase",
        "proposition",
        "counterexample_or_failure_condition",
        "execution_status",
        "public_path",
        "command_or_fixture",
        "expected",
        "observed",
        "artifact_or_test_id",
        "adjacent_controls",
        "test_ran_without_unintended_skip",
        "public_path_reached",
        "boundary_values_realistic",
        "assertions_non_vacuous",
        "known_bad_detected",
        "known_bad_detection_method",
        "limitations",
        "safety_and_authorization",
        "probe_class",
        "authorization_status",
        "safe_boundary",
        "unexecuted_remainder_prohibited",
        "universal_claim",
        "verification_context",
    }
)
_EVIDENCE_OPTIONAL = frozenset(
    {
        "approval_phase", "policy_receipt_id", "census", EVENT_IDENTITY_FIELD, REQUEST_DIGEST_FIELD,
        "intent_fit", "small_change_impact", "small_change_content_digest",
    }
)
INTEGRITY_CHECK_BOOLEAN_FIELDS = (
    "test_ran_without_unintended_skip",
    "public_path_reached",
    "boundary_values_realistic",
    "assertions_non_vacuous",
    "known_bad_detected",
)
INTEGRITY_CHECK_METHOD_FIELD = "known_bad_detection_method"
INTEGRITY_CHECK_FIELDS = frozenset(
    (*INTEGRITY_CHECK_BOOLEAN_FIELDS, INTEGRITY_CHECK_METHOD_FIELD)
)
# Wave 21sld (change 21qbb): an operator sign-off approves the reviewed scope and
# runs no check of its own, so its integrity checks are optional.
# Wave 21s6f (change 21s53): omitted checks store null (not applicable), and an
# operator who did check may state true, false or null per check. Null is accepted
# nowhere else; every other executed record keeps the all-true rule.
OPERATOR_APPROVAL_CLAIM_ID = "approval:operator-signoff"
OPERATOR_APPROVAL_INTEGRITY_DEFAULT = {
    **{field: None for field in INTEGRITY_CHECK_BOOLEAN_FIELDS},
    INTEGRITY_CHECK_METHOD_FIELD: (
        "not applicable: operator approval attests the reviewed scope and runs no check"
    ),
}
OPERATOR_APPROVAL_EXPECTED_DEFAULT = (
    "the operator approves the reviewed scope; operator approval runs no check of its own"
)
OPERATOR_APPROVAL_FAILURE_DEFAULT = "the approval predates an affected repair"


def is_operator_approval_request(event: Mapping[str, Any]) -> bool:
    """A compact request for an operator sign-off, before any record is built."""
    return event.get("signoff_key") == "operator-signoff" and event.get("actor") == "operator"


def is_operator_approval_record(record: Mapping[str, Any]) -> bool:
    """Both halves are required: the operator actor AND the operator sign-off claim."""
    context = record.get("verification_context")
    return (
        record.get("claim_id") == OPERATOR_APPROVAL_CLAIM_ID
        and isinstance(context, Mapping)
        and context.get("actor") == "operator"
    )


def is_operator_finding_evidence(record: Mapping[str, Any]) -> bool:
    """Identify operator finding evidence from its claim and recorded role."""
    context = record.get("verification_context")
    return (
        record.get("claim_kind") == "finding"
        and isinstance(context, Mapping)
        and context.get("actor") == "operator"
    )


def _waivable_finding(head: Mapping[str, Any]) -> bool:
    repair_state = head.get("repair_execution_state")
    if head.get("disposition") == SECURITY_UNSETTLED:
        return repair_state == "pending"
    return head.get("blocking") is True and (
        repair_state == "pending"
        or (repair_state == "completed" and bool(head.get("blocking_required_lanes")))
    )


def _operator_waiver_evidence(record: Mapping[str, Any]) -> bool:
    return is_operator_finding_evidence(record) and any(
        record.get(field) is not True for field in INTEGRITY_CHECK_BOOLEAN_FIELDS
    )


def _specialist_readiness_identity(signoff_key: Any, actor: Any, phase: Any) -> bool:
    """The existing exact specialist identity, with no council/operator exception."""
    return (
        _nonempty_string(signoff_key)
        and actor == signoff_key
        and actor != "operator"
        and not is_council_actor(actor)
        and signoff_key != "operator-signoff"
        and not is_council_signoff_key(signoff_key)
        and phase == "readiness"
    )


def _specialist_readiness_record(record: Mapping[str, Any]) -> bool:
    context = record.get("verification_context")
    claim = record.get("claim_id")
    return (
        record.get("claim_kind") == "approval"
        and isinstance(claim, str) and claim.startswith("approval:")
        and isinstance(context, Mapping)
        and _specialist_readiness_identity(
            claim.removeprefix("approval:"), context.get("actor"), approval_record_phase(record)
        )
    )


READINESS_KNOWN_BAD_GUIDANCE = (
    "At readiness, use a refuted plan claim, a deliberately omitted known census "
    "site, or a rejected invalid review input when applicable. Only an unaffected "
    "specialist readiness approval may explicitly set known_bad_detected=null, "
    "with known_bad_detection_method explaining the inspected scope and why no "
    "surface in that lane is affected. No findings, an unrun control or missing "
    "evidence does not establish non-applicability. Never change false to true "
    "merely to pass validation. Council and delivery approvals still require true."
)


def _accepts_not_applicable_integrity(record: Mapping[str, Any]) -> bool:
    """Whole-record null exception for operator signoff and operator-close evidence.

    The specialist readiness exception is field-specific and handled separately.
    """
    return (
        record.get("claim_kind") == "approval" and is_operator_approval_record(record)
    ) or is_operator_finding_evidence(record)


# Wave 21j63 (change 21kk5): a council approval carries the council-chair's
# intent verdict, the worst across every admitted change and the wave
# Objective. Readiness refuses `does_not` (approving a plan that will not
# establish its intent is contradictory; record a finding); delivery accepts
# it, and Review and Close then surface the verdict before operator sign-off.
INTENT_FIT_FIELD = "intent_fit"
INTENT_FIT_VALUES = ("establishes", "partially", "does_not")
INTENT_FIT_NOT_ESTABLISHED = "does_not"
INTENT_FIT_VALUES_BY_PHASE = {
    "readiness": ("establishes", "partially"),
    "delivery": INTENT_FIT_VALUES,
}
# Wave 1tvbs: one exported vocabulary for guided review actions.  The action
# model contains only state-derived arguments; every judgment-bearing value
# remains an explicit caller input to wf_review_event.
REVIEW_FINDING_CORE_JUDGMENT_FIELDS = (
    "validation_status",
    "scope_relation",
    "introduced_or_worsened_by_wave",
    "contract_relevance",
    "supported_reachability",
    "attacker_reachability",
    "authority_domain",
    "authority_delta",
    "observable_impact",
    "containment",
)
REVIEW_FINDING_REPAIR_JUDGMENT_FIELDS = (
    "fix_risk",
    "optional_value",
    "repair_scope_bounded",
    "repair_safety",
    "benefit_vs_fix_risk",
    "rejection_basis",
)
REVIEW_FINDING_REQUIRED_EVIDENCE_FIELDS = (
    "proposition",
    "failure_condition",
    "public_path",
    "command_or_fixture",
    "expected",
    "observed",
    "artifact_or_test_id",
    "limitations",
    "safety_and_authorization",
    "disposition_rationale",
)
REVIEW_APPROVAL_REQUIRED_EVIDENCE_FIELDS = (
    "observed",
    "artifact_or_test_id",
)
REVIEW_ACTION_CAP = 50
REVIEW_ACTION_KINDS = ("repair_start", "reverification", "operator_waiver", "approval")
REVIEW_ACTION_FIELDS = (
    "action_id",
    "action_kind",
    "actor_role",
    "phase",
    "state_args",
    "required_caller_inputs",
    "input_schema_ref",
    "judgment_template",
    "blocking_constraint",
    "legal_alternatives",
    "reinspect_after_success",
)
REVIEW_ACTION_STATE_FIELDS = {
    "repair_start": (
        "event", "finding_id", "run_kind", "cycle", "source_lanes",
        "blocking_required_lanes", "approval_recheck_lanes",
    ),
    "reverification": (
        "event", "finding_id", "run_kind", "cycle", "source_lanes",
        "blocking_required_lanes", "approval_recheck_lanes",
    ),
    "operator_waiver": ("event", "finding_id", "run_kind", "cycle"),
    "approval": ("event", "signoff_key", "approval_phase"),
}
REVIEW_ACTION_CALLER_INPUTS = {
    "repair_start": ("context_id", "judgment", "evidence", "integrity_checks"),
    "reverification": (
        "context_id", "judgment", "evidence", "integrity_checks",
        "fresh_context", "independent",
    ),
    "operator_waiver": ("context_id", "evidence"),
    "approval": (
        "context_id", "evidence", "integrity_checks", "fresh_context", "independent",
    ),
}
REVIEW_ACTION_TRUNCATED_DIAGNOSTIC = "review_actions_truncated"


def review_action_input_schema() -> dict[str, Any]:
    """Return the one response-level schema for guided review caller inputs."""

    enum_fields = {
        "validation_status": VALIDATION_STATUSES,
        "scope_relation": SCOPE_RELATIONS,
        "contract_relevance": CONTRACT_RELEVANCES,
        "authority_domain": AUTHORITY_DOMAINS,
        "authority_delta": AUTHORITY_DELTAS,
        "observable_impact": OBSERVABLE_IMPACTS,
        "containment": CONTAINMENTS,
        "fix_risk": FIX_RISKS,
        "optional_value": OPTIONAL_VALUES,
        "repair_safety": REPAIR_SAFETIES,
        "benefit_vs_fix_risk": BENEFIT_VS_FIX_RISKS,
        "rejection_basis": REJECTION_BASES,
    }
    fields: dict[str, dict[str, Any]] = {
        field: {"kind": "enum", "allowed_values": sorted(values, key=str)}
        for field, values in enum_fields.items()
    }
    for field in (
        "introduced_or_worsened_by_wave", "supported_reachability",
        "attacker_reachability", "repair_scope_bounded",
    ):
        fields[field] = {"kind": "tristate", "allowed_values": [False, True, "unverified"]}
    return {
        "name": "review_event_inputs",
        # Per-action caller inputs at the response level, so a caller sees every
        # required field for the action kind it is about to submit rather than
        # discovering them one rejected write at a time. The per-action
        # `required_caller_inputs` on each guided action carries the same list
        # for the specific action offered; this is the full map.
        "action_required_inputs": {
            kind: list(inputs) for kind, inputs in REVIEW_ACTION_CALLER_INPUTS.items()
        },
        "judgment": fields,
        "evidence": {
            "finding": {
                "required_fields": list(REVIEW_FINDING_REQUIRED_EVIDENCE_FIELDS),
                "field_kind": "non-empty string",
                # Change 242k4: optional, in its own key; `required_fields` and the
                # per-action caller inputs are unchanged.
                "optional_fields": {
                    EXECUTION_STATUS_FIELD: {
                        "kind": "enum",
                        "required": False,
                        "allowed_values": list(EXECUTION_STATUS_MEANINGS),
                        "default": EXECUTION_STATUS_DEFAULT,
                        "meanings": dict(EXECUTION_STATUS_MEANINGS),
                        "meaning": (
                            "how the recording actor verified the claim; evidence that "
                            "was not executed can open and record a finding, and it "
                            "clears no lane and completes no repair"
                        ),
                    },
                },
                # Wave 22u26 (22r95): required by judgment.rejection_basis, refused otherwise.
                "conditional_fields": {
                    "promotion_trigger": {
                        "kind": "non-empty string",
                        "required_when": {
                            "rejection_basis": sorted(PROMOTION_TRIGGER_REJECTION_BASES),
                        },
                        "refused_otherwise": True,
                        "meaning": "what evidence would reopen an accepted finding",
                    },
                    "waiver": {
                        "kind": "object",
                        "fields": list(OPERATOR_CLOSE_WAIVER_FIELDS),
                        "required_when": {
                            "actor": "operator",
                            "run_kind": "reverification",
                            "head_state": "unresolved",
                            "head_any_of": [{"blocking": True}, {"disposition": SECURITY_UNSETTLED}],
                        },
                        "expected_head_id": "required for ordinary blocking findings",
                        "verify_at_delivery": "optional boolean for ordinary readiness findings",
                        "deferred_to": (
                            "required non-empty wave or spec id when the operator defers "
                            "owed delivery verification; refused otherwise"
                        ),
                        "refused_otherwise": True,
                        "meaning": (
                            "the operator accepts the named finding's scoped risk; "
                            "record it only on the operator's explicit instruction in the "
                            "current request"
                        ),
                    },
                },
            },
            "approval": {
                "required_fields": list(REVIEW_APPROVAL_REQUIRED_EVIDENCE_FIELDS),
                "field_kind": "non-empty string",
            },
            # Wave 21j63: only the two council keys carry the intent verdict.
            "council_approval": {
                "signoff_keys": list(COUNCIL_SIGNOFF_KEYS),
                "required_fields": [
                    *REVIEW_APPROVAL_REQUIRED_EVIDENCE_FIELDS, INTENT_FIT_FIELD,
                ],
                INTENT_FIT_FIELD: {
                    "kind": "enum",
                    "allowed_values_by_phase": {
                        phase: list(values)
                        for phase, values in INTENT_FIT_VALUES_BY_PHASE.items()
                    },
                    "meaning": f"worst verdict across every admitted {_vocab.tier_noun('item')} and the {_vocab.tier_noun('container')} Objective",
                },
            },
        },
        "integrity_checks": {
            **{
                field: {
                    "kind": "boolean",
                    "null_allowed_for": ["operator-signoff"] + (
                        ["specialist-readiness-with-scope-rationale"]
                        if field == "known_bad_detected" else []
                    ),
                    "null_meaning": "not applicable",
                }
                for field in INTEGRITY_CHECK_BOOLEAN_FIELDS
            },
            INTEGRITY_CHECK_METHOD_FIELD: {
                "kind": "string",
                "meaning": "Detection method, or inspected-scope rationale for an unaffected specialist readiness lane",
            },
        },
    }


def _review_action_state_args(
    action_kind: str, values: Mapping[str, Any]
) -> dict[str, Any]:
    """Return one action's state arguments in canonical registry order."""

    fields = REVIEW_ACTION_STATE_FIELDS[action_kind]
    missing = [field for field in fields if field not in values]
    extra = [field for field in values if field not in fields]
    if missing or extra:
        raise ValueError(
            f"{action_kind} state args do not match REVIEW_ACTION_STATE_FIELDS "
            f"(missing={missing}, extra={extra})"
        )
    return {field: values[field] for field in fields}


_VERIFICATION_CONTEXT_REQUIRED = frozenset(
    {"actor", "context_id", "fresh_context", "independent"}
)
_VERIFICATION_CONTEXT_OPTIONAL = frozenset({"operator", "attested_by", "local_user"})

#: Wave 1zyc3 (1zyc1): the longest self-attested name, in code points.
ATTESTED_BY_MAX_LENGTH = 100
#: Characters that break or inject into the Markdown review projection.
_ATTESTED_BY_FORBIDDEN = frozenset("<>`|[]\\\u0085\u2028\u2029")
#: Unicode categories refused: controls, format characters (bidi controls,
#: zero-width characters) and lone surrogates, which cannot be encoded.
_ATTESTED_BY_FORBIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Cs"})


def attested_by_problem(value: Any) -> str | None:
    """Return why a self-attested name is unusable, or None when it is valid.

    Checks the value exactly as given (no normalization), so a ledger read can
    validate a stored name without rewriting it: a string that is non-empty,
    carries no surrounding spaces, has at most ``ATTESTED_BY_MAX_LENGTH`` code
    points, and contains no ``Cc``/``Cf``/``Cs`` character (controls, bidi
    controls, zero-width characters, lone surrogates), no line or paragraph
    separator, and none of ``<``, ``>``, a backtick, ``|``, ``[``, ``]`` or
    a backslash.
    """

    if not isinstance(value, str):
        return "must be a string"
    if not value.strip():
        return "must be a non-empty name"
    if value != value.strip():
        return "must not have surrounding spaces"
    if len(value) > ATTESTED_BY_MAX_LENGTH:
        return f"must be at most {ATTESTED_BY_MAX_LENGTH} characters"
    for char in value:
        if (
            char in _ATTESTED_BY_FORBIDDEN
            or unicodedata.category(char) in _ATTESTED_BY_FORBIDDEN_CATEGORIES
        ):
            return f"contains a disallowed character U+{ord(char):04X}"
    return None


def normalize_attested_by(value: Any) -> tuple[str | None, str | None]:
    """Normalize a caller-stated name (NFC, trimmed) and validate it.

    Returns ``(name, None)`` when valid and ``(None, problem)`` otherwise.
    The name is self-attested: nothing verifies who stated it.
    """

    if not isinstance(value, str):
        return None, "must be a string"
    name = unicodedata.normalize("NFC", value).strip()
    problem = attested_by_problem(name)
    if problem is not None:
        return None, problem
    return name, None


def _display_attested_by(name: str) -> str:
    """A self-attested name as the review status shows it (wave 200ey, change
    200ev): every character of Unicode category ``Ps`` or ``Pe`` (any opening
    or closing bracket, including fullwidth, small, superscript and ornamental
    parentheses) is replaced by U+FFFD, so a name can never show a bracketed
    handle. Display only: the stored name, its validation and replay are
    unchanged."""

    return "".join(
        "�" if unicodedata.category(char) in ("Ps", "Pe") else char
        for char in name
    )


def _review_identity_text(value: str) -> str:
    """Keep free-form identity values inside their Markdown table cell."""
    parts = []
    for char in value:
        category = unicodedata.category(char)
        if category in _ATTESTED_BY_FORBIDDEN_CATEGORIES:
            parts.append("�")
        elif char in "\\`*_{}[]()#+-.!|<>&~" or category in {"Ps", "Pe"}:
            parts.append(f"&#{ord(char)};")
        else:
            parts.append(char)
    return "".join(parts)


def _recorder_provenance(context: Mapping[str, Any]) -> str:
    labels = []
    operator = context.get("operator")
    if isinstance(operator, Mapping) and _nonempty_string(operator.get("handle")):
        source = operator.get("source")
        if source in ("explicit", "git_email"):
            origin = "explicit" if source == "explicit" else "Git email"
            labels.append(f"recording handle ({origin}): {_review_identity_text(operator['handle'])}")
    attested = context.get("attested_by")
    if _nonempty_string(attested):
        labels.append(f"self-attested name: {_review_identity_text(_display_attested_by(attested))}")
    local = context.get("local_user")
    if (isinstance(local, Mapping) and local.get("source") == LOCAL_USER_SOURCE
            and local_user_name_problem(local.get("name")) is None):
        labels.append(f"local account: {_review_identity_text(local['name'])}")
    return "".join(f" ({label})" for label in labels)


def _identity_context(
    operator: Mapping[str, Any] | None, attested_by: str | None,
    local_user: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Optional attribution keys of a builder-written verification_context."""

    return {
        **({"operator": dict(operator)} if operator is not None else {}),
        **({"attested_by": attested_by} if attested_by is not None else {}),
        **({"local_user": dict(local_user)} if local_user is not None else {}),
    }


_CENSUS_REQUIRED = frozenset(
    {
        "claim",
        "boundary",
        "inclusion_policy",
        "tools_and_queries",
        "enumerated_sites",
        "total_count",
        "registration_checks",
        "exclusions",
        "result_truncated",
        "index_freshness",
        "tool_errors",
        "residual_uncertainty",
        "residual_uncertainty_status",
        "universe_closed",
    }
)

_SYNTHESIS_REQUIRED = frozenset(
    {
        "record_type",
        "record_id",
        "review_run_id",
        "cycle",
        "finding_id",
        "validation_status",
        "scope_relation",
        "introduced_or_worsened_by_wave",
        "contract_relevance",
        "supported_reachability",
        "attacker_reachability",
        "authority_domain",
        "authority_delta",
        "observable_impact",
        "containment",
        "fix_risk",
        "optional_value",
        "repair_scope_bounded",
        "repair_safety",
        "benefit_vs_fix_risk",
        "rejection_basis",
        "disposition",
        "blocking",
        "source_lanes",
        "blocking_required_lanes",
        *FULL_COUNCIL_TRIGGERS,
        "review_depth",
        "repair_execution_state",
        "evidence_record_id",
        "decision_authority",
        "disposition_rationale",
    }
)
_SYNTHESIS_OPTIONAL = frozenset(
    {
        "supersedes_record_id",
        "lane_reassessment_evidence_id",
        "approval_recheck_lanes",
        "promotion_trigger",
        "waiver_id",
        "waiver_scope",
        "waiver_reason",
        "waiver_risk",
        "waiver_verify_at_delivery",
        "waiver_deferred_to",
        "follow_on_id",
    }
)

CENSUS_FRESHNESS = frozenset({"current", "stale", "unknown"})
CENSUS_UNCERTAINTY = frozenset({"none", "bounded", "unresolved"})


@dataclass(frozen=True)
class ReviewEvidenceValidation:
    marker_version: int | None
    records: tuple[dict[str, Any], ...]
    errors: tuple[str, ...]
    authority_errors: tuple[str, ...] = ()
    projection_errors: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.errors


class _DuplicateJSONKey(ValueError):
    pass


def _object_without_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise _DuplicateJSONKey(f"duplicate object key {key!r}")
        value[key] = item
    return value


def canonical_review_event_bytes(record: Mapping[str, Any]) -> bytes:
    """Return the one canonical UTF-8 JSONL record representation."""

    if not isinstance(record, Mapping):
        raise TypeError("review event record must be an object")
    return (
        json.dumps(
            dict(record),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def canonical_review_events_bytes(records: Iterable[Mapping[str, Any]]) -> bytes:
    """Serialize an ordered event ledger without materializing another format."""

    return b"".join(canonical_review_event_bytes(record) for record in records)


def parse_review_event_bytes(data: bytes) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """Parse canonical ledger bytes, rejecting every non-canonical representation."""

    errors: list[str] = []
    if data.startswith(b"\xef\xbb\xbf"):
        return (), ("events.jsonl must not contain a UTF-8 BOM",)
    if b"\r" in data:
        return (), ("events.jsonl must use LF line endings; CR/CRLF bytes are forbidden",)
    if data and not data.endswith(b"\n"):
        return (), ("events.jsonl must end with a final LF",)
    physical_lines = data.split(b"\n")
    if physical_lines and physical_lines[-1] == b"":
        physical_lines.pop()
    records: list[dict[str, Any]] = []
    for line_number, raw_line in enumerate(physical_lines, 1):
        if not raw_line:
            errors.append(f"events.jsonl line {line_number}: blank physical lines are forbidden")
            continue
        try:
            line = raw_line.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"events.jsonl line {line_number}: invalid UTF-8 ({exc.reason})")
            continue
        try:
            value = json.loads(
                line,
                object_pairs_hook=_object_without_duplicate_keys,
                parse_constant=lambda token: (_ for _ in ()).throw(
                    ValueError(f"non-finite number {token}")
                ),
            )
        except (json.JSONDecodeError, ValueError) as exc:
            errors.append(f"events.jsonl line {line_number}: invalid JSON ({exc})")
            continue
        if not isinstance(value, dict):
            errors.append(f"events.jsonl line {line_number}: record must be an object")
            continue
        try:
            canonical = canonical_review_event_bytes(value)
        except (TypeError, ValueError) as exc:
            errors.append(f"events.jsonl line {line_number}: invalid canonical value ({exc})")
            continue
        if canonical != raw_line + b"\n":
            errors.append(
                f"events.jsonl line {line_number}: record is not in canonical JSON serialization"
            )
            continue
        records.append(value)
    if errors:
        return (), tuple(errors)
    return tuple(records), ()


def review_event_path(wave_path: Path) -> Path:
    """Resolve the fixed sibling authority from a wave directory or ``wave.md``."""

    path = Path(wave_path)
    if path.name == _vocab.RECORD_FILENAME:
        return path.parent / EVENTS_FILENAME
    if path.suffix:
        raise ValueError(f"review event authority is resolved only from a wave directory or {_vocab.RECORD_FILENAME}")
    return path / EVENTS_FILENAME


_ID_SHAPED_WAVE_DIR_RE = re.compile(r"^[0-9a-z]{5,6}[- ].+")


def is_id_shaped_wave_dir_name(name: str) -> bool:
    """Return whether a wave-folder NAME follows the minted-id spelling.

    MESSAGE HINT ONLY.  This is deliberately not a role test: nothing about
    authority, exclusion, or lint scope may be derived from it.  Its single
    job is letting the orphan-ledger failure text add "the folder name is not
    id-shaped, so this may also be a renamed wave directory" when that is
    worth telling the operator.

    It exists as a separate symbol precisely so the name shape cannot be
    re-borrowed as a role predicate.  That conflation is what let a directory
    rename evade the orphan guard, and then kept a renamed wave's raw ledger
    index-eligible until ``is_canonical_wave_events_path`` below became
    content-driven.
    """
    return _ID_SHAPED_WAVE_DIR_RE.match(name) is not None


def is_canonical_wave_events_path(rel_path: str, root: Path | None = None) -> bool:
    """Return whether *rel_path* is a canonical per-wave event ledger.

    The exclusion is structural: the fixed sibling
    ``docs/waves/<one wave directory>/events.jsonl`` occupies the machine
    authority role, and that fixed wave-folder role alone decides exclusion.
    No wave.md declaration or retained state is consulted, so a tampered or
    removed declaration never admits a raw ledger into semantic retrieval.  A
    root-level file, a deeper nested file, or any unrelated file with the same
    basename remains eligible for indexing.  Callers pass normalized
    repo-relative paths in production; accepting backslashes keeps the
    predicate platform-neutral.

    The role is decided by POSITION, not by how the folder is spelled: any
    direct child directory of ``docs/waves/`` holding the fixed sibling
    basename qualifies.  The earlier id-shape clause meant renaming a wave
    directory (underscore separator, non-id prefix, uppercase) admitted that
    wave's raw ledger into semantic retrieval while the wave stayed fully
    live and resolvable, since both lifecycle lookup and the docs-lint
    orphan guard resolve waves by content rather than folder spelling.  The
    surviving name-shape test is ``is_id_shaped_wave_dir_name``, a lint
    message hint that decides nothing.

    Wave 1to78 relocated this predicate here from the indexer so the docs-lint
    orphan-ledger guard and the indexer's retrieval exclusion share ONE
    definition of the fixed wave-folder role (lint must never import the
    indexer, which activates the venv at import time). ``root`` is accepted
    for caller-signature stability and is not consulted.

    Wave 1z8mm (1z8qj): the waves root and depth come from ``record_paths``
    rather than a hard-coded root at one level, so a relocated or
    nested layout is recognised. The layout is read from the constants with
    ``unvalidated_record_roots`` (string handling only, never raises), so the
    decision stays position-only and no record is read. In a nested layout a
    grouping folder's own ``events.jsonl`` is also excluded; that
    over-exclusion is accepted, since such a file is no retrieval content.

    Wave 1zilw (1zicn): a wave folder under the configured archive root holds
    the same ledger, so it qualifies by the same position and depth rule. The
    archive location is read from ``record_paths.ARCHIVE_ROOT`` here, not from
    ``unvalidated_record_roots`` (which leaves ``archive_rel`` unset by design).
    """
    normalized = rel_path.replace("\\", "/")
    parts = normalized.split("/")
    if not parts or parts[-1] != "events.jsonl":
        return False
    import record_paths

    roots = record_paths.unvalidated_record_roots(Path("."))
    depth_limit = roots.max_depth if roots.nested else 1
    candidate_roots = [[part for part in roots.waves_rel.split("/") if part]]
    if isinstance(record_paths.ARCHIVE_ROOT, str):
        candidate_roots.append(record_paths._canonical_parts(record_paths.ARCHIVE_ROOT))
    for root_parts in candidate_roots:
        if not root_parts or parts[: len(root_parts)] != root_parts:
            continue
        folders = parts[len(root_parts):-1]
        if 1 <= len(folders) <= depth_limit and all(folders):
            return True
    return False


def _is_link_metadata(info) -> bool:
    """Refuse links/name surrogates and unclassified Windows reparse metadata."""
    import stat

    if stat.S_ISLNK(getattr(info, "st_mode", 0)):
        return True
    tag = getattr(info, "st_reparse_tag", None)
    if type(tag) is int and 0 < tag <= 0xFFFFFFFF:
        return bool(tag & 0x20000000)
    return bool(getattr(info, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))

def _authority_member_lstat(member: Path) -> os.stat_result | None:
    """``lstat`` one review authority member; ``None`` only when it is absent.

    Python 3.14 ``pathlib`` predicates return ``False`` on any ``OSError``, so
    they cannot tell an absent member from one the guard could not inspect.
    Ordinary not-found and ``NotADirectoryError`` read as absent. Windows
    long-path WinError 3 is ambiguous and remains unreadable with a conditional
    hint; ``ELOOP``, access denial and
    every other ``OSError`` propagate to the "not safely resolvable" branch.
    """

    try:
        return os.lstat(member)
    except OSError as exc:
        if (getattr(exc, "winerror", None) == 3 and len(str(member)) > 260
                and not str(member).startswith("\\\\?\\")):
            raise OSError(exc.errno, "possible long-path limit; check host support or use a shorter checkout path") from None
        if isinstance(exc, (FileNotFoundError, NotADirectoryError)):
            return None
        if exc.errno == errno.EINVAL:
            raise OSError(exc.errno, "possible reserved/invalid name; inspect path spelling") from None
        raise


def _review_authority_path_error(wave_path: Path) -> str | None:
    """Reject symlinked/out-of-wave review authority before any read or write."""

    wave_md = Path(wave_path)
    if wave_md.name != _vocab.RECORD_FILENAME:
        wave_md = wave_md / _vocab.RECORD_FILENAME
    wave_dir = wave_md.parent
    ledger = wave_dir / EVENTS_FILENAME
    try:
        # ``os.lstat`` rather than ``pathlib`` predicates, which stopped
        # raising on ``OSError`` in Python 3.14 (wave 1zqe4): any failure,
        # not-found included, is "not safely resolvable".
        wave_dir_stat = os.lstat(wave_dir)
        if _is_link_metadata(wave_dir_stat):
            return f"{_vocab.tier_noun('container')} directory may not be a symlink"
        if not stat.S_ISDIR(wave_dir_stat.st_mode):
            return (
                "review authority path is not safely resolvable: "
                f"{wave_dir.name}: Not a directory"
            )
        wave_real = wave_dir.resolve(strict=True)
        wave_md_stat = _authority_member_lstat(wave_md)
        if wave_md_stat is not None and _is_link_metadata(wave_md_stat):
            return f"{_vocab.RECORD_FILENAME} may not be a symlink"
        if wave_md_stat is not None and not wave_md.resolve(strict=True).is_relative_to(wave_real):
            return f"{_vocab.RECORD_FILENAME} escapes its {_vocab.tier_noun('container')} directory"
        ledger_stat = _authority_member_lstat(ledger)
        if ledger_stat is not None and _is_link_metadata(ledger_stat):
            return "events.jsonl may not be a symlink"
        if ledger_stat is not None and not ledger.resolve(strict=True).is_relative_to(wave_real):
            return f"events.jsonl escapes its {_vocab.tier_noun('container')} directory"
    except (OSError, RuntimeError) as exc:
        # Path-free (1v1de census): ``OSError.__str__`` and the symlink-loop
        # message both embed the absolute filesystem path, and this string
        # ships to operators through both the ledger-read and validation
        # paths. Name the failing member plus the cause instead.
        cause = getattr(exc, "strerror", None) or type(exc).__name__
        failed_member = getattr(exc, "filename", None)
        if failed_member:
            return (
                "review authority path is not safely resolvable: "
                f"{Path(failed_member).name}: {cause}"
            )
        return f"review authority path is not safely resolvable: {cause}"
    return None


_CLOSED_RECORD_STATUS_RE = re.compile(r"^Status:\s+(\S+)", re.MULTILINE)
_LEGACY_INLINE_MARKER_RE = re.compile(r"(?mi)^review-evidence-protocol\s*:")


def closed_legacy_inline_record(text: str, wave_md: Path) -> bool:
    """True for a closed record that still carries the retired inline marker.

    Change 20wqa: such a record is history and is left alone, so docs-lint
    and the wave resource do not ask it to migrate. The marker check matches
    docs-lint and the gate classifier; the status must be unambiguous in
    the visible header and retain the historical spelling and spacing, on
    CRLF-normalised text (raw CRLF would hide a source header). A record with
    a source header, or with any sibling ledger entry (a retired inline record
    has none), is never matched, so a declared record whose header was swapped
    for the marker is still validated.
    """
    try:
        os.lstat(Path(wave_md).parent / EVENTS_FILENAME)
    except FileNotFoundError:
        pass
    except OSError:
        return False
    else:
        return False
    text = text.replace("\r\n", "\n")
    if _LEGACY_INLINE_MARKER_RE.search(text) is None:
        return False
    source, source_errors = parse_review_evidence_source(text)
    if source is not None or source_errors:
        return False
    status = wave_status_match(text)
    return (status is not None and status.group(1) in {"closed", "completed"}
            and _CLOSED_RECORD_STATUS_RE.fullmatch(status.group(0).rstrip()) is not None)


def parse_review_evidence_source(text: str) -> tuple[str | None, tuple[str, ...]]:
    """Read the exact unversioned source declaration from the wave header."""

    header_end = text.find("\n## ")
    header = text if header_end < 0 else text[:header_end]
    matches = list(_SOURCE_LINE_RE.finditer(header))
    if not matches:
        return None, ()
    if len(matches) != 1:
        return None, ("review evidence source declaration must appear exactly once",)
    source = matches[0].group("source")
    if source != REVIEW_EVIDENCE_SOURCE:
        return source, (
            f"review evidence source must be exactly `{REVIEW_EVIDENCE_SOURCE_DECLARATION}`",
        )
    if matches[0].group(0) != REVIEW_EVIDENCE_SOURCE_DECLARATION:
        return source, (
            f"review evidence source must be exactly `{REVIEW_EVIDENCE_SOURCE_DECLARATION}`",
        )
    return source, ()


def _lifecycle_prefix(wave_key: str) -> str:
    match = _LIFECYCLE_PREFIX_RE.match(wave_key)
    if match is None:
        raise ValueError("wave key must begin with a canonical 5- or 6-character lifecycle ID")
    return match.group("prefix")


def derive_review_event_identity(wave_key: str, event: Mapping[str, Any]) -> dict[str, Any]:
    """Derive the delimiter-safe idempotency identity for one compact event."""

    event_kind = event.get("event")
    actor = event.get("actor")
    context_id = event.get("context_id")
    if event_kind not in {"approval", "finding", "run"}:
        raise ValueError("event must be one of: approval, finding, run")
    if not _nonempty_string(actor) or not _nonempty_string(context_id):
        raise ValueError("actor and context_id must be non-empty strings")
    identity: dict[str, Any] = {
        "wave_id": _lifecycle_prefix(wave_key),
        "event": event_kind,
        "actor": actor,
        "context_id": context_id,
    }
    if event_kind == "approval":
        if not _nonempty_string(event.get("signoff_key")):
            raise ValueError("approval event requires signoff_key")
        identity["signoff_key"] = event["signoff_key"]
    elif event_kind == "finding":
        if not _nonempty_string(event.get("finding_id")):
            raise ValueError("finding event requires finding_id")
        identity.update(
            finding_id=event["finding_id"],
            run_kind=event.get("run_kind"),
            cycle=event.get("cycle"),
        )
    else:
        identity.update(run_kind=event.get("run_kind"), cycle=event.get("cycle"))
    return identity


_SEMANTIC_SET_FIELDS = frozenset(
    {
        "source_lanes",
        "blocking_required_lanes",
        "approval_recheck_lanes",
        "review_boundaries_changed",
        "frozen_boundary",
    }
)


def normalize_review_event_request(event: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize compact semantic input for stable response-loss comparison."""

    normalized = dict(event)
    normalized.pop("mode", None)
    normalized.setdefault("fresh_context", False)
    normalized.setdefault("independent", False)
    event_kind = normalized.get("event")
    if event_kind in {"approval", "finding"}:
        normalized.setdefault("adjacent_controls", [])
    if event_kind == "approval":
        signoff_key = normalized.get("signoff_key")
        artifact = normalized.get("artifact_or_test_id")
        # Same defaults the builder stores, so an omitted field and its explicit
        # default fingerprint alike.
        operator_approval = is_operator_approval_request(normalized)
        normalized.setdefault(
            "proposition", f"{signoff_key} approves the current affected scope"
        )
        normalized.setdefault(
            "failure_condition",
            OPERATOR_APPROVAL_FAILURE_DEFAULT
            if operator_approval
            else "the approval predates an affected repair or is not independently grounded",
        )
        normalized.setdefault("public_path", "wf_review_event")
        normalized.setdefault("command_or_fixture", artifact)
        normalized.setdefault(
            "expected",
            OPERATOR_APPROVAL_EXPECTED_DEFAULT
            if operator_approval
            else "the approving actor independently verifies the current affected scope",
        )
        if operator_approval and normalized.get("integrity_checks") is None:
            normalized["integrity_checks"] = dict(OPERATOR_APPROVAL_INTEGRITY_DEFAULT)
        normalized.setdefault(
            "limitations",
            "Approval remains scoped to the recorded actor and affected review boundary.",
        )
        normalized.setdefault(
            "safety_and_authorization",
            "Local review evidence only; no external side effects.",
        )
    if event_kind == "finding":
        normalized.setdefault("execution_status", "executed")
        normalized.setdefault("probe_class", "local_safe")
        normalized.setdefault("authorization_status", "not_required")
        normalized.setdefault("safe_boundary", False)
        normalized.setdefault("unexecuted_remainder_prohibited", False)
        normalized.setdefault("universal_claim", False)
    for field in _SEMANTIC_SET_FIELDS:
        value = normalized.get(field)
        if isinstance(value, list):
            normalized[field] = sorted(set(value))
    return normalized


def review_event_request_digest(event: Mapping[str, Any]) -> str:
    normalized = normalize_review_event_request(event)
    payload = json.dumps(
        normalized,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_identified_review_event(
    records: Iterable[Mapping[str, Any]],
    wave_key: str,
    event: Mapping[str, Any],
    *,
    operator: Mapping[str, Any] | None = None,
    attested_by: str | None = None,
    local_user: Mapping[str, Any] | None = None,
) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """Build a new bundle and put retry metadata on its leading row only.

    Historical migration deliberately bypasses this function and writes parsed
    rows unchanged.  Runtime compact authoring uses this function, making the
    metadata required by construction for every newly generated bundle.
    """

    rows, errors = build_compact_review_event(
        records, event, operator=operator, attested_by=attested_by, local_user=local_user
    )
    if errors:
        return (), errors
    try:
        identity = derive_review_event_identity(wave_key, event)
        digest = review_event_request_digest(event)
    except (TypeError, ValueError) as exc:
        return (), (str(exc),)
    identified = [dict(record) for record in rows]
    identified[0][EVENT_IDENTITY_FIELD] = identity
    identified[0][REQUEST_DIGEST_FIELD] = digest
    return tuple(identified), ()


@contextmanager
def project_state_publication_lock(repo_root: Path, *, wait: bool = True):
    """Blocking, re-entrant, cross-process project-global publication lock.

    Serializes every project-state publication: wave lifecycle mutations,
    review event/projection writes, context-efficiency publication, memory
    add/propose/backfill/validate/reconcile, docs gardening, index
    finalization/publication fencing, and upgrade. Public lifecycle handlers
    may hold this lock across a wave.md mutation and the telemetry projection
    that follows it; helpers also acquire it internally, so same-thread
    nesting must not deadlock while other threads and processes remain
    serialized. Lock order with the distinct outer advisory lifecycle lock is
    fixed: ``lifecycle-mutation.lock`` → this lock; never invert it.
    """

    import publication_control

    if publication_control.read_only_preview_active():
        raise ProjectPublicationUnavailable(
            "read-only upgrade preview refuses publication",
            detail="read-only upgrade preview refuses publication",
        )
    try:
        refuse_publication(repo_root)
    except (PermissionError, RuntimeError) as exc:
        # Keep inherited protection fail-closed, including site-disabled
        # descendants, while using the refusal contract callers already handle.
        raise ProjectPublicationUnavailable(
            "test-worker protection refused publication",
            detail=f"test-worker protection refused publication ({type(exc).__name__})"
        ) from None
    thread_lock_acquired = _WRITE_THREAD_LOCK.acquire(blocking=wait)
    if not thread_lock_acquired:
        raise ProjectPublicationUnavailable(
            "project publication lock is busy in this process",
            detail=(
                f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} is held by "
                "another call in this server process"
            ),
        )
    try:
        depth = int(getattr(_WRITE_LOCK_STATE, "depth", 0))
        if depth:
            _WRITE_LOCK_STATE.depth = depth + 1
            try:
                yield
            finally:
                _WRITE_LOCK_STATE.depth = depth
            return
        publication_path = repo_root / PROJECT_STATE_PUBLICATION_LOCK_REL
        # Wave 1zimc: this thread may already hold the publication file lock
        # outside the depth counter (``lifecycle_publication_transaction``).
        # Waiting on it would block on its own hold, so refuse before the
        # first acquire attempt.
        with process_hold_guard():
            own = process_hold(publication_path)
        if own is not None and own.get("thread") == threading.get_ident():
            raise ProjectPublicationUnavailable(
                "project publication lock is already held by this thread in this "
                f"process (pid {os.getpid()}, lifecycle publication transaction); "
                "publish inside that hold instead of acquiring it again",
                detail=(
                    f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} is already "
                    "held by this call's lifecycle publication transaction in "
                    "this server process"
                ),
            )
        lock = RuntimeFileLock(publication_path, blocking=False)
        try:
            lock.acquire()
        except RuntimeLockBusy as exc:
            if not wait:
                raise ProjectPublicationUnavailable(
                    f"project publication lock is busy: {exc}",
                    detail=(
                        f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} is "
                        "held by another process"
                    ),
                ) from exc
            # Ordinary publishers preserve their historical serialization.
            # Upgrade is different: it owns the outer lifecycle lock before
            # publication, so probing that lock distinguishes the race window
            # before its durable checkpoint exists and keeps callers fail-fast.
            # Wave 1zimc: the lifecycle lock is a process-owned record lock on
            # POSIX, so opening it while this process holds it would release
            # the hold. Consult the in-process registry first; the check and
            # the probe's open run under the guard.
            lifecycle_path = repo_root / _LIFECYCLE_MUTATION_LOCK_REL
            with process_hold_guard():
                lifecycle_hold = process_hold(lifecycle_path)
                if lifecycle_hold is None:
                    lifecycle_probe = RuntimeFileLock(
                        lifecycle_path,
                        blocking=False,
                        offset=_LIFECYCLE_MUTATION_LOCK_SENTINEL,
                        style="record",
                    )
                    try:
                        lifecycle_probe.acquire()
                    except (RuntimeLockBusy, RuntimeLockError) as lifecycle_exc:
                        raise ProjectPublicationUnavailable(
                            f"project publication lock is unavailable during lifecycle mutation: {lifecycle_exc}",
                            detail=(
                                f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} "
                                "is held while another process runs a lifecycle "
                                f"mutation ({_LIFECYCLE_MUTATION_LOCK_REL.as_posix()} "
                                "is held)"
                                if isinstance(lifecycle_exc, RuntimeLockBusy)
                                else
                                f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} "
                                "is held and ownership of "
                                f"{_LIFECYCLE_MUTATION_LOCK_REL.as_posix()} cannot "
                                f"be proven ({_lock_cause(lifecycle_exc)})"
                            ),
                        ) from lifecycle_exc
                    else:
                        lifecycle_probe.release()
                elif lifecycle_hold.get("thread") != threading.get_ident():
                    # Another thread of this process is running a lifecycle
                    # mutation: fail fast, as for another process.
                    raise ProjectPublicationUnavailable(
                        "project publication lock is unavailable during lifecycle "
                        f"mutation: the lifecycle lock is held by another thread of "
                        f"this process (pid {os.getpid()}): {lifecycle_path}",
                        detail=(
                            f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} is "
                            "held while another call in this server process runs "
                            "a lifecycle mutation "
                            f"({_LIFECYCLE_MUTATION_LOCK_REL.as_posix()} is held)"
                        ),
                    )
                # Held by the calling thread: skip the probe and wait like an
                # ordinary publisher. Lock order is fixed (lifecycle, then
                # publication), so the publication holder never waits for it.
            lock = RuntimeFileLock(
                repo_root / PROJECT_STATE_PUBLICATION_LOCK_REL, blocking=True
            )
            try:
                lock.acquire()
            except RuntimeLockError as blocking_exc:
                raise ProjectPublicationUnavailable(
                    f"project publication lock is unavailable: {blocking_exc}",
                    detail=(
                        "ownership of "
                        f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} cannot "
                        f"be proven ({_lock_cause(blocking_exc)})"
                    ),
                ) from blocking_exc
        except RuntimeLockError as exc:
            raise ProjectPublicationUnavailable(
                f"project publication lock is unavailable: {exc}",
                detail=(
                    "ownership of "
                    f"{PROJECT_STATE_PUBLICATION_LOCK_REL.as_posix()} cannot "
                    f"be proven ({_lock_cause(exc)})"
                ),
            ) from exc
        try:
            _WRITE_LOCK_STATE.depth = 1
            try:
                yield
            finally:
                _WRITE_LOCK_STATE.depth = 0
        finally:
            lock.release()
    finally:
        _WRITE_THREAD_LOCK.release()


def _is_true(value: object) -> bool:
    return value is True


def derive_action_required(record: Mapping[str, Any]) -> bool:
    """Return Requirement 14's exact action-required predicate."""
    if record.get("validation_status") != "real":
        return False
    supported = record.get("supported_reachability") is True
    return bool(
        record.get("contract_relevance") in {"required_ac", "public_contract"}
        or (_is_true(record.get("introduced_or_worsened_by_wave")) and supported)
        or (
            supported
            and record.get("observable_impact") in {"material", "critical"}
            and record.get("containment") in {"detect_only", "none", "unverified"}
        )
        or (
            supported
            and record.get("attacker_reachability") is True
            and record.get("authority_delta") in {"material", "critical"}
            and record.get("containment") != "preventive"
        )
    )


def _shown_unreachable(record: Mapping[str, Any]) -> bool:
    """True when a record's judgment records the finding as shown unreachable."""
    return (
        record.get("rejection_basis") == "unsupported_reachability"
        and record.get("supported_reachability") is False
    )


def _unverified_security_gate_factors(record: Mapping[str, Any]) -> tuple[str, ...]:
    """The security gate factors a record leaves `unverified`, in gate order.

    The one factor rule (change 23z8z): `attacker_reachability` or `authority_delta`
    under any `authority_domain`, and `observable_impact` or `containment` when
    `authority_domain` is not `none`. It reads the factors only: the caller decides
    whether the record is real and whether the shown-unreachable exemption applies.
    """
    factors = [
        field
        for field in SECURITY_GATE_FACTORS_ANY_DOMAIN
        if record.get(field) == "unverified"
    ]
    if record.get("authority_domain") != "none":
        factors.extend(
            field
            for field in SECURITY_GATE_FACTORS_SECURITY_DOMAIN
            if record.get(field) == "unverified"
        )
    return tuple(factors)


def unsettled_security_factors(record: Mapping[str, Any]) -> tuple[str, ...]:
    """The security gate factors that leave a real record unsettled, in gate order.

    Wave 22upa (change 22ubf): `attacker_reachability` or `authority_delta` is
    `unverified`, whatever the rejection basis and whatever the `authority_domain`.
    Change 230k6: `observable_impact` or `containment` is `unverified` on a record whose
    `authority_domain` is anything but `none`. Empty for a finding shown unreachable
    (`unsupported_reachability` with `supported_reachability: false`) and for any record
    that is not real. `authority_domain` alone never triggers it, and with a `none`
    domain an unknown impact or containment is a correctness-side unknown. Change 23z8z:
    the exemption wraps the shared factor rule, which `security_candidate_state` also
    applies to a head shown unreachable, so the two lists cannot drift.
    """
    if record.get("validation_status") != "real":
        return ()
    if _shown_unreachable(record):
        return ()
    return _unverified_security_gate_factors(record)


def security_factor_unsettled(record: Mapping[str, Any]) -> bool:
    """True when a real record's security factor is unknown and not shown unreachable."""
    return bool(unsettled_security_factors(record))


def derive_disposition(record: Mapping[str, Any]) -> str:
    """Apply the ordered five-way actionability state machine."""
    if record.get("validation_status") in {"invalid", "conforming"}:
        return "not_issue"
    if derive_action_required(record):
        return "do_now"
    if security_factor_unsettled(record):
        return SECURITY_UNSETTLED
    if (
        record.get("validation_status") == "real"
        and record.get("optional_value") == "positive"
        and record.get("repair_scope_bounded") is True
        and record.get("repair_safety") == "safe"
        and record.get("scope_relation") == "admitted"
        and record.get("benefit_vs_fix_risk") == "greater"
    ):
        return "maybe_later"
    return "dont_do_later"


def derive_blocking(record: Mapping[str, Any]) -> bool:
    """Derive blocking independently of repair difficulty or proposed repair quality."""
    if derive_disposition(record) != "do_now":
        return False
    supported = record.get("supported_reachability") is True
    material_impact = record.get("observable_impact") in {"material", "critical"}
    return bool(
        record.get("contract_relevance") in {"required_ac", "public_contract"}
        or (
            _is_true(record.get("introduced_or_worsened_by_wave"))
            and supported
            and material_impact
        )
        or (
            supported
            and material_impact
            and record.get("containment") in {"detect_only", "none", "unverified"}
        )
        or (
            supported
            and record.get("attacker_reachability") is True
            and record.get("authority_delta") in {"material", "critical"}
            and record.get("containment") != "preventive"
        )
    )


def derive_review_depth(record: Mapping[str, Any], *, disposition: str | None = None) -> str:
    if any(record.get(name) is True for name in FULL_COUNCIL_TRIGGERS):
        return "full"
    if (disposition or derive_disposition(record)) in REPAIR_CHAIN_DISPOSITIONS:
        return "focused"
    return "none"


def predates_security_rule(record: Mapping[str, Any]) -> bool:
    """A synthesis written before the `security_unsettled` rule existed.

    Wave 22upa (change 22ubf): the new branch sits after `do_now`, so the old rule derived
    such a record as either `maybe_later` or `dont_do_later`. Either is accepted as written
    in an open wave and reported as the advisory `security_candidate_predates_rule`; a new
    synthesis uses the new rule.
    """
    return (
        record.get("disposition") in PRE_SECURITY_RULE_DISPOSITIONS
        and derive_disposition(record) == SECURITY_UNSETTLED
    )


def _validation_disposition(record: Mapping[str, Any], *, closed: bool) -> str:
    """The disposition the validator judges a record by.

    A closed wave's recorded dispositions stay valid as written (no re-derivation); in an
    open wave a pre-rule `maybe_later` or `dont_do_later` is accepted as written; otherwise
    the derived one.
    """
    stored = record.get("disposition")
    if closed and stored in DISPOSITIONS:
        return str(stored)
    if predates_security_rule(record):
        return str(stored)
    return derive_disposition(record)


def current_synthesis_heads(records: Iterable[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """Return the append-order current synthesis head for each finding."""

    heads: dict[str, Mapping[str, Any]] = {}
    for record in records:
        if record.get("record_type") == "finding_synthesis" and isinstance(record.get("finding_id"), str):
            heads[str(record["finding_id"])] = record
    return heads


def _waiver_verification_settled(head: Mapping[str, Any]) -> bool:
    if head.get("blocking_required_lanes"):
        return False
    return head.get("repair_execution_state") == "completed" or (
        head.get("repair_execution_state") == "not_required"
        and (head.get("disposition") == "not_issue" or _shown_unreachable(head))
    )


def operator_waiver_history(
    records: Iterable[Mapping[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Project ordinary waivers and linked delivery proof from ledger order."""
    rows = tuple(records)
    if not any(
        row.get("record_type") == "finding_synthesis" and row.get("blocking") is True
        and row.get("repair_execution_state") == "operator_waived"
        for row in rows
    ):
        return {}
    heads: dict[str, Mapping[str, Any]] = {}
    evidence_by_id: dict[str, Mapping[str, Any]] = {}
    run_kinds: dict[str, Any] = {}
    waivers: dict[str, list[dict[str, Any]]] = {}
    delivery_started = False
    for position, row in enumerate(rows):
        record_type = row.get("record_type")
        if record_type == "executable_evidence":
            evidence_by_id[str(row.get("evidence_record_id"))] = row
        elif record_type == "review_run":
            kind = row.get("run_kind")
            run_kinds[str(row.get("review_run_id"))] = kind
            delivery_started |= kind == "initial_delivery"
        elif record_type == "finding_synthesis":
            finding_id = row.get("finding_id")
            if not isinstance(finding_id, str):
                continue
            previous = heads.get(finding_id)
            heads[finding_id] = row
            evidence = evidence_by_id.get(str(row.get("evidence_record_id")), {})
            kind = run_kinds.get(str(row.get("review_run_id")))
            history = waivers.get(finding_id, [])
            obligation = history[-1] if history and history[-1]["pending"] else None
            settled_deferral = obligation is not None and (
                row.get("repair_execution_state") == "operator_waived"
                and _nonempty_string(row.get("waiver_deferred_to"))
                and is_operator_finding_evidence(evidence)
            )
            if settled_deferral:
                # Change 25h7t: the operator deferred the owed verification to a
                # named wave or spec. It is settled for this wave, never verified.
                obligation["pending"] = False
                obligation["deferred_to"] = row["waiver_deferred_to"]
                obligation["deferral_record_id"] = row.get("record_id")
            elif obligation is not None:
                context = evidence.get("verification_context") or {}
                if (
                    kind == "repair_start"
                    and delivery_started
                    and evidence.get("phase") == "delivery"
                    and set(_string_items(row.get("blocking_required_lanes")))
                    == set(obligation["required_lanes"])
                ):
                    obligation["repair_cycle"] = row.get("cycle")
                if (
                    kind == "reverification"
                    and obligation["repair_cycle"] is not None
                    and obligation["repair_cycle"] == row.get("cycle")
                    and evidence.get("phase") == "delivery"
                    and evidence.get("execution_status") == "executed"
                    and context.get("actor") != "operator"
                    and context.get("fresh_context") is True
                    and context.get("independent") is True
                    and _waiver_verification_settled(row)
                ):
                    obligation["pending"] = False
                    obligation["verification_record_id"] = row.get("record_id")
                continue
            if (
                previous is not None and row.get("blocking") is True
                and row.get("repair_execution_state") == "operator_waived"
                and _operator_waiver_evidence(evidence)
            ):
                waivers.setdefault(finding_id, []).append({
                    "head": row,
                    "position": position,
                    "required_lanes": (
                        list(obligation["required_lanes"])
                        if settled_deferral
                        else _string_items(previous.get("blocking_required_lanes"))
                    ),
                    "pending": row.get("waiver_verify_at_delivery") is True,
                    "repair_cycle": None,
                    "verification_record_id": None,
                    "deferred_to": row["waiver_deferred_to"] if settled_deferral else None,
                    "deferral_record_id": row.get("record_id") if settled_deferral else None,
                })
    return waivers


def pending_waiver_verification(
    records: Iterable[Mapping[str, Any]], finding_id: str | None,
) -> dict[str, Any] | None:
    if not finding_id:
        return None
    history = operator_waiver_history(records).get(finding_id)
    return history[-1] if history and history[-1]["pending"] else None


def _waiver_affects_delivery(waiver: Mapping[str, Any], signoff_key: str) -> bool:
    head = waiver["head"]
    return _finding_affects_signoff(head, signoff_key, approval_phase="delivery") or (
        (head.get("waiver_verify_at_delivery") is True or bool(waiver.get("deferred_to")))
        and canonical_signoff_key(signoff_key)
        in {canonical_signoff_key(lane) for lane in waiver["required_lanes"]}
    )


def operator_waiver_details(
    records: Iterable[Mapping[str, Any]], *, signoff_key: str | None = None,
) -> list[dict[str, Any]]:
    """Current risk decisions and the follow-up state they still carry."""
    rows = tuple(records)
    heads = current_synthesis_heads(rows)
    details = []
    for finding_id, history in operator_waiver_history(rows).items():
        waiver = history[-1]
        head = waiver["head"]
        if head is not heads[finding_id] and not head.get("waiver_verify_at_delivery"):
            continue
        if signoff_key and not _waiver_affects_delivery(waiver, signoff_key):
            continue
        details.append({
            "finding_id": finding_id,
            **{field: head[field] for field in OPERATOR_CLOSE_WAIVER_FIELDS},
            "pending": waiver["pending"],
            "verification_record_id": waiver["verification_record_id"],
            "deferred_to": waiver["deferred_to"],
        })
    return details


def review_evidence_summary(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Produce the compact human-facing summary for the detailed machine ledger."""

    rows = tuple(records)
    heads = current_synthesis_heads(rows)
    dispositions = {name: 0 for name in (*_SUMMARY_DISPOSITIONS, SECURITY_UNSETTLED)}
    for head in heads.values():
        disposition = str(head.get("disposition", ""))
        if disposition in dispositions:
            dispositions[disposition] += 1
    return {
        "records": len(rows),
        "runs": sum(row.get("record_type") == "review_run" for row in rows),
        "findings": len(heads),
        "current_dispositions": dispositions,
    }


def review_evidence_summary_line(records: Iterable[Mapping[str, Any]]) -> str:
    summary = review_evidence_summary(records)
    dispositions = summary["current_dispositions"]
    current = ", ".join(f"{name} {dispositions[name]}" for name in _SUMMARY_DISPOSITIONS)
    if dispositions[SECURITY_UNSETTLED]:
        current += f", {SECURITY_UNSETTLED} {dispositions[SECURITY_UNSETTLED]}"
    return f"Machine review state — {summary['findings']} findings; current: {current}"


def _markdown_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def review_evidence_human_table(records: Iterable[Mapping[str, Any]]) -> str:
    """Render a concise current-head table; JSONL remains the canonical store."""

    heads = current_synthesis_heads(records)
    lines = [
        "| Current finding | Disposition | Open block | Repair | Approval recheck |",
        "| --- | --- | --- | --- | --- |",
    ]
    if not heads:
        lines.append("| — | — | — | — | — |")
        return "\n".join(lines)
    for finding_id in sorted(heads):
        head = heads[finding_id]
        affected = head.get("approval_recheck_lanes")
        if not isinstance(affected, list):
            affected = list(
                dict.fromkeys(
                    [
                        *head.get("source_lanes", []),
                        *head.get("blocking_required_lanes", []),
                    ]
                )
            )
        repair_state = head.get("repair_execution_state")
        open_block = bool(head.get("blocking_required_lanes")) or bool(
            head.get("blocking") is True
            and repair_state not in {"completed", "operator_waived"}
        )
        values = (
            finding_id,
            head.get("disposition", "—"),
            "yes" if open_block else "no",
            repair_state or "—",
            ", ".join(str(item) for item in affected) or "—",
        )
        lines.append("| " + " | ".join(_markdown_cell(value) for value in values) + " |")
    return "\n".join(lines)


def approval_record_phase(record: Mapping[str, Any]) -> str:
    """Return phase currency for new and immutable historical approvals."""

    explicit = record.get("approval_phase")
    if explicit in APPROVAL_PHASES:
        return str(explicit)
    return (
        "readiness"
        if canonical_approval_claim_id(record.get("claim_id"))
        == f"approval:{COUNCIL_READINESS_SIGNOFF_KEY}"
        else "delivery"
    )


def _approval_rows(
    records: Iterable[Mapping[str, Any]],
    *,
    approval_phase: str | None = None,
) -> dict[str, tuple[int, Mapping[str, Any]]]:
    # Keyed by the CANONICAL claim (wave 1zyb4): an approval recorded under
    # either council spelling is one claim, so the latest record decides.
    return {
        canonical_approval_claim_id(record.get("claim_id")): (position, record)
        for position, record in enumerate(records)
        if record.get("record_type") == "executable_evidence"
        and record.get("claim_kind") == "approval"
        and record.get("required_for_approval") is True
        and record.get("phase") == "delivery"
        and record.get("execution_status") == "executed"
        and (
            approval_phase is None
            or approval_record_phase(record) == approval_phase
        )
    }


# Change 23q1h: the criterion status a council-delivery or operator-signoff
# approval saw. The tool appends it as the final line of the record's free-text
# `limitations`, which earlier frameworks accept; no record field is added.
CRITERION_STATUS_LINE_PREFIX = "Criterion status when recorded: "
CRITERION_STATUS_SIGNOFF_KEYS = (COUNCIL_DELIVERY_SIGNOFF_KEY, "operator-signoff")


def criterion_note_hash(notes: Iterable[str]) -> str:
    """First 12 hex characters of SHA-256 over the notes joined by ``\\n``; ``""`` for none."""

    notes = tuple(notes)
    if not notes:
        return ""
    return hashlib.sha256("\n".join(notes).encode("utf-8")).hexdigest()[:12]


def criterion_status_map(
    change_texts: Mapping[str, str],
) -> dict[str, dict[str, dict[str, Any]]]:
    """Per change id, each criterion with a leading AC id that is deferred or noted.

    Items and notes are read by ``gardener_metadata.criterion_statuses``, the
    reading the review-policy digest uses. A duplicate AC id keeps its first
    criterion.
    """

    import gardener_metadata

    result: dict[str, dict[str, dict[str, Any]]] = {}
    for change_id, text in change_texts.items():
        entries: dict[str, dict[str, Any]] = {}
        for status in gardener_metadata.criterion_statuses(text):
            if not (status["deferred"] or status["notes"]):
                continue
            ac_id = change_doc_checklist.leading_ac_id(str(status["text"]))
            if ac_id is None:
                continue
            entries.setdefault(ac_id, {
                "deferred": bool(status["deferred"]),
                "note": criterion_note_hash(status["notes"]),
            })
        result[change_id] = entries
    return result


def format_criterion_status_line(status_map: Mapping[str, Any]) -> str:
    """The recorded line: the prefix and compact, key-sorted ASCII JSON."""

    return CRITERION_STATUS_LINE_PREFIX + json.dumps(
        status_map, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    )


def parse_criterion_status_line(limitations: Any) -> dict[str, dict[str, dict[str, Any]]] | None:
    """The map from the FINAL line of ``limitations``; ``None`` when absent or malformed."""

    if not isinstance(limitations, str):
        return None
    last = limitations.split("\n")[-1]
    if not last.startswith(CRITERION_STATUS_LINE_PREFIX):
        return None
    try:
        value = json.loads(last[len(CRITERION_STATUS_LINE_PREFIX):])
    except ValueError:
        return None
    if not isinstance(value, dict):
        return None
    for entries in value.values():
        if not isinstance(entries, dict):
            return None
        for entry in entries.values():
            if (
                not isinstance(entry, dict)
                or set(entry) != {"deferred", "note"}
                or not isinstance(entry["deferred"], bool)
                or not isinstance(entry["note"], str)
            ):
                return None
    return value


def criterion_status_changes(
    recorded: Mapping[str, Mapping[str, Mapping[str, Any]]],
    current: Mapping[str, Mapping[str, Mapping[str, Any]]],
) -> list[tuple[str, str, str]]:
    """``(change id, AC id, case)`` for each criterion narrowed after the record.

    Only change ids the record lists are compared. A criterion deferred or
    noted now is reported when it was not recorded (``deferred`` or
    ``noted``), when it is deferred now and was recorded as not deferred
    (``deferred``), or when its note hash differs (``note changed``). A
    criterion recorded but now neither deferred nor noted is not reported.
    """

    changes: list[tuple[str, str, str]] = []
    for change_id in sorted(recorded):
        then_entries = recorded[change_id]
        for ac_id, now in sorted((current.get(change_id) or {}).items()):
            then = then_entries.get(ac_id)
            if then is None:
                case = "deferred" if now["deferred"] else "noted"
            elif now["deferred"] and not then["deferred"]:
                case = "deferred"
            elif now["note"] != then["note"]:
                case = "note changed"
            else:
                continue
            changes.append((change_id, ac_id, case))
    return changes


UNSETTLED_SECURITY_NEXT_ACTION = (
    "operator decision required: settle by fresh evidence, or the operator closes it"
)


def security_candidate_state(
    records: Iterable[Mapping[str, Any]],
) -> dict[str, tuple[dict[str, Any], ...]]:
    """Classify the current security-candidate heads (wave 22upa, change 22ubf).

    ``unsettled``: a head stored `security_unsettled` and `pending`; it holds
    `operator-signoff` withheld, and names its unverified gate factors and any operator
    waiver a reconsideration superseded. ``waived``: the operator closed it
    (`operator_waived`), with the waiver and the operator identity from its linked
    evidence. ``predates``: a `maybe_later` or `dont_do_later` head written before the rule existed that
    would now derive `security_unsettled`. ``shown_unreachable`` (change 23z8z): a real head
    in none of those classes whose judgment records it as shown unreachable
    (`unsupported_reachability` with `supported_reachability: false`) while at least one
    gate factor is `unverified` under the rule `unsettled_security_factors` applies to a
    head that is not exempt; it is accepted, holds no signoff and is reported as an
    advisory with its trigger. Reads stored state; never re-judges a head.
    """

    rows = tuple(records)
    evidence_by_id = {
        str(record.get("evidence_record_id")): record
        for record in rows
        if record.get("record_type") == "executable_evidence"
    }
    unsettled: list[dict[str, Any]] = []
    waived: list[dict[str, Any]] = []
    predates: list[dict[str, Any]] = []
    shown_unreachable: list[dict[str, Any]] = []
    # Change 230k6: a reconsideration supersedes an operator close without erasing it; the
    # latest superseded waiver of each finding stays named beside its new head.
    superseded_waivers: dict[str, str] = {}
    for record in rows:
        if (
            record.get("record_type") == "finding_synthesis"
            and record.get("repair_execution_state") == "operator_waived"
            and _nonempty_string(record.get("waiver_id"))
        ):
            superseded_waivers[str(record.get("finding_id"))] = str(record["waiver_id"])
    for finding_id, head in current_synthesis_heads(rows).items():
        stored = head.get("disposition")
        repair_state = head.get("repair_execution_state")
        trigger = head.get("promotion_trigger")
        trigger = str(trigger) if _nonempty_string(trigger) else None
        if stored == SECURITY_UNSETTLED and repair_state == "pending":
            unsettled.append({
                "finding_id": str(finding_id),
                "promotion_trigger": trigger,
                "unverified_factors": unsettled_security_factors(head),
                "superseded_waiver_id": superseded_waivers.get(str(finding_id)),
            })
        elif stored == SECURITY_UNSETTLED and repair_state == "operator_waived":
            evidence = evidence_by_id.get(str(head.get("evidence_record_id")))
            context = evidence.get("verification_context") if isinstance(evidence, Mapping) else None
            context = context if isinstance(context, Mapping) else {}
            operator = context.get("operator")
            local_user = context.get("local_user")
            waived.append({
                "finding_id": str(finding_id),
                "promotion_trigger": trigger,
                **{field: head.get(field) for field in OPERATOR_CLOSE_WAIVER_FIELDS},
                "actor": context.get("actor"),
                "operator_handle": (
                    operator.get("handle") if isinstance(operator, Mapping) else None
                ),
                "local_account": (
                    local_user.get("name") if isinstance(local_user, Mapping) else None
                ),
                "attested_by": context.get("attested_by"),
            })
        elif predates_security_rule(head):
            predates.append({
                "finding_id": str(finding_id),
                "promotion_trigger": trigger,
                "disposition": str(head.get("disposition")),
                "unverified_factors": unsettled_security_factors(head),
            })
        elif head.get("validation_status") == "real" and _shown_unreachable(head):
            factors = _unverified_security_gate_factors(head)
            if factors:
                shown_unreachable.append({
                    "finding_id": str(finding_id),
                    "promotion_trigger": trigger,
                    "disposition": str(head.get("disposition")),
                    "unverified_factors": factors,
                })
    return {
        "unsettled": tuple(unsettled),
        "waived": tuple(waived),
        "predates": tuple(predates),
        "shown_unreachable": tuple(shown_unreachable),
    }


def delivery_intent_not_established(records: Iterable[Mapping[str, Any]]) -> bool:
    """True when the latest council-delivery verdict is ``does_not``.

    Wave 21j63: Review and Close surface it as an advisory, once that
    approval is also current, so the operator sees it before signing off;
    it never blocks.
    """

    council = _approval_rows(tuple(records), approval_phase="delivery").get(
        f"approval:{COUNCIL_DELIVERY_SIGNOFF_KEY}"
    )
    return council is not None and council[1].get(INTENT_FIT_FIELD) == INTENT_FIT_NOT_ESTABLISHED


def _readiness_binding_reused(
    rows: Sequence[Mapping[str, Any]], approval_position: int, approval: Mapping[str, Any], key: str,
) -> bool:
    """Check each receipt transition since the actual review, in ledger order."""
    original = approval.get("policy_receipt_id")
    if not original or not approval.get("evidence_record_id"):
        return False
    previous = None
    crossed = False
    for position, record in enumerate(rows):
        if record.get("record_type") != REVIEW_POLICY_RECEIPT_RECORD_TYPE:
            continue
        if position > approval_position:
            if not crossed and (previous or {}).get("receipt_id") != original:
                return False
            if not review_policy.readiness_narrowing_covers(previous, record, key):
                return False
            crossed = True
        previous = record
    return crossed


def stale_readiness_receipt_ids(
    records: Iterable[Mapping[str, Any]],
    required_keys: Iterable[str] | None = None,
) -> tuple[str, ...]:
    """Receipt bindings still held by each signoff's latest readiness approval."""
    rows = tuple(records)
    current = current_policy_receipt(rows)
    if current is None:
        return ()
    required = None if required_keys is None else {canonical_signoff_key(key) for key in required_keys}
    return tuple(dict.fromkeys(
        str(approval["policy_receipt_id"])
        for claim, (position, approval) in _approval_rows(rows, approval_phase="readiness").items()
        if required is None or claim.removeprefix("approval:") in required
        if approval.get("policy_receipt_id")
        and approval["policy_receipt_id"] != current["receipt_id"]
        and not _readiness_binding_reused(rows, position, approval, claim.removeprefix("approval:"))
    ))


def _focused_current_documents_valid(root: Path, wave_md: Path, receipt: Mapping[str, Any]) -> bool:
    """Validate current document hashes without selecting policy or writing."""
    import contained_files

    inputs = receipt.get("policy_inputs")
    if not isinstance(inputs, dict) or not isinstance(inputs.get("changes"), list):
        return False
    changes = inputs["changes"]
    if len(changes) > 128:
        return False
    try:
        for entry in changes:
            change_id = entry.get("change_id") if isinstance(entry, dict) else None
            if (not isinstance(change_id, str) or not re.fullmatch(r"[^/\\\x00-\x1f]{1,512}", change_id)
                    or change_id in {".", ".."}):
                return False
            path = wave_md.parent / (change_id + ".md")
            original = path.lstat()
            if not stat.S_ISREG(original.st_mode):
                return False
            raw, opened = contained_files.read_contained(root, path, max_bytes=contained_files.DEFAULT_MAX_BYTES)
            if ((original.st_dev, original.st_ino) != (opened.st_dev, opened.st_ino)
                    or hashlib.sha256(review_policy.canonical_review_policy_body(raw)).hexdigest() != entry.get("sha256")):
                return False
    except (OSError, RuntimeError, UnicodeError):
        return False
    return True


def focused_rereview(
    root: Path,
    wave_md: Path,
    records: Iterable[Mapping[str, Any]],
    required_signoff_keys: Iterable[str],
    current_inputs_valid: bool = True,
) -> dict[str, Any]:
    """Read-only review aid anchored at each lane's own last approval.

    This never determines approval currency or selects reviewers. Callers must
    supply the existing policy's required keys and current-input validation.
    """
    import wave_work

    rows = tuple(records)
    current = current_policy_receipt(rows)
    receipts = {str(row.get("receipt_id")): row for row in rows
                if row.get("record_type") == REVIEW_POLICY_RECEIPT_RECORD_TYPE}
    approvals = _approval_rows(rows, approval_phase="readiness")
    result: dict[str, Any] = {
        "lanes": [], "limitations": [], "truncated": False,
        "normalization": "Existing canonical review-policy normalization; exact raw text remains in verified snapshots.",
        "full_plan_directory": str(wave_md.parent),
        "wave_record_path": str(wave_md),
        "evidence_path": str(wave_md.with_name("events.jsonl")),
    }
    if current is None:
        result["limitations"].append("No current receipt; use normal full-plan review.")
        return result
    current_inputs_valid = bool(current_inputs_valid and _focused_current_documents_valid(root, wave_md, current))
    snapshot_cache = {}

    def snapshot(receipt):
        receipt_id = str(receipt.get("receipt_id"))
        if receipt_id not in snapshot_cache:
            snapshot_cache[receipt_id] = wave_work.read_snapshot(root, wave_md, receipt)
        return snapshot_cache[receipt_id]

    seen = set()
    for supplied_key in required_signoff_keys:
        key = canonical_signoff_key(str(supplied_key))
        if key in seen:
            continue
        seen.add(key)
        approved = approvals.get(f"approval:{key}")
        if approved is None:
            continue  # Newly required lanes keep their normal initial review.
        approval = approved[1]
        baseline_id = str(approval.get("policy_receipt_id", ""))
        if baseline_id == current.get("receipt_id") or _readiness_binding_reused(rows, approved[0], approval, key):
            continue
        baseline = receipts.get(baseline_id)
        lane: dict[str, Any] = {
            "signoff_key": key, "baseline_receipt_id": baseline_id,
            "target_receipt_id": current["receipt_id"],
            "prior_approval": {field: approval[field] for field in (
                "evidence_record_id", "review_run_id", "claim_id", "artifact_or_test_id",
                "command_or_action", "observed_result", "verification_context",
            ) if field in approval},
            "section_changes": [], "documents": [], "full_plan_paths": [],
            "limitations": [], "full_review_required": False,
            "question": "Does the cumulative change since your last approval alter your verdict? Use the full amended plans and dependency context as needed to assess that delta; do not repeat an unrelated whole-document sweep.",
        }
        # Preserve access to complete prior evidence without allowing a large
        # command/result field to exhaust this optional response.
        if len(json.dumps(lane["prior_approval"], ensure_ascii=False)) > 2000:
            lane["prior_approval"] = {field: approval.get(field) for field in ("evidence_record_id", "review_run_id", "claim_id")}
            lane["limitations"].append("Prior evidence excerpt omitted; read the named record in events.jsonl.")
        if not current_inputs_valid:
            lane["limitations"].append("Current inputs are stale or unvalidated; re-Prepare and use normal full-plan review.")
        if baseline is None:
            lane["limitations"].append("Prior approved receipt is unavailable; use normal full-plan review.")
        else:
            comparison = review_policy.compare_receipt_sections(baseline, current)
            lane["section_changes"] = comparison["documents"]
            lane["limitations"].extend(comparison["limitations"])
            if current_inputs_valid:
                before, after = snapshot(baseline), snapshot(current)
                for value in (before, after):
                    if not value.get("available"):
                        lane["limitations"].append(str(value.get("notice", "Reviewed snapshot unavailable; use normal full-plan review.")))
                if before.get("available") and after.get("available"):
                    for change_id in sorted(before["documents"].keys() | after["documents"].keys()):
                        left, right = before["documents"].get(change_id, b""), after["documents"].get(change_id, b"")
                        a, b = review_policy.normalized_review_text(left), review_policy.normalized_review_text(right)
                        if a == b and change_id in before["documents"] and change_id in after["documents"]:
                            continue
                        if len(a) + len(b) > 128000 or a.count("\n") + b.count("\n") > 4096:
                            delta = ""
                            lane["limitations"].append(f"Diff for {change_id} exceeds review-brief bounds; inspect full plans and raw snapshots.")
                        else:
                            delta = "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                                for line in difflib.unified_diff(a.splitlines(keepends=True), b.splitlines(keepends=True),
                                    fromfile=f"{baseline_id}/{change_id}", tofile=f"{current['receipt_id']}/{change_id}"))
                        lane["documents"].append({"change_id": change_id, "normalized_diff": delta,
                            "before_snapshot_path": before["path"], "after_snapshot_path": after["path"]})
        context = current.get("review_context", {})
        if isinstance(context, dict) and not review_policy._review_context_errors(context):
            lane["full_plan_paths"] = [str(wave_md.parent / (document["change_id"] + ".md"))
                                       for document in context["documents"]]
        else:
            # Earlier receipts may still have document attribution even though
            # they predate section hints and snapshots.
            inputs = current.get("policy_inputs", {})
            entries = inputs.get("changes", []) if isinstance(inputs, dict) else []
            if isinstance(entries, list):
                lane["full_plan_paths"] = [str(wave_md.parent / (entry["change_id"] + ".md"))
                    for entry in entries if isinstance(entry, dict) and isinstance(entry.get("change_id"), str)
                    and 0 < len(entry["change_id"]) <= 512 and entry["change_id"] not in {".", ".."}
                    and not any(char in entry["change_id"] for char in "/\\\r\n")]
        lane["full_review_required"] = bool(lane["limitations"])
        result["lanes"].append(lane)
    # One aggregate character budget, including section attribution and evidence,
    # not a per-document limit that grows without bound with a large wave.
    while len(json.dumps(result, ensure_ascii=False).encode("utf-8")) > 23400:
        result["truncated"] = True
        candidates = [(len(document["normalized_diff"]), document) for lane in result["lanes"] for document in lane["documents"] if document["normalized_diff"]]
        if candidates:
            document = max(candidates, key=lambda item: item[0])[1]
            document["normalized_diff"] = ""
        else:
            candidates = [lane for lane in result["lanes"] if lane["section_changes"] or lane["full_plan_paths"] or lane["prior_approval"]]
            if candidates:
                lane = max(candidates, key=lambda item: len(json.dumps(item)))
                lane["section_changes"], lane["full_plan_paths"], lane["prior_approval"] = [], [], {}
            elif result["lanes"]:
                result["lanes"].pop()
            else:
                break
    if result["truncated"]:
        result["limitations"].append("Brief truncated; use full plans, events.jsonl and receipt snapshots for omitted text. Normal full review is required.")
        for lane in result["lanes"]:
            lane["full_review_required"] = True
    return result


def _finding_affects_signoff(
    head: Mapping[str, Any],
    signoff_key: str,
    *,
    origin_phase: str | None = None,
    approval_phase: str | None = None,
) -> bool:
    explicit = head.get("approval_recheck_lanes")
    affected = (
        {canonical_signoff_key(str(lane)) for lane in explicit}
        if isinstance(explicit, list)
        else {
            canonical_signoff_key(str(lane))
            for lane in [
                *head.get("source_lanes", []),
                *head.get("blocking_required_lanes", []),
            ]
        }
    )
    council_key = is_council_signoff_key(signoff_key)
    signoff_key = canonical_signoff_key(signoff_key)
    if signoff_key == "operator-signoff":
        return True
    # Delivery-born findings cannot reopen the crossed readiness gate. An
    # unknown phase retains the explicit lane relation for old/synthetic rows;
    # canonical ledgers always provide the executable finding phase.
    if (approval_phase or _council_approval_phase(signoff_key)) == "readiness" and origin_phase == "delivery":
        return False
    if council_key:
        return (
            signoff_key in affected
            or any(actor in affected for actor in COUNCIL_ACTORS)
            or head.get("review_depth") == "full"
        )
    return signoff_key in affected


def _finding_origin_phases(records: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Return each finding's phase from its linked root synthesis and run.

    The sealing run is the phase authority. Raw finding evidence is not
    authoritative until a synthesis seals it, and its mutable ``phase`` field
    cannot relabel a delivery finding as readiness-origin.
    """

    rows = tuple(records)
    runs_by_id = {
        str(record.get("review_run_id")): record
        for record in rows
        if record.get("record_type") == "review_run"
        and isinstance(record.get("review_run_id"), str)
    }
    result: dict[str, str] = {}
    for record in rows:
        if record.get("record_type") != "finding_synthesis":
            continue
        if record.get("supersedes_record_id") is not None:
            continue
        finding_id = record.get("finding_id")
        if not isinstance(finding_id, str) or finding_id in result:
            continue
        run = runs_by_id.get(str(record.get("review_run_id")))
        run_kind = run.get("run_kind") if run else None
        if run_kind == "readiness":
            result[finding_id] = "readiness"
        elif run_kind in {
            "initial_delivery",
            # Historical ledgers could introduce a delivery finding directly
            # in a repair/checkpoint run. The current builder requires an
            # existing head, but those closed chains remain delivery-origin.
            "repair_start",
            "reverification",
            "convergence_checkpoint",
        }:
            result[finding_id] = "delivery"
    return result


def finding_origin_phase(
    records: Iterable[Mapping[str, Any]], finding_id: str
) -> str | None:
    """Return the canonical sealed origin phase for one finding."""

    return _finding_origin_phases(records).get(str(finding_id))


def _guided_repair_cycle(records: Iterable[Mapping[str, Any]]) -> int:
    """Return the one wave-global cycle a new repair_start may legally join."""

    rows = tuple(dict(record) for record in records)
    repair_cycles = {
        int(record["cycle"])
        for record in rows
        if record.get("record_type") == "review_run"
        and record.get("run_kind") in {"repair_start", "reverification"}
        and isinstance(record.get("cycle"), int)
        and not isinstance(record.get("cycle"), bool)
        and int(record["cycle"]) >= 1
    }
    if not repair_cycles:
        return 1
    completed, _errors = _repair_cycle_progress(rows)
    highest = max(repair_cycles)
    return highest + 1 if highest in completed else highest


wave_status_match = change_doc_checklist.wave_status_match


def wave_record_closed(wave_text: str | None) -> bool:
    """Only an unambiguous closed header exempts a record from current review."""
    status = wave_status_match(wave_text)
    return status is not None and status.group(1).lower() == "closed"


def wave_record_historical(wave_text: str | None) -> bool:
    """Identify historical records independently of successful delivery."""
    status = wave_status_match(wave_text, allow_backticks=True)
    return status is not None and status.group(1).lower() in change_doc_checklist.HISTORICAL_CONTAINER_STATUSES


def receipt_change_ids(receipt: Mapping[str, Any] | None) -> frozenset[str] | None:
    """The change ids a review-policy receipt lists, or None without that data.

    The data is the receipt's ``policy_inputs.changes`` list. A missing or
    non-list value is no data; an empty list is data (no change listed).
    """
    if not isinstance(receipt, Mapping):
        return None
    inputs = receipt.get("policy_inputs")
    changes = inputs.get("changes") if isinstance(inputs, Mapping) else None
    if not isinstance(changes, list):
        return None
    return frozenset(
        str(entry["change_id"])
        for entry in changes
        if isinstance(entry, Mapping) and isinstance(entry.get("change_id"), str)
    )


def delivery_approval_admissions(
    rows: tuple[Mapping[str, Any], ...],
    approval_position: int,
    current_receipt: Mapping[str, Any] | None,
) -> tuple[str, ...]:
    """Change ids admitted after a delivery approval was recorded (change 23q1g).

    The receipt in force at the approval is the last ``review_policy_receipt``
    whose ledger index is below the approval's; the ledger is append-only, so
    order is the record of what was in force. Ids are compared whole. When no
    receipt precedes the approval, or either receipt has no change-set data,
    nothing is reported, so the approval stays current.
    """
    if current_receipt is None or approval_position < 0:
        return ()
    in_force = None
    for row in rows[:approval_position]:
        if row.get("record_type") == review_policy.REVIEW_POLICY_RECEIPT_RECORD_TYPE:
            in_force = row
    if in_force is None:
        return ()
    before = receipt_change_ids(in_force)
    now = receipt_change_ids(current_receipt)
    if before is None or now is None:
        return ()
    return tuple(sorted(now - before))


_DELIVERY_ADVISORY_SECTION_NAMES = frozenset({"requirements", "acceptance criteria"})


def delivery_section_change_advisories(
    records: Iterable[Mapping[str, Any]],
) -> tuple[dict[str, Any], ...]:
    """Requirements or criteria text changed since a delivery approval (change 23q1g).

    Advisory only: it never changes an approval's currency and is never
    written into the persisted status text. For each receipt in force at a
    latest delivery approval that is not the current receipt, the existing
    section comparison is filtered to Requirements and Acceptance Criteria of
    changes both receipts list. When the comparison is unavailable (the
    normalizer differs, or a receipt has no review context) the entry says
    so with the comparison's limitations.
    """
    rows = tuple(dict(record) for record in records)
    current = current_policy_receipt(rows)
    if current is None:
        return ()
    receipt_type = review_policy.REVIEW_POLICY_RECEIPT_RECORD_TYPE
    in_force_by_id: dict[str, dict[str, Any]] = {}
    for claim, (position, _record) in _approval_rows(rows, approval_phase="delivery").items():
        in_force = None
        for row in rows[:position]:
            if row.get("record_type") == receipt_type:
                in_force = row
        if in_force is None or in_force.get("receipt_id") == current.get("receipt_id"):
            continue
        entry = in_force_by_id.setdefault(
            str(in_force.get("receipt_id")), {"receipt": in_force, "signoff_keys": []}
        )
        entry["signoff_keys"].append(claim.removeprefix("approval:"))
    advisories: list[dict[str, Any]] = []
    for receipt_id, entry in sorted(in_force_by_id.items()):
        comparison = review_policy.compare_receipt_sections(entry["receipt"], current)
        base = {
            "in_force_receipt_id": receipt_id,
            "current_receipt_id": str(current.get("receipt_id")),
            "signoff_keys": sorted(entry["signoff_keys"]),
        }
        if not comparison["available"]:
            advisories.append({
                **base, "available": False, "changes": [],
                "limitations": list(comparison["limitations"]),
            })
            continue
        changes = []
        for document in comparison["documents"]:
            if document.get("status") != "changed":
                continue
            sections = sorted({
                str(section["heading"])
                for section in document.get("sections", [])
                if str(section.get("key", "")).split(":", 1)[-1]
                in _DELIVERY_ADVISORY_SECTION_NAMES
            })
            if sections:
                changes.append({"change_id": document["change_id"], "sections": sections})
        if changes:
            advisories.append({**base, "available": True, "changes": changes, "limitations": []})
    return tuple(advisories)


def review_authority_projection(
    records: Iterable[Mapping[str, Any]],
    required_signoff_keys: Iterable[str],
    *,
    approval_phase: str | None = None,
    required_run_kind: str | None = None,
    wave_closed: bool = False,
    rerecord_signoff_keys: Iterable[str] = (),
) -> dict[str, Any]:
    """Derive the canonical structured current-state and guided actions.

    This is the single structured projection consumed by the legacy status/list
    presentations and the guided review surface.  It deliberately owns the
    approval-affect relation so callers never parse ``why`` prose or reproduce
    ``_finding_affects_signoff``.

    Change 23q1g: a delivery-phase approval (decided by
    ``approval_record_phase``) is not current when the current receipt lists a
    change id absent from the receipt in force when it was recorded.
    ``wave_closed`` is the wave record's status; a closed wave's status is
    never re-derived under that rule. The default applies the rule, so a
    caller that forgets to pass the status shows a difference rather than
    silently disabling it.

    Change 23q1h: ``rerecord_signoff_keys`` names current approvals the
    delivery gate requires to be recorded again; each gets the approval
    action while its status row is left as the ledger reads it.
    """

    rerecord = {canonical_signoff_key(key) for key in rerecord_signoff_keys}
    rows = tuple(dict(record) for record in records)
    if approval_phase is not None and approval_phase not in APPROVAL_PHASES:
        raise ValueError("approval_phase must be readiness or delivery")
    selected_projection_phase = approval_phase or "delivery"
    heads = current_synthesis_heads(rows)
    waiver_history = operator_waiver_history(rows)
    finding_origin_phases = _finding_origin_phases(rows)
    current_receipt = current_policy_receipt(rows)
    selection = (current_receipt or {}).get("small_change")
    positions = {id(record): position for position, record in enumerate(rows)}
    receipt_position = positions.get(id(current_receipt), -1)
    guided_repair_cycle = _guided_repair_cycle(rows)
    # Wave 22upa (change 22ubf): stored `security_unsettled` + `pending` heads hold
    # `operator-signoff` withheld; lane rows are unaffected.
    unsettled_candidates = security_candidate_state(rows)["unsettled"]
    runs_by_id = {
        str(record.get("review_run_id")): record
        for record in rows
        if record.get("record_type") == "review_run"
    }
    evidence_by_id = {
        str(record.get("evidence_record_id")): record
        for record in rows
        if record.get("record_type") == "executable_evidence"
    }
    required_run_present = bool(
        required_run_kind is None
        or any(
            record.get("record_type") == "review_run"
            and record.get("run_kind") == required_run_kind
            for record in rows
        )
    )
    # One row per canonical key (wave 1zyb4); the first spelling a caller
    # passes is the one the row is rendered with, so a status block that
    # already labels a council key with its earlier spelling keeps it.
    _by_canonical: dict[str, str] = {}
    for item in required_signoff_keys:
        if str(item):
            _by_canonical.setdefault(canonical_signoff_key(str(item)), str(item))
    signoff_keys = tuple(_by_canonical.values())
    signoff_phases = {
        key: approval_phase or _council_approval_phase(key) for key in signoff_keys
    }

    finding_facts: list[dict[str, Any]] = []
    for order, (finding_id, head) in enumerate(heads.items()):
        unresolved = tuple(
            str(lane)
            for lane in head.get("blocking_required_lanes", [])
            if str(lane)
        )
        disposition = derive_disposition(head)
        repair_state = head.get("repair_execution_state")
        run = runs_by_id.get(str(head.get("review_run_id")))
        run_kind = str(run.get("run_kind")) if isinstance(run, Mapping) else ""
        head_evidence = evidence_by_id.get(str(head.get("evidence_record_id")))
        verification_context = (
            head_evidence.get("verification_context")
            if isinstance(head_evidence, Mapping)
            else None
        )
        head_actor = (
            str(verification_context.get("actor"))
            if isinstance(verification_context, Mapping)
            and verification_context.get("actor")
            else ""
        )
        origin_phase = finding_origin_phases.get(str(finding_id))
        terminal = bool(
            disposition in {"not_issue", "dont_do_later"}
            or (
                repair_state in {"completed", "operator_waived", "not_required"}
                and not unresolved
            )
        )
        explicit_recheck = head.get("approval_recheck_lanes")
        approval_recheck_lanes = tuple(
            str(lane)
            for lane in (
                explicit_recheck
                if isinstance(explicit_recheck, list)
                else [
                    *head.get("source_lanes", []),
                    *head.get("blocking_required_lanes", []),
                ]
            )
            if str(lane)
        )
        finding_facts.append(
            {
                "finding_id": str(finding_id),
                "first_seen_order": order,
                "head_record_id": str(head.get("record_id") or ""),
                "cycle": head.get("cycle"),
                "run_kind": run_kind,
                "head_actor": head_actor,
                "origin_phase": origin_phase,
                "disposition": disposition,
                "blocking": head.get("blocking") is True,
                "repair_execution_state": repair_state,
                "source_lanes": tuple(
                    str(lane) for lane in head.get("source_lanes", []) if str(lane)
                ),
                "unresolved_required_lanes": unresolved,
                "approval_recheck_lanes": tuple(dict.fromkeys(approval_recheck_lanes)),
                "affected_signoff_keys": tuple(
                    key
                    for key in signoff_keys
                    if _finding_affects_signoff(
                        head, key, origin_phase=origin_phase,
                        approval_phase=signoff_phases[key],
                    )
                ),
                "terminal": terminal,
                "judgment_template": {
                    field: head.get(field)
                    for field in (
                        *REVIEW_FINDING_CORE_JUDGMENT_FIELDS,
                        *REVIEW_FINDING_REPAIR_JUDGMENT_FIELDS,
                    )
                    if field in head
                },
            }
        )

    approval_facts: list[dict[str, Any]] = []
    status_rows: list[dict[str, Any]] = []
    for key in signoff_keys:
        selected_phase = signoff_phases[key]
        approvals = _approval_rows(rows, approval_phase=selected_phase)
        approval = approvals.get(f"approval:{canonical_signoff_key(key)}")
        approval_position = approval[0] if approval is not None else -1
        approval_record = approval[1] if approval is not None else None
        context = (
            approval_record.get("verification_context")
            if isinstance(approval_record, Mapping)
            else None
        )
        expected_actor = (
            "operator"
            if key == "operator-signoff"
            else (COUNCIL_ACTOR if is_council_signoff_key(key) else key)
        )
        # Per-conjunct booleans feed BOTH the validity predicate and the
        # invalid-approval reason (1v0lz): one derivation, no drift between
        # what fails and what the operator is told failed.
        context_valid = isinstance(context, Mapping)
        # Wave 200ey (change 200ew): a council approval recorded under an
        # earlier actor name stays valid forever.
        actor_valid = context_valid and (
            is_council_actor(context.get("actor"))
            if expected_actor == COUNCIL_ACTOR
            else context.get("actor") == expected_actor
        )
        independence_valid = context_valid and (
            key == "operator-signoff"
            or (
                context.get("fresh_context") is True
                and context.get("independent") is True
            )
        )
        receipt_binding_applies = (
            approval_record is not None
            and approval_record_phase(approval_record) == "readiness"
            and "approval_phase" in approval_record
        )
        receipt_binding_current = not receipt_binding_applies or (
            current_receipt is not None
            and approval_record.get("policy_receipt_id")
            == current_receipt.get("receipt_id")
        )
        reused = False
        if not receipt_binding_current and current_receipt is not None:
            reused = _readiness_binding_reused(rows, approval_position, approval_record, canonical_signoff_key(key))
            receipt_binding_current = reused
        selected_binding_current = True
        if selection and approval_record is not None:
            if selected_phase == "delivery":
                selected_binding_current = approval_position > receipt_position
            if selection["effective_lane"] == "small" and key == "code-reviewer":
                selected_binding_current &= approval_record.get("small_change_impact") == "internal"
                if selected_phase == "delivery":
                    selected_binding_current &= bool(approval_record.get("small_change_content_digest"))
        # Change 23q1g: membership currency for delivery-phase approvals.
        admitted_after_approval: tuple[str, ...] = ()
        if (
            not wave_closed
            and approval_record is not None
            and approval_record_phase(approval_record) == "delivery"
        ):
            admitted_after_approval = delivery_approval_admissions(
                rows, approval_position, current_receipt
            )
        approval_valid = bool(
            approval_record is not None
            and actor_valid
            and independence_valid
            and receipt_binding_current
            and selected_binding_current
            and not admitted_after_approval
        )
        blocking: list[dict[str, Any]] = []
        for fact in finding_facts:
            head = heads[fact["finding_id"]]
            history = waiver_history.get(fact["finding_id"], ())
            if history:
                latest = history[-1]
                if selected_phase == "readiness" and (
                    latest["pending"] or latest["head"] is head
                    or latest["verification_record_id"] == head.get("record_id")
                ):
                    continue
                if selected_phase == "delivery":
                    affected_waivers = [
                        item for item in history
                        if _waiver_affects_delivery(item, key)
                    ]
                    verification_owed = any(item["pending"] for item in affected_waivers)
                    predates_waiver = approval_position >= 0 and any(
                        item["position"] > approval_position for item in affected_waivers
                    )
                    if verification_owed or predates_waiver:
                        blocking.append({
                            **fact, "terminal": not verification_owed,
                            "waiver_verification_owed": verification_owed,
                            "approval_predates_waiver": predates_waiver,
                        })
                        continue
                    if latest["head"] is head:
                        continue
            if fact["blocking"] is not True:
                continue
            if key not in fact["affected_signoff_keys"]:
                continue
            head_position = positions.get(id(head), -1)
            unresolved_head = not fact["terminal"]
            # An approval cannot paper over a still-open current head merely
            # by appearing later in the ledger. A terminal repair, however,
            # only stales approvals that predate that repair.
            if unresolved_head or approval_position < head_position:
                blocking.append(fact)
        if blocking:
            finding_ids = [fact["finding_id"] for fact in blocking]
            unresolved_facts = [fact for fact in blocking if not fact["terminal"]]
            repaired_facts = [fact for fact in blocking if fact["terminal"]]
            unresolved = sorted(
                {
                    lane
                    for fact in unresolved_facts
                    for lane in fact["unresolved_required_lanes"]
                }
            )
            if unresolved_facts:
                why = "blocking findings: " + ", ".join(
                    fact["finding_id"] for fact in unresolved_facts[:8]
                )
                if any(fact.get("waiver_verification_owed") for fact in unresolved_facts):
                    why += "; delivery verification is still owed under an operator waiver"
            elif any(fact.get("approval_predates_waiver") for fact in repaired_facts):
                why = "approval predates an affected operator waiver: " + ", ".join(
                    fact["finding_id"] for fact in repaired_facts[:8]
                )
            else:
                why = "repaired findings require fresh approval: " + ", ".join(
                    fact["finding_id"] for fact in repaired_facts[:8]
                )
            if len(finding_ids) > 8:
                why += f" (+{len(finding_ids) - 8} more; see events.jsonl)"
            if any(fact.get("waiver_verification_owed") for fact in unresolved_facts):
                next_action = "complete the owed delivery verification, then record approval for " + key
            elif unresolved:
                why += "; unresolved lanes: " + ", ".join(unresolved)
                next_action = (
                    "record independent reverification for "
                    + ", ".join(unresolved)
                    + ", then re-approve "
                    + key
                )
            else:
                next_action = f"record a fresh independent approval for {key}"
            state = "withheld"
        elif approval_valid:
            state = "approved"
            actor = context["actor"]
            action = ("operator authorized closure" if actor == "operator"
                      else f"{actor} approved {selected_phase}")
            why = f"{action} after every affected repair"
            if selected_phase == "delivery" and not receipt_binding_applies:
                why += " (not receipt-bound)"
            if reused:
                why = (
                    f"{action} on `{approval_record['policy_receipt_id']}`. "
                    f"Reused evidence `{approval_record['evidence_record_id']}` covers "
                    f"this obligation on `{current_receipt['receipt_id']}` through each policy narrowing"
                )
            why += _recorder_provenance(context)
            next_action = "none"
        else:
            state = "pending"
            if approval_record is None:
                why = "no current executed approval"
            elif not selected_binding_current:
                why = "the selected review policy requires fresh evidence against the current receipt and internal impact"
            elif admitted_after_approval:
                listed = ", ".join(f"`{item}`" for item in admitted_after_approval[:8])
                if len(admitted_after_approval) > 8:
                    listed += f" (+{len(admitted_after_approval) - 8} more)"
                why = (
                    "approval predates the admission of "
                    f"{_vocab.tier_noun('item', plural=len(admitted_after_approval) > 1)} "
                    f"{listed}: the receipt in force when it was recorded did not list "
                    f"{'them' if len(admitted_after_approval) > 1 else 'it'}"
                )
            elif not context_valid:
                why = (
                    "approval evidence has a missing or malformed "
                    "verification context"
                )
            elif not actor_valid:
                why = (
                    "approval evidence has an invalid actor: recorded "
                    f"`{context.get('actor')}`, expected `{expected_actor}`"
                )
            elif not independence_valid:
                why = (
                    "approval evidence lacks independence: fresh_context and "
                    "independent must both be true"
                )
            elif current_receipt is None:
                why = (
                    "approval binding is stale: pinned receipt "
                    f"`{approval_record.get('policy_receipt_id')}` has no "
                    "current receipt on the ledger"
                )
            else:
                why = (
                    "approval binding is stale: pinned receipt "
                    f"`{approval_record.get('policy_receipt_id')}` does not "
                    "match current receipt "
                    f"`{current_receipt.get('receipt_id')}`"
                )
            next_action = f"record approval evidence for {key}"
        operator_unsettled = bool(
            unsettled_candidates and canonical_signoff_key(key) == "operator-signoff"
        )
        if operator_unsettled:
            listed = "; ".join(
                f"{candidate['finding_id']} (promotion trigger: "
                f"{candidate['promotion_trigger'] or 'none recorded'})"
                for candidate in unsettled_candidates[:8]
            )
            if len(unsettled_candidates) > 8:
                listed += f" (+{len(unsettled_candidates) - 8} more; see events.jsonl)"
            unsettled_why = "unsettled security candidates: " + listed
            why = f"{why}; {unsettled_why}" if state == "withheld" else unsettled_why
            next_action = UNSETTLED_SECURITY_NEXT_ACTION
            state = "withheld"
        known_bad_na_reason = None
        if (approval_record is not None and _specialist_readiness_record(approval_record)
                and "known_bad_detected" in approval_record
                and approval_record["known_bad_detected"] is None):
            known_bad_na_reason = str(approval_record.get("known_bad_detection_method", ""))
            why += "; known-bad control not applicable: " + known_bad_na_reason
        status_row = {
            "signoff_key": key,
            "state": state,
            "why": why,
            "next_action": next_action,
        }
        if known_bad_na_reason is not None:
            status_row["known_bad_not_applicable_reason"] = known_bad_na_reason
        status_rows.append(status_row)
        # Presence, validity and finding currency are different facts. Keep
        # the historical status vocabulary while exposing the precise cause
        # to gate callers without making them parse presentation prose.
        if approval_record is None:
            approval_state = "absent"
        elif not (context_valid and actor_valid and independence_valid):
            approval_state = "invalid"
        elif not receipt_binding_current or not selected_binding_current or admitted_after_approval:
            approval_state = "stale"
        elif blocking or operator_unsettled:
            approval_state = "withheld"
        else:
            approval_state = "approved"
        approval_facts.append(
            {
                "signoff_key": key,
                "approval_phase": selected_phase,
                "expected_actor": expected_actor,
                "approval_recorded": approval_record is not None,
                "approval_current": state == "approved",
                **({"reused_approval": {
                    "evidence_record_id": approval_record["evidence_record_id"],
                    "prior_receipt_id": approval_record["policy_receipt_id"],
                    "current_receipt_id": current_receipt["receipt_id"],
                }} if reused and state == "approved" else {}),
                "state": state,
                "approval_state": approval_state,
                "why": why,
                "next_action": next_action,
                "blocking_finding_ids": tuple(
                    fact["finding_id"] for fact in blocking
                ),
                "has_unresolved_blocking_findings": operator_unsettled or any(
                    not fact["terminal"] for fact in blocking
                ),
                "unresolved_required_lanes": tuple(unresolved if blocking else ()),
            }
        )

    actions: list[dict[str, Any]] = []
    waiver_actions: list[dict[str, Any]] = []
    continuation = {
        "source": "wf_review_event.create_response.data.review_actions",
        "fallback": "wf_review_wave",
        "fallback_when": "write_failed_or_state_became_stale",
    }
    for fact in finding_facts:
        finding_id = fact["finding_id"]
        head = heads[finding_id]
        history = waiver_history.get(finding_id, ())
        obligation = history[-1] if history and history[-1]["pending"] else None
        action_phase = "delivery" if obligation else fact["origin_phase"]
        if action_phase != selected_projection_phase:
            continue
        if not wave_closed and not obligation and _waivable_finding(head):
            kind = "operator_waiver"
            waiver_actions.append({
                "action_id": f"{kind}:{finding_id}",
                "action_kind": kind,
                "actor_role": "operator",
                "phase": selected_projection_phase,
                "state_args": _review_action_state_args(kind, {
                    "event": "finding", "finding_id": finding_id, "run_kind": "reverification",
                    "cycle": fact["cycle"] if fact["run_kind"] in {"repair_start", "reverification"}
                    else guided_repair_cycle,
                }),
                "required_caller_inputs": list(REVIEW_ACTION_CALLER_INPUTS[kind]),
                "input_schema_ref": "review_event_inputs",
                "judgment_template": None,
                "blocking_constraint": {
                    "requires_explicit_operator_instruction": True,
                    "expected_head_id": fact["head_record_id"],
                    "verify_at_delivery_available": (
                        fact["origin_phase"] == "readiness" and fact["blocking"] is True
                    ),
                },
                "legal_alternatives": [],
                "reinspect_after_success": dict(continuation),
            })
        if not obligation and (fact["terminal"] or fact["blocking"] is not True):
            continue
        if obligation and not required_run_present:
            continue
        common_state = {
            "event": "finding",
            "finding_id": fact["finding_id"],
            "source_lanes": list(fact["source_lanes"]),
            "approval_recheck_lanes": list(fact["approval_recheck_lanes"]),
        }
        awaiting_delivery_start = obligation is not None and obligation["repair_cycle"] is None
        if awaiting_delivery_start and _resolving_repair_start_context(rows, finding_id, guided_repair_cycle):
            # An older start for this finding already occupied the current aggregate cycle.
            continue
        if awaiting_delivery_start or fact["run_kind"] in {"readiness", "initial_delivery"}:
            kind = "repair_start"
            actor = "implementer"
            state_args = _review_action_state_args(kind, {
                **common_state,
                "run_kind": kind,
                "cycle": guided_repair_cycle,
                "blocking_required_lanes": (
                    list(obligation["required_lanes"]) if awaiting_delivery_start else list(fact["unresolved_required_lanes"])
                ),
            })
            actions.append(
                {
                    "action_id": f"{kind}:{fact['finding_id']}",
                    "action_kind": kind,
                    "actor_role": actor,
                    "phase": selected_projection_phase,
                    "state_args": state_args,
                    "required_caller_inputs": list(REVIEW_ACTION_CALLER_INPUTS[kind]),
                    "input_schema_ref": "review_event_inputs",
                    "judgment_template": dict(fact["judgment_template"]) if awaiting_delivery_start else None,
                    "blocking_constraint": None,
                    "legal_alternatives": [],
                    "reinspect_after_success": dict(continuation),
                }
            )
        elif fact["run_kind"] in {"repair_start", "reverification"}:
            # Historical and direct callers may have authored an actionable
            # zero-lane head. Preserve that accepted ledger shape, but give it
            # a real terminal route: one originating reviewer independently
            # reverifies the repair without pretending a lane was cleared.
            actors = fact["unresolved_required_lanes"]
            if not actors:
                actors = tuple(
                    lane
                    for lane in fact["source_lanes"]
                    if lane not in {fact["head_actor"], "implementer"}
                )
            if not actors:
                actors = tuple(
                    key
                    for key in signoff_keys
                    if key not in {
                        fact["head_actor"], "implementer", "operator-signoff"
                    }
                    and not is_council_signoff_key(key)
                )
            if not actors:
                # Compatibility route for previously accepted malformed
                # zero-lane history whose only source was the implementer.
                # The validator still enforces distinct fresh context; this
                # merely names a real reviewer role that can satisfy it.
                actors = (
                    "qa-reviewer"
                    if fact["head_actor"] == "code-reviewer"
                    else "code-reviewer"
                ,)
            for actor in actors:
                kind = "reverification"
                state_args = _review_action_state_args(kind, {
                    **common_state,
                    "run_kind": kind,
                    "cycle": fact["cycle"],
                    "blocking_required_lanes": [
                        lane
                        for lane in fact["unresolved_required_lanes"]
                        if lane != actor
                    ],
                })
                actions.append(
                    {
                        "action_id": f"{kind}:{fact['finding_id']}:{actor}",
                        "action_kind": kind,
                        "actor_role": actor,
                        "phase": selected_projection_phase,
                        "state_args": state_args,
                        "required_caller_inputs": list(REVIEW_ACTION_CALLER_INPUTS[kind]),
                        "input_schema_ref": "review_event_inputs",
                        "judgment_template": dict(fact["judgment_template"]),
                        "blocking_constraint": {
                            "must_derive_blocking": True,
                            "reason": "The finding remains blocking until its required lanes independently reverify the repair.",
                        },
                        "legal_alternatives": [],
                        "reinspect_after_success": dict(continuation),
                    }
                )

    for fact in approval_facts:
        if fact["approval_phase"] != selected_projection_phase:
            continue
        if (
            not required_run_present
            or (
                fact["approval_current"]
                and canonical_signoff_key(fact["signoff_key"]) not in rerecord
            )
            or fact["has_unresolved_blocking_findings"]
        ):
            continue
        kind = "approval"
        caller_inputs = list(REVIEW_ACTION_CALLER_INPUTS[kind])
        if fact["expected_actor"] == "operator":
            caller_inputs = [
                name for name in caller_inputs
                if name not in {"fresh_context", "independent", "integrity_checks"}
            ]
        actions.append(
            {
                "action_id": f"{kind}:{fact['signoff_key']}",
                "action_kind": kind,
                "actor_role": fact["expected_actor"],
                "phase": selected_projection_phase,
                "state_args": _review_action_state_args(kind, {
                    "event": kind,
                    "signoff_key": fact["signoff_key"],
                    "approval_phase": selected_projection_phase,
                }),
                "required_caller_inputs": caller_inputs,
                "input_schema_ref": "review_event_inputs",
                "judgment_template": None,
                "blocking_constraint": (
                    {
                        "required_evidence": {
                            INTENT_FIT_FIELD: list(INTENT_FIT_VALUES_BY_PHASE.get(
                                selected_projection_phase, INTENT_FIT_VALUES
                            )),
                        },
                        "reason": (
                            "A council approval states the intent verdict: the worst "
                            f"across every admitted {_vocab.tier_noun('item')} and the {_vocab.tier_noun('container')} Objective."
                        ),
                    }
                    if requires_intent_fit(fact["signoff_key"])
                    else None
                ),
                "legal_alternatives": [],
                "reinspect_after_success": dict(continuation),
            }
        )

    total = len(actions)
    visible = actions[:REVIEW_ACTION_CAP]
    for action in visible:
        if action["action_kind"] == "reverification":
            action["legal_alternatives"] = [
                candidate["action_id"]
                for candidate in visible
                if candidate["action_kind"] == "reverification"
                and candidate["state_args"].get("finding_id")
                == action["state_args"].get("finding_id")
                and candidate["action_id"] != action["action_id"]
            ]
        elif action["action_kind"] == "approval":
            action["legal_alternatives"] = [
                candidate["action_id"]
                for candidate in visible
                if candidate["action_kind"] == "approval"
                and candidate["action_id"] != action["action_id"]
            ]
    return {
        "phase": selected_projection_phase,
        "finding_facts": tuple(finding_facts),
        "approval_facts": tuple(approval_facts),
        "status_rows": tuple(status_rows),
        "next_actions": tuple(visible),
        "recommended_next_action": visible[0] if visible else None,
        "total_current_actions": total,
        "returned_current_actions": len(visible),
        "omitted_current_actions": total - len(visible),
        "truncated": total > REVIEW_ACTION_CAP,
        "action_cap": REVIEW_ACTION_CAP,
        "required_run_kind": required_run_kind,
        "required_run_present": required_run_present,
        **({
            "operator_waiver_options": tuple(waiver_actions[:REVIEW_ACTION_CAP]),
            "omitted_operator_waiver_options": max(0, len(waiver_actions) - REVIEW_ACTION_CAP),
        } if waiver_actions else {}),
    }


def review_status_rows(
    records: Iterable[Mapping[str, Any]],
    required_signoff_keys: Iterable[str],
    *,
    approval_phase: str | None = None,
    wave_closed: bool = False,
) -> tuple[dict[str, Any], ...]:
    """Preserve the historical presentation over the structured authority."""

    projection = review_authority_projection(
        records, required_signoff_keys, approval_phase=approval_phase,
        wave_closed=wave_closed,
    )
    return tuple(projection["status_rows"])


def review_status_human_table(
    records: Iterable[Mapping[str, Any]],
    required_signoff_keys: Iterable[str],
    *,
    wave_closed: bool = False,
) -> str:
    lines = [
        "| Signoff | Phase | State | Why | Next action |",
        "| --- | --- | --- | --- | --- |",
    ]
    records = tuple(records)
    required_signoff_keys = tuple(required_signoff_keys)
    status_rows = review_status_rows(
        records, required_signoff_keys, wave_closed=wave_closed
    )
    if not status_rows:
        lines.append("| — | — | — | — | — |")
    readiness_claims = _approval_rows(records, approval_phase="readiness")
    readiness_keys = [
        key for key in required_signoff_keys
        if _specialist_readiness_identity(key, key, "readiness")
        and f"approval:{key}" in readiness_claims
    ]
    readiness_rows = {
        row["signoff_key"]: row for row in review_status_rows(
            records, readiness_keys, approval_phase="readiness", wave_closed=wave_closed
        )
    } if readiness_keys else {}

    def append_row(row: Mapping[str, Any], phase: str) -> None:
        cells = row["signoff_key"], phase, row["state"], row["why"], row["next_action"]
        lines.append("| " + " | ".join(_markdown_cell(value) for value in cells) + " |")

    for row in status_rows:
        key = row["signoff_key"]
        if key in readiness_rows:
            append_row(readiness_rows[key], "readiness")
        append_row(row, _council_approval_phase(key))
    return "\n".join(lines)


def review_status_signoff_keys(
    records: Iterable[Mapping[str, Any]],
    base_keys: Iterable[str] = (),
) -> tuple[str, ...]:
    """Return canonical status-row identities from caller policy + ledger facts."""

    rows = tuple(dict(record) for record in records)
    keys = [str(key) for key in base_keys if str(key)]
    for record in rows:
        claim_id = str(record.get("claim_id") or "")
        if claim_id.startswith("approval:"):
            keys.append(claim_id.removeprefix("approval:"))
    for head in current_synthesis_heads(rows).values():
        lanes = head.get("approval_recheck_lanes")
        if isinstance(lanes, list):
            keys.extend(str(lane) for lane in lanes if str(lane))
    # One row per canonical key (wave 1zyb4): a council key named in either
    # spelling by config, ledger or recheck lanes is one row.
    return tuple(dict.fromkeys(canonical_signoff_key(key) for key in keys))


def required_review_status_keys(
    root: Path,
    wave_text: str,
    records: Iterable[Mapping[str, Any]] = (),
    *,
    config_override: Mapping[str, Any] | None = None,
) -> tuple[str, ...]:
    """Return every signoff row required by the wave and project policy.

    This is the single key-derivation path used by lifecycle writes, lint, and
    upgrade.  A required lane is represented even before it has an approval
    event, so absence is rendered explicitly as ``pending`` rather than being
    omitted from the current-state projection.
    """

    lanes: list[str] = []
    in_participants = False
    for raw in wave_text.splitlines():
        line = raw.strip()
        if line.startswith("## Participants"):
            in_participants = True
            continue
        if in_participants and line.startswith("## "):
            break
        if not in_participants:
            continue
        # Wave 1zlu1 (1zlu4): both rosters, readiness and delivery, are
        # listed, so the projection shows every lane required at some phase.
        match = re.match(
            r"^-\s*Required (?:review|delivery) lanes\s*:\s*(?P<lanes>.+?)\s*$",
            line,
            re.IGNORECASE,
        )
        if match:
            lanes.extend(
                value.strip().strip("`").strip()
                for value in match.group("lanes").split(",")
                if value.strip().strip("`").strip()
                and value.strip().strip("`").strip().lower() not in {"none", "—", "-"}
            )
            continue
        if not line.startswith("|") or line.startswith("|------"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) >= 2 and cells[0].lower() != "role" and "review" in cells[1].lower():
            lanes.append(cells[0])

    config: dict[str, Any] = dict(config_override or {})
    if config_override is None:
        try:
            loaded = json.loads((root / "docs" / "workflow-config.json").read_text("utf-8"))
            if isinstance(loaded, dict):
                config = loaded
        except (OSError, UnicodeError, json.JSONDecodeError):
            pass
    # Wave 1zlu1 (1zlu4): the pure phase helper on the config this function
    # holds (so `config_override` is honoured), both phases.  A non-list
    # `required_review_lanes` is reported by lint; the lanes still readable
    # (the wave-record lines) are kept.
    try:
        lanes.extend(review_policy.project_lanes_for_phase(config, "prepare"))
        lanes.extend(review_policy.project_lanes_for_phase(config, "close"))
    except ProjectLanesConfigError:
        pass

    council_keys: list[str] = []
    council = config.get("wave_review")
    normalized_policy, policy_errors = normalize_wave_review_policy(council)
    if policy_errors:
        # A malformed policy cannot weaken the rendered gate.  Lint reports
        # the configuration error separately; projection retains both keys.
        council_keys.extend(COUNCIL_SIGNOFF_KEYS)
    elif normalized_policy is not None and normalized_policy["enabled"]:
        phases = council.get("phases", {})
        prepare_key = COUNCIL_READINESS_SIGNOFF_KEY
        review_key = COUNCIL_DELIVERY_SIGNOFF_KEY
        if isinstance(phases, dict):
            for phase, default_key in (
                ("prepare", prepare_key),
                ("review", review_key),
            ):
                value = phases.get(phase, {})
                if isinstance(value, dict):
                    key = str(value.get("signoff_key") or default_key).strip()
                    if phase == "prepare":
                        prepare_key = key
                    else:
                        review_key = key
        council_keys.append(prepare_key)
        mode = normalized_policy["delivery_mode"]
        receipt = current_policy_receipt(records)
        targeted_required = bool(
            receipt is None or receipt.get("delivery_council_required") is True
        )
        if mode == "universal" or (mode == "targeted" and targeted_required):
            council_keys.append(review_key)

    if (current_policy_receipt(records) or {}).get("small_change", {}).get("effective_lane") == "small":
        council_keys = []
    return review_status_signoff_keys(
        records,
        (*council_keys, *lanes, "operator-signoff"),
    )


# ---------------------------------------------------------------------------
# Single authority-resolution facade for lifecycle gate reads (wave 1to78).
#
# Every lifecycle gate read of review-evidence CONTENT — operator-signoff
# presence, per-lane signoff currency, council-signoff currency, and max
# severity — resolves through ``resolve_review_authority``. On a wave whose
# header carries the exact ``review-evidence-source: events.jsonl``
# declaration (or a malformed attempt at it, which fails closed) the facade
# derives exclusively from typed ``events.jsonl`` records and their
# chronology; prose signoff lines are narrative in both directions: removing
# them changes nothing and adding them satisfies nothing. On legacy
# (undeclared) waves the facade preserves the historical prose parsing
# unchanged, because prose is those waves' only signoff mechanism and their
# records are never rewritten.
#
# Required-lane ROSTER parsing (the ``## Participants`` section plus
# workflow-config) is configuration, not evidence, and deliberately stays at
# the call sites.
# ---------------------------------------------------------------------------

#: The canonical section a wave records review evidence under.  Wave 1yd99 named
#: this separately from the marker tuple: every remedy message and configuration
#: default previously read ``REVIEW_EVIDENCE_PROSE_MARKERS[0]``, so prepending a
#: recognised legacy spelling to that tuple would have silently changed what the
#: tool tells an operator to write.  The tuple is what is *recognised*; this is
#: what is *canonical*, and the two are no longer coupled by position.
REVIEW_EVIDENCE_SECTION = "## Review Evidence"
REVIEW_EVIDENCE_PROSE_MARKERS = (REVIEW_EVIDENCE_SECTION, "## Review Signoff Evidence")
PREPARE_REVIEW_EVIDENCE_MARKER = "## Prepare Review Evidence"
SIGNOFF_TOKENS = ("sign-off", "signoff", "approved", "passed", "acceptance", "complete")
SIGNOFF_POSITIVE_STATES = ("approved", "passed", "complete")


def combined_review_evidence(wave_text: str) -> str:
    """Return raw text (preserves case) of all Review Evidence / Signoff sections."""
    parts: list[str] = []
    for marker in REVIEW_EVIDENCE_PROSE_MARKERS:
        idx = wave_text.find(marker)
        if idx == -1:
            continue
        start = idx + len(marker)
        nl = wave_text.find("\n", start)
        if nl != -1:
            start = nl + 1
        tail = wave_text[start:]
        m_end = re.search(r"\n(?=## )", tail)
        body = tail[: m_end.start()] if m_end else tail
        parts.append(body)
    return "\n".join(parts)


def prepare_review_evidence(wave_text: str) -> str:
    """Return raw text of the ## Prepare Review Evidence section (prepare-phase signoffs)."""
    marker = PREPARE_REVIEW_EVIDENCE_MARKER
    idx = wave_text.find(marker)
    if idx == -1:
        return ""
    start = idx + len(marker)
    nl = wave_text.find("\n", start)
    if nl != -1:
        start = nl + 1
    tail = wave_text[start:]
    m_end = re.search(r"\n(?=## )", tail)
    return tail[: m_end.start()] if m_end else tail


def _normalize_signoff_line(raw: str) -> str:
    line = raw.strip()
    line = line.lstrip("-*+ ")
    for emphasis in ("**", "__", "`"):
        line = line.replace(emphasis, "")
    return line.strip()


def _signoff_key_matches_lane(key: str, lane_l: str) -> bool:
    """Exact-key matching (release-review round 4 P0): the normalized key must
    BE the lane, or the lane's ``-signoff`` form. Never a prefix match —
    ``qa`` must not match ``qa-reviewer``; ``operator-signoff`` must not
    match ``operator-signoff-notes``. Council keys compare in canonical form
    (wave 1zyb4), so either spelling of a council key matches the other."""
    key = canonical_signoff_key(key)
    lane_l = canonical_signoff_key(lane_l)
    return key == lane_l or key == f"{lane_l}-signoff" or f"{key}-signoff" == lane_l


def lane_has_signoff_in_evidence(evidence_text: str, lane: str, *, authorization: "bool | None" = None) -> bool:
    """True when the lane's signoff is recorded, current, and explicitly positive.

    Release-review round 4 P0 — FAIL-CLOSED structured parsing:

    - A STATE LINE is one whose text (markdown bullets/emphasis stripped)
      begins with the lane's exact key before the first ``:`` (the lane
      itself or its ``-signoff`` form; never a prefix collision).
    - Parenthesized historical keys (``lane(superseded):``) are bookkeeping
      and never contribute — neither to state nor to prose evidence.
    - Among state lines, ONLY THE LAST governs. Its value must BEGIN with an
      explicit canonical positive state (``approved``/``passed``/``complete``).
      Everything else — ``not approved``, ``pending``, ``blocked``,
      ``rejected``, ``denied``, ``failed``, ``withdrawn``, ``revoked``,
      ``rescinded``, placeholders, unknown wording — is unapproved, and a
      positive word appearing ELSEWHERE in the value never authorizes
      ("blocked because previous checks passed" is blocked).
    - Every lane requires an explicit state line or current-state table row.
      Free prose is retained as narrative only. ``authorization`` remains an
      accepted compatibility argument, but does not loosen this requirement.

    This is the LEGACY prose branch of the review authority facade (wave
    1to78): on declared waves, gate reads never consult it.
    """
    lane_l = lane.strip().lower()
    if not lane_l or not evidence_text.strip():
        return False
    # The bounded current-state projection is authoritative for keys it
    # contains.  It deliberately appears before prose/history parsing so an
    # older approval line cannot override a current withheld/pending row.
    table_state = None
    for raw in evidence_text.splitlines():
        stripped = raw.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            continue
        cells = [cell.strip().lower() for cell in stripped.strip("|").split("|")]
        if len(cells) >= 2 and canonical_signoff_key(cells[0]) == canonical_signoff_key(lane_l):
            table_state = cells[1]
    if table_state is not None:
        return table_state == "approved"
    state_values: list[str] = []
    for raw in evidence_text.splitlines():
        low = raw.strip().lower()
        if not low or low.startswith("#"):
            continue
        norm = _normalize_signoff_line(low)
        key, sep, value = norm.partition(":")
        if sep:
            key_clean = key.strip()
            # Historical parenthesized variant — the parenthesis abuts the
            # lane key directly ("lane(superseded):"). A SPACED parenthesis
            # ("red-team (delivery):") is a seat descriptor, not bookkeeping.
            paren = key_clean.find("(")
            if paren > 0 and key_clean[paren - 1] != " " and _signoff_key_matches_lane(
                key_clean[:paren].strip(), lane_l
            ):
                continue  # historical variant: never counts
            if _signoff_key_matches_lane(key_clean, lane_l):
                state_values.append(value.strip())
                continue
    if state_values:
        current = state_values[-1]
        if not current or current.startswith("<"):
            return False
        first_word = re.match(r"[a-z][a-z-]*", current)
        return bool(first_word and first_word.group(0) in SIGNOFF_POSITIVE_STATES)
    return False  # No explicit current state: narrative never authorizes.


def review_evidence_has_any_signoff_line(wave_text: str) -> bool:
    """When there are no participant review lanes, still require some recorded signoff in evidence."""
    evidence = combined_review_evidence(wave_text)
    if not evidence.strip():
        return False
    el = evidence.lower()
    for raw in el.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "<" in line:
            continue
        if any(tok in line for tok in SIGNOFF_TOKENS):
            return True
    return False


SEVERITY_ORDER = ["none", "low", "medium", "high", "critical"]
# Wave 1p45s: match severity levels as whole words, not substrings. A bare ``sev in line``
# test fires on ordinary prose ("highest-salience" -> high, "below"/"allow"/"flow" -> low,
# "criticality" -> critical), producing phantom close-time findings. ``\b`` word boundaries
# match genuine standalone severity words while ignoring severity strings embedded inside
# larger words. ("none" is the rank-0 default and is intentionally not matched.)
_SEVERITY_WORD_RE = re.compile(r"\b(" + "|".join(s for s in SEVERITY_ORDER if s != "none") + r")\b")


def prose_max_severity(wave_text: str) -> str:
    """Scan Review Evidence signoff lines for severity annotations; return the highest found.

    Severity words are matched as whole tokens (wave 1p45s) so substrings inside larger
    words (e.g. "high" in "highest") do not register. Position-independent: a standalone
    severity word ranks the same wherever it appears in the line.

    LEGACY prose branch only (wave 1to78): declared waves derive max severity
    from typed finding heads, so a standalone severity word in prose trips
    nothing there.
    """
    evidence = combined_review_evidence(wave_text)
    max_rank = 0
    for raw in evidence.splitlines():
        line = raw.strip().lower()
        if not line or line.startswith("#") or "<" in line:
            continue
        for word in _SEVERITY_WORD_RE.findall(line):
            rank = SEVERITY_ORDER.index(word)
            if rank > max_rank:
                max_rank = rank
    return SEVERITY_ORDER[max_rank]


# Typed severity projection: the ledger schema has no severity words; the two
# graded impact facts on a current finding head are the honest source. A
# ``material`` impact is the "prioritise operator review" tier (high) and
# ``critical`` maps to critical; ``low`` stays low. ``none``/``unverified``
# contribute nothing — an unverified impact must not synthesize a phantom
# finding tier. Superseded heads never contribute (only current heads are
# read), matching the causal current-state model of ``review_status_rows``.
_TYPED_SEVERITY_BY_IMPACT = {"low": "low", "material": "high", "critical": "critical"}


def _typed_max_severity(records: Iterable[Mapping[str, Any]]) -> str:
    max_rank = 0
    for head in current_synthesis_heads(tuple(records)).values():
        if head.get("validation_status") == "invalid":
            continue
        if head.get("disposition") == "not_issue":
            continue
        for field in ("authority_delta", "observable_impact"):
            severity = _TYPED_SEVERITY_BY_IMPACT.get(str(head.get(field)))
            if severity is not None:
                max_rank = max(max_rank, SEVERITY_ORDER.index(severity))
    return SEVERITY_ORDER[max_rank]


@dataclass(frozen=True)
class ReviewAuthority:
    """Resolved review-evidence authority for one wave (wave 1to78).

    ``typed`` selects the branch every read dispatches on:

    - typed (declared wave): reads derive from validated ``events.jsonl``
      records via the same chronology rules the approval-evidence gate uses
      (``review_status_rows``: executed delivery approvals, exact actor
      binding, freshness/independence for non-operator keys, staleness
      against affected repairs). An unreadable or invalid ledger yields zero
      records, so every read fails closed. An unreadable ``wave.md`` also
      resolves here (typed with errors): its declaration is unknowable, so
      it never downgrades to prose (1v1de).
    - prose (legacy wave): reads preserve the historical prose parsing
      unchanged.
    """

    typed: bool
    wave_text: str
    records: tuple[Mapping[str, Any], ...] = ()
    ledger_errors: tuple[str, ...] = ()

    def _typed_state(self, key: str, approval_phase: str) -> str:
        rows = review_status_rows(
            self.records, (key,), approval_phase=approval_phase,
            wave_closed=self.wave_closed,
        )
        return rows[0]["state"] if rows else "pending"

    @property
    def wave_closed(self) -> bool:
        """The record's status, read from its text (change 23q1g)."""
        return wave_record_closed(self.wave_text)

    def signoff_current(
        self,
        key: str,
        *,
        section: str = "review",
        approval_phase: str | None = None,
    ) -> bool:
        """Current positive signoff/approval state for one canonical key.

        ``section`` names the prose section the LEGACY branch reads and is the
        compatibility default for typed phase selection (prepare=readiness,
        review=delivery). Typed lifecycle callers should pass
        ``approval_phase`` explicitly.
        (``"review"`` = combined Review Evidence, ``"prepare"`` = Prepare
        Review Evidence).
        """
        if self.typed:
            selected_phase = approval_phase or (
                "readiness" if section == "prepare" else "delivery"
            )
            return self._typed_state(key, selected_phase) == "approved"
        if section == "prepare":
            evidence = prepare_review_evidence(self.wave_text)
        else:
            evidence = combined_review_evidence(self.wave_text)
        return lane_has_signoff_in_evidence(evidence, key)

    def signoff_recorded(
        self,
        key: str,
        *,
        section: str = "review",
        approval_phase: str | None = None,
    ) -> bool:
        """Whether an approval/signoff exists, regardless of current currency.

        The typed branch deliberately distinguishes an absent approval from a
        recorded approval made stale by later affected work. Legacy prose has
        no chronology model, so its historical signoff predicate is both
        presence and currency.
        """
        if self.typed:
            selected_phase = approval_phase or (
                "readiness" if section == "prepare" else "delivery"
            )
            return f"approval:{canonical_signoff_key(key)}" in _approval_rows(
                self.records, approval_phase=selected_phase
            )
        return self.signoff_current(
            key, section=section, approval_phase=approval_phase
        )

    def operator_signoff_present(self) -> bool:
        """True if the operator's closure approval is currently recorded."""
        return self.signoff_current(
            "operator-signoff", approval_phase="delivery"
        )

    def evidence_present(self) -> bool:
        """Whether any review evidence exists at all (typed: any validated records)."""
        if self.typed:
            return bool(self.records)
        return bool(combined_review_evidence(self.wave_text).strip())

    def any_signoff_evidence(self) -> bool:
        """No-roster fallback: is at least one signoff recorded anywhere?

        Typed branch: at least one executed delivery approval claim exists
        (approved or not — presence mirrors the prose "some signoff line"
        check, which never validated positivity either).
        """
        if self.typed:
            return bool(_approval_rows(self.records, approval_phase="delivery"))
        return review_evidence_has_any_signoff_line(self.wave_text)

    def max_severity(self) -> str:
        """Highest current finding severity: typed heads or legacy prose scan."""
        if self.typed:
            return _typed_max_severity(self.records)
        return prose_max_severity(self.wave_text)


def _unreadable_wave_record_error(wave_md: Path, exc: Exception) -> str:
    """Path-free unreadable-record message (1v1de).

    ``OSError.__str__`` embeds the absolute filesystem path and the decode
    message names no file at all; both causes render as the file name plus
    ``strerror`` (or the exception type when ``strerror`` is absent), the
    same idiom as the ledger-read sibling in ``read_review_event_ledger``.
    """

    cause = getattr(exc, "strerror", None) or type(exc).__name__
    return f"wave record is unreadable: {wave_md.name}: {cause}"


def resolve_review_authority(
    root: Path | None,
    wave_path: Path | None,
    *,
    wave_text: str | None = None,
) -> ReviewAuthority:
    """Resolve the single review-evidence authority for one wave identity.

    Args:
        root: Repository root the wave belongs to. Part of the wave identity
            contract; derivation itself is wave-local (the ledger is the
            fixed sibling of ``wave.md``) and roster/config parsing stays at
            the call sites.
        wave_path: The wave directory or its ``wave.md`` path. ``None`` is
            tolerated only for text-only legacy probes; a declared wave
            without a path fails closed (no records).
        wave_text: Optional already-read ``wave.md`` text; when omitted it is
            read from ``wave_path``. An unreadable record resolves as typed
            with errors, never as legacy prose (1v1de).
    """

    del root  # identity anchor only; derivation is wave-local (see docstring)
    wave_md: Path | None = None
    if wave_path is not None:
        wave_md = Path(wave_path)
        if wave_md.name != _vocab.RECORD_FILENAME:
            wave_md = wave_md / _vocab.RECORD_FILENAME
    if wave_text is None:
        wave_text = ""
        if wave_md is not None:
            try:
                wave_text = wave_md.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                # 1v1de: an unreadable record must not classify as legacy
                # prose (the permission cause silently downgraded review
                # authority to empty prose; the decode cause raised out of
                # the facade uncaught). Typed-with-errors fails every
                # consumer read closed, and the nonempty ``ledger_errors``
                # keeps the close carve-out predicate in
                # ``_required_wave_council_signoffs`` from reading the wave
                # as never-prepared-under-policy.
                return ReviewAuthority(
                    typed=True,
                    wave_text="",
                    records=(),
                    ledger_errors=(
                        _unreadable_wave_record_error(wave_md, exc),
                    ),
                )
    source, source_errors = parse_review_evidence_source(wave_text)
    typed = source is not None or bool(source_errors)
    if not typed:
        return ReviewAuthority(typed=False, wave_text=wave_text)
    records: tuple[Mapping[str, Any], ...] = ()
    errors: tuple[str, ...] = tuple(source_errors)
    if wave_md is not None:
        result = validate_external_review_evidence(wave_md)
        errors = (*errors, *result.errors)
        if not result.errors:
            records = result.records
    return ReviewAuthority(
        typed=True, wave_text=wave_text, records=records, ledger_errors=errors
    )


# Defensive CRLF heading tolerance; upgrade owns the normalize/restore seam.
_REVIEW_EVIDENCE_SECTION_RE = re.compile(
    r"(?ms)^## Review Evidence[ \t\r]*$\n(?P<body>.*?)(?=^##\s|\Z)"
)
_GENERATED_SIGNOFF_LINE_RE = re.compile(
    r"(?m)^\s*-\s*(?P<key>[a-z0-9-]+):\s*"
    r"(?P<state>approved|withdrawn)\s+—\s+.*$\n?"
)


def _status_block_row_keys(text: str) -> tuple[str, ...]:
    """Signoff cells of the existing bounded status block, as written."""

    matches = list(_REVIEW_EVIDENCE_SECTION_RE.finditer(change_doc_checklist.comment_visible_text(text)))
    if len(matches) != 1:
        return ()
    body = text[matches[0].start("body"):matches[0].end("body")]
    begin = body.find(REVIEW_STATUS_MARKER_BEGIN)
    if begin < 0:
        return ()
    end = body.find(REVIEW_STATUS_MARKER_END, begin)
    if end < 0:
        return ()
    cells: list[str] = []
    for raw in body[begin + len(REVIEW_STATUS_MARKER_BEGIN):end].splitlines():
        stripped = raw.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            continue
        first = stripped.strip("|").split("|")[0].strip()
        if first and first not in {"Signoff", "---", "\u2014"}:
            cells.append(first)
    return tuple(cells)


def review_status_display_keys(
    text: str, required_signoff_keys: Iterable[str]
) -> tuple[str, ...]:
    """Row labels for the bounded status block (wave 1zyb4 sticky labels).

    A council key is rendered with the spelling the existing block already
    uses for it, so a wave whose block reads ``wave-council-readiness`` keeps
    that label (and the Next action text built from it) after the new key
    spelling became the default. A block with no row for the key gets the
    current spelling. Other keys are returned as given. Comparison stays
    canonical everywhere; this only chooses the printed spelling.
    """

    existing: dict[str, str] = {}
    for cell in _status_block_row_keys(text):
        canonical = canonical_signoff_key(cell)
        if canonical in COUNCIL_SIGNOFF_KEYS:
            existing.setdefault(canonical, cell)
    display: list[str] = []
    for key in required_signoff_keys:
        key = str(key)
        if not key:
            continue
        canonical = canonical_signoff_key(key)
        if canonical in COUNCIL_SIGNOFF_KEYS:
            display.append(existing.get(canonical, canonical))
        else:
            display.append(key)
    return tuple(display)


def render_review_status_projection(
    text: str,
    records: Iterable[Mapping[str, Any]],
    required_signoff_keys: Iterable[str],
    *,
    owned_block_only: bool = False,
) -> str:
    """Replace the bounded current review-status block.

    Historical transitions remain solely in ``events.jsonl``.  Exact generated
    approval/withdrawal lines are removed only for signoff keys represented by
    typed ledger state. Upgrade and staleness checks select owned_block_only
    to leave surrounding record bytes untouched, including signoff examples.
    """

    rows = tuple(dict(record) for record in records)
    keys = tuple(dict.fromkeys(
        review_status_display_keys(text, required_signoff_keys)
    ))
    matches = list(_REVIEW_EVIDENCE_SECTION_RE.finditer(change_doc_checklist.comment_visible_text(text)))
    if len(matches) != 1:
        raise ValueError(f"external {_vocab.tier_noun('container')} must contain exactly one Review Evidence section")
    body = text[matches[0].start("body"):matches[0].end("body")]
    begin_count = body.count(REVIEW_STATUS_MARKER_BEGIN)
    end_count = body.count(REVIEW_STATUS_MARKER_END)
    if begin_count != end_count or begin_count > 1:
        raise ValueError("Review Evidence status markers are malformed or duplicated")
    owned = (
        f"{REVIEW_STATUS_MARKER_BEGIN}\n"
        f"{review_status_human_table(rows, keys, wave_closed=wave_record_closed(text))}\n"
        f"{REVIEW_STATUS_MARKER_END}"
    )
    if begin_count:
        begin = body.find(REVIEW_STATUS_MARKER_BEGIN)
        end = body.find(REVIEW_STATUS_MARKER_END, begin)
        if end < begin:
            raise ValueError("Review Evidence status markers are out of order")
        if owned_block_only:
            start = matches[0].start("body") + begin
            stop = matches[0].start("body") + end + len(REVIEW_STATUS_MARKER_END)
            if text.startswith("\r\n", start + len(REVIEW_STATUS_MARKER_BEGIN)):
                owned = owned.replace("\n", "\r\n")
            return text[:start] + owned + text[stop:]
        body = (
            body[:begin].rstrip()
            + "\n"
            + body[end + len(REVIEW_STATUS_MARKER_END):].lstrip("\n")
        )
    elif owned_block_only:
        start = matches[0].start("body")
        newline = "\r\n" if text[:start].endswith("\r\n") else "\n"
        return text[:start] + newline + owned.replace("\n", newline) + newline + newline + text[start:]
    typed_keys = {
        canonical_signoff_key(
            str(record.get("claim_id", "")).removeprefix("approval:")
        )
        for record in rows
        if str(record.get("claim_id", "")).startswith("approval:")
    }
    for head in current_synthesis_heads(rows).values():
        affected = head.get("approval_recheck_lanes")
        if isinstance(affected, list):
            typed_keys.update(canonical_signoff_key(str(lane)) for lane in affected)

    def preserve_generated(match: re.Match[str]) -> str:
        return (
            ""
            if canonical_signoff_key(match.group("key")) in typed_keys
            else match.group(0)
        )

    body = _GENERATED_SIGNOFF_LINE_RE.sub(preserve_generated, body).strip("\r\n")
    # ``_REVIEW_EVIDENCE_SECTION_RE`` consumes the heading's terminating LF.
    # One leading LF therefore produces exactly one Markdown blank line.
    new_body = "\n" + owned
    if body:
        new_body += "\n\n" + body
    new_body += "\n\n"
    return text[: matches[0].start("body")] + new_body + text[matches[0].end("body") :]


def empty_external_finding_synthesis_section() -> str:
    """Canonical generated projection for a newly-created external ledger wave."""

    return (
        "## Finding Synthesis\n\n"
        f"{FINDING_SYNTHESIS_MARKER_BEGIN}\n"
        f"{review_evidence_human_table(())}\n\n"
        f"{review_evidence_plain_summary(review_evidence_summary_line(()))}\n"
        f"{FINDING_SYNTHESIS_MARKER_END}\n"
    )


def render_review_evidence_projection(
    text: str, records: Iterable[Mapping[str, Any]]
) -> str:
    """Rebuild the marker-owned Markdown projection without embedding authority."""

    text = _canonicalize_finding_synthesis_markers(text)
    rows = tuple(dict(record) for record in records)
    section_matches = list(_SECTION_RE.finditer(change_doc_checklist.comment_visible_text(text)))
    if len(section_matches) != 1:
        raise ValueError(f"external {_vocab.tier_noun('container')} must contain exactly one Finding Synthesis section")
    body = text[section_matches[0].start("body"):section_matches[0].end("body")]
    marker_begin = body.find(FINDING_SYNTHESIS_MARKER_BEGIN)
    marker_end = body.find(FINDING_SYNTHESIS_MARKER_END)
    if marker_begin < 0 or marker_end < marker_begin:
        raise ValueError("Finding Synthesis owned markers are missing or out of order")
    owned = (
        f"{FINDING_SYNTHESIS_MARKER_BEGIN}\n"
        f"{review_evidence_human_table(rows)}\n\n"
        f"{review_evidence_plain_summary(review_evidence_summary_line(rows))}\n"
        f"{FINDING_SYNTHESIS_MARKER_END}"
    )
    body_start = section_matches[0].start("body")
    absolute_begin = body_start + marker_begin
    absolute_end = body_start + marker_end + len(FINDING_SYNTHESIS_MARKER_END)
    return text[:absolute_begin] + owned + text[absolute_end:]


def _compact_id(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned[:48] or "record"


def _unique_record_id(records: Iterable[Mapping[str, Any]], prefix: str, base: str) -> str:
    used = {
        str(record.get(field))
        for record in records
        for field in ("evidence_record_id", "review_run_id", "record_id")
        if record.get(field)
    }
    stem = f"{prefix}-{_compact_id(base)}"
    candidate = stem
    suffix = 2
    while candidate in used:
        candidate = f"{stem}-{suffix}"
        suffix += 1
    return candidate


# Wave 1tmb2: chain-aware repair/reverification independence.  These names are
# both the leading token of the validator error string and the public
# diagnostic code emitted by the append boundary.
REVERIFICATION_CONTEXT_NOT_FRESH = "reverification_context_not_fresh"
REVERIFICATION_ACTOR_NOT_DISTINCT = "reverification_actor_not_distinct"
REVERIFICATION_ANCHOR_UNRESOLVED = "reverification_anchor_unresolved"
REVIEW_EVIDENCE_INDEPENDENCE_INVALID = "review_evidence_independence_invalid"
REVIEW_CONTEXT_RETAINED = "review_context_retained"
# Change 25h7t: refusals of an operator deferral of owed delivery verification.
WAIVER_DEFERRAL_DESTINATION_MISSING = "waiver_deferral_destination_missing"
WAIVER_DEFERRAL_REQUIRES_OPERATOR = "waiver_deferral_requires_operator"
WAIVER_DEFERRAL_NOT_OWED = "waiver_deferral_not_owed"
WAIVER_DEFERRAL_REQUIRES_DELIVERY = "waiver_deferral_requires_delivery"

INDEPENDENCE_DIAGNOSTIC_CODES = frozenset(
    {
        REVERIFICATION_CONTEXT_NOT_FRESH,
        REVERIFICATION_ACTOR_NOT_DISTINCT,
        REVERIFICATION_ANCHOR_UNRESOLVED,
        REVIEW_CONTEXT_RETAINED,
    }
)
# Change 25h7t: refusals of an operator deferral of owed delivery verification.
DEFERRAL_DIAGNOSTIC_CODES = frozenset(
    {
        WAIVER_DEFERRAL_DESTINATION_MISSING,
        WAIVER_DEFERRAL_REQUIRES_OPERATOR,
        WAIVER_DEFERRAL_NOT_OWED,
        WAIVER_DEFERRAL_REQUIRES_DELIVERY,
    }
)
# Every refusal the review-event writer reports under its own code instead of
# the generic `invalid_review_event`.
NAMED_REVIEW_EVENT_DIAGNOSTIC_CODES = INDEPENDENCE_DIAGNOSTIC_CODES | DEFERRAL_DIAGNOSTIC_CODES


def _evidence_run_kinds(records: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    rows = tuple(records)
    runs = {row.get("review_run_id"): row.get("run_kind") for row in rows
            if row.get("record_type") == "review_run"}
    return {str(row.get("evidence_record_id")): str(runs[row.get("review_run_id")])
            for row in rows if row.get("record_type") == "finding_synthesis"
            and row.get("review_run_id") in runs}


def _retained_review_context_start(
    records: Iterable[Mapping[str, Any]], context_id: Any, fresh_context: Any,
) -> str | None:
    """Find a repair evidence record in the supplied chronological prefix."""
    if fresh_context is not True or not _nonempty_string(context_id):
        return None
    rows = tuple(records)
    kinds = _evidence_run_kinds(rows)
    for row in rows:
        context = row.get("verification_context")
        if (kinds.get(str(row.get("evidence_record_id"))) == "repair_start"
                and isinstance(context, Mapping)
                and context.get("context_id") == context_id):
            return str(row["evidence_record_id"])
    return None


def _retained_context_description(context_id: Any, repair_id: str) -> str:
    return (f"{REVIEW_CONTEXT_RETAINED}: context `{context_id}` declares "
            f"fresh_context=true after authoring repair_start evidence `{repair_id}`; "
            "record the review from a fresh context")


def _current_review_evidence_ids(
    rows: list[Mapping[str, Any]], *, wave_closed: bool = False
) -> set[str]:
    kinds = _evidence_run_kinds(rows)
    latest = {}
    for row in rows:
        if (row.get("record_type") == "finding_synthesis"
                and kinds.get(str(row.get("evidence_record_id"))) == "reverification"):
            latest[str(row.get("finding_id"))] = str(row.get("evidence_record_id"))
    current = set(latest.values())
    for phase in APPROVAL_PHASES:
        for claim, (_, row) in _approval_rows(rows, approval_phase=phase).items():
            key = claim.removeprefix("approval:")
            status = review_status_rows(
                rows, (key,), approval_phase=phase, wave_closed=wave_closed
            )
            if status and status[0]["state"] == "approved":
                current.add(str(row.get("evidence_record_id")))
    return current


def review_context_summary(
    records: Iterable[Mapping[str, Any]], *, wave_closed: bool = False
) -> list[dict[str, Any]]:
    """Describe actual context-bearing rows, retaining superseded contradictions."""
    rows = list(records)
    kinds = _evidence_run_kinds(rows)
    current = _current_review_evidence_ids(rows, wave_closed=wave_closed)
    summary: dict[str, dict[str, Any]] = {}
    for position, row in enumerate(rows):
        context = row.get("verification_context")
        if not isinstance(context, Mapping) or not _nonempty_string(context.get("context_id")):
            continue
        context_id = str(context["context_id"])
        evidence_id = str(row.get("evidence_record_id"))
        kind = kinds.get(evidence_id) or row.get("claim_kind") or row.get("run_kind")
        item = summary.setdefault(context_id, {
            "context_id": context_id, "row_count": 0, "actors": [],
            "first_kind": kind, "last_kind": kind,
            "authored_finding": False, "authored_repair_start": False,
            "authored_reverification": False, "authored_approval": False,
            "retained_context_history": [],
        })
        item["row_count"] += 1
        item["last_kind"] = kind
        actor = context.get("actor")
        if isinstance(actor, str) and actor not in item["actors"]:
            item["actors"].append(actor)
            item["actors"].sort()
        item["authored_finding"] |= row.get("claim_kind") == "finding"
        for name in ("repair_start", "reverification", "approval"):
            item[f"authored_{name}"] |= kind == name
        if kind in {"approval", "reverification"}:
            repair_id = _retained_review_context_start(rows[:position], context_id, context.get("fresh_context"))
            if repair_id is not None:
                item["retained_context_history"].append({
                    "evidence_record_id": evidence_id,
                    "repair_start_record_id": repair_id,
                    "current_authority": evidence_id in current,
                })
    return list(summary.values())


def _resolving_repair_start_context(
    records: Iterable[Mapping[str, Any]],
    finding_id: str,
    cycle: int,
) -> Mapping[str, Any] | None:
    """Return the verification context of the repair_start a reverification resolves.

    Matching is by exact ``finding_id`` and ``cycle`` — another finding or an
    earlier cycle sharing a context never controls the current chain.  The
    latest matching repair_start in append order wins.  The context lives on
    the synthesis row's executable evidence, which covers both the compact
    single-finding path and batch repair_start runs.
    """

    rows = [record for record in records]
    repair_run_ids = {
        str(record.get("review_run_id"))
        for record in rows
        if record.get("record_type") == "review_run"
        and record.get("run_kind") == "repair_start"
        and record.get("cycle") == cycle
    }
    evidence_by_id = {
        str(record.get("evidence_record_id")): record
        for record in rows
        if record.get("record_type") == "executable_evidence"
    }
    context: Mapping[str, Any] | None = None
    for record in rows:
        if (
            record.get("record_type") != "finding_synthesis"
            or record.get("finding_id") != finding_id
            or record.get("cycle") != cycle
            or str(record.get("review_run_id")) not in repair_run_ids
        ):
            continue
        evidence = evidence_by_id.get(str(record.get("evidence_record_id")))
        if isinstance(evidence, Mapping):
            candidate = evidence.get("verification_context")
            if isinstance(candidate, Mapping):
                context = candidate
    return context


def _reverification_independence_defect(
    records: Iterable[Mapping[str, Any]],
    finding_id: str,
    cycle: int,
    actor: Any,
    context_id: Any,
    fresh_context: Any,
) -> str | None:
    """Classify a reverification against the repair_start it resolves.

    Three decidable-from-the-ledger policies, in fixed precedence order:

    1. The exact ``(finding_id, cycle)`` repair-start anchor must resolve. An
       absent or cycle-mismatched anchor is invalid rather than silently clean.
    2. Same context declaring ``fresh_context=true`` is self-contradictory —
       two records sharing a ``context_id`` are by definition the same
       context.  This carries no trust assumption.
    3. Same actor is rejected as forward protocol policy, regardless of the
       context declaration.  Actor equality is NOT proof of shared caller
       identity (the validator sees strings, not callers); the policy exists
       because the repairer-reverifies-itself shape is the observed accidental
       failure.

    When both fire, only the decidable contradiction is returned; actor
    policy is evaluated whenever the higher-precedence fresh-context
    contradiction did not fire (1to7k finding
    same-actor-same-context-nonfresh-reverification-accepted: the
    same-context/non-fresh path must not bypass the actor policy).  A
    DISTINCT-actor same-context reverification that honestly declares
    ``fresh_context=false`` passes here but can never clear a lane or
    terminalize a chain — those paths already require a fresh independent
    declaration.

    Returns the diagnostic code, or ``None`` when the chain is clean.
    """

    start_context = _resolving_repair_start_context(records, finding_id, cycle)
    if start_context is None:
        return REVERIFICATION_ANCHOR_UNRESOLVED
    if start_context.get("context_id") == context_id and fresh_context is True:
        return REVERIFICATION_CONTEXT_NOT_FRESH
    if canonical_council_actor(start_context.get("actor")) == canonical_council_actor(actor):
        return REVERIFICATION_ACTOR_NOT_DISTINCT
    return None


def _independence_defect_description(
    code: str, finding_id: str, cycle: int, actor: Any, context_id: Any
) -> str:
    if code == REVERIFICATION_ANCHOR_UNRESOLVED:
        return (
            f"reverification for `{finding_id}` cycle {cycle} has no resolvable "
            "repair_start anchor for the exact (finding_id, cycle) chain; "
            "record the canonical repair_start before reverification"
        )
    if code == REVERIFICATION_CONTEXT_NOT_FRESH:
        return (
            f"reverification for `{finding_id}` cycle {cycle} shares its "
            f"repair_start context `{context_id}` while declaring "
            "fresh_context=true; a context cannot be fresh with respect to "
            "work it performed itself"
        )
    return (
        f"reverification for `{finding_id}` cycle {cycle} carries the same "
        f"actor `{actor}` as the repair_start it resolves; this is protocol "
        "policy — actor equality is not proof of shared caller identity, and "
        "independence remains a declaration — but the repairing role must "
        "not be the reverifying role"
    )


def repair_independence_violations(
    records: Iterable[Mapping[str, Any]],
    *,
    wave_closed: bool = False,
) -> tuple[str, ...]:
    """Audit current repair chains and current phase-specific approvals.

    Close-gate companion to the append-time rejection: ledgers appended by
    older code may already contain chains whose reverification shares its
    repair_start's actor or context.  Only the LATEST chain per finding is
    audited — a new legal repair cycle (``repair_start`` at the next cycle
    followed by a distinct-role/context reverification) supersedes an invalid
    terminal chain and clears the audit.  Callers decide when to run this;
    generic validation never does, so sealed/closed archives stay passing.
    Retained-context claims inspect only earlier rows, and superseded or
    lapsed approvals remain history rather than blocking current authority.
    """

    rows = [dict(record) for record in records]
    runs_by_id = {
        str(record.get("review_run_id")): record
        for record in rows
        if record.get("record_type") == "review_run"
    }
    evidence_by_id = {
        str(record.get("evidence_record_id")): record
        for record in rows
        if record.get("record_type") == "executable_evidence"
    }
    latest_reverification: dict[str, dict[str, Any]] = {}
    evidence_positions = {str(row.get("evidence_record_id")): position
                          for position, row in enumerate(rows)
                          if row.get("record_type") == "executable_evidence"}
    for record in rows:
        if record.get("record_type") != "finding_synthesis":
            continue
        finding_id = record.get("finding_id")
        if not isinstance(finding_id, str):
            continue
        run = runs_by_id.get(str(record.get("review_run_id")))
        if not isinstance(run, Mapping) or run.get("run_kind") != "reverification":
            continue
        latest_reverification[finding_id] = record
    violations: list[str] = []
    chain_defect_ids: set[str] = set()
    for finding_id in sorted(latest_reverification):
        row = latest_reverification[finding_id]
        cycle = row.get("cycle")
        if not isinstance(cycle, int) or isinstance(cycle, bool):
            continue
        evidence = evidence_by_id.get(str(row.get("evidence_record_id")))
        context = (
            evidence.get("verification_context")
            if isinstance(evidence, Mapping)
            else None
        )
        if not isinstance(context, Mapping):
            continue
        if row.get("repair_execution_state") == "operator_waived" and (
            (row.get("disposition") == SECURITY_UNSETTLED and context.get("actor") == "operator")
            or _operator_waiver_evidence(evidence)
        ):
            # Risk acceptance does not require a repair_start anchor.
            continue
        code = _reverification_independence_defect(
            rows[:evidence_positions[str(row.get("evidence_record_id"))]],
            finding_id,
            cycle,
            context.get("actor"),
            context.get("context_id"),
            context.get("fresh_context"),
        )
        if code is None:
            continue
        chain_defect_ids.add(str(row.get("evidence_record_id")))
        description = _independence_defect_description(
            code, finding_id, cycle, context.get("actor"), context.get("context_id")
        )
        violations.append(
            f"current chain for `{finding_id}` fails the repair/"
            f"reverification independence audit: {description}. Recovery: "
            f"record repair_start at cycle {cycle + 1}, then a distinct-role "
            "and distinct-context reverification; that new legal chain "
            "supersedes this one and makes the close audit eligible to clear."
        )
    current_ids = _current_review_evidence_ids(rows, wave_closed=wave_closed)
    for position, row in enumerate(rows):
        if (str(row.get("evidence_record_id")) not in current_ids
                or str(row.get("evidence_record_id")) in chain_defect_ids):
            continue
        context = row.get("verification_context")
        if not isinstance(context, Mapping):
            continue
        repair_id = _retained_review_context_start(
            rows[:position], context.get("context_id"), context.get("fresh_context")
        )
        if repair_id is not None:
            violations.append(_retained_context_description(context.get("context_id"), repair_id))
    return tuple(violations)


def build_compact_review_event(
    records: Iterable[Mapping[str, Any]],
    event: Mapping[str, Any],
    *,
    operator: Mapping[str, Any] | None = None,
    attested_by: str | None = None,
    local_user: Mapping[str, Any] | None = None,
) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """Expand a compact semantic event into canonical append-only protocol rows."""

    prior = tuple(dict(record) for record in records)
    errors: list[str] = []
    event_type = event.get("event")
    if event_type not in REVIEW_WRITE_EVENT_TYPES:
        return (), ("event must be one of: approval, finding, run",)
    actor = event.get("actor")
    context_id = event.get("context_id")
    if not _nonempty_string(actor) or not _nonempty_string(context_id):
        errors.append("actor and context_id must be non-empty strings")
    if "waiver" in event and event_type != "finding":
        errors.append(
            "`waiver` is valid only on the operator close: a finding event with "
            "run_kind `reverification` and actor `operator`"
        )

    if event_type == "run":
        run_kind = event.get("run_kind")
        cycle = event.get("cycle")
        if run_kind not in {"readiness", "initial_delivery"} or cycle != 0:
            # Self-correcting (wave 1tis9): the natural guess for a "run kind"
            # is event="run", but repair_start/reverification carry evidence
            # and a judgment, so they are recorded as FINDING events. Name the
            # corrective call instead of only restating the constraint.
            hint = ""
            if run_kind in {"repair_start", "reverification", "convergence_checkpoint"}:
                hint = (
                    f"; `{run_kind}` is recorded as a finding event, not a run "
                    f'event — call event="finding" with run_kind="{run_kind}" '
                    "(plus finding_id, judgment and evidence)"
                )
            errors.append(
                "empty lightweight run requires run_kind "
                f"readiness/initial_delivery and cycle 0{hint}"
            )
        if errors:
            return (), tuple(errors)
        run_id = _unique_record_id(prior, "run", str(run_kind))
        return (
            {
                "record_type": "review_run",
                "review_run_id": run_id,
                "run_kind": run_kind,
                "cycle": 0,
                "candidate_finding_ids": [],
                "source_record_ids": [],
                "dedup_evidence_id": None,
                "verification_context": {
                    "actor": actor,
                    "context_id": context_id,
                    "fresh_context": bool(event.get("fresh_context")),
                    "independent": bool(event.get("independent")),
                    **_identity_context(operator, attested_by, local_user),
                },
            },
        ), ()

    if event_type == "approval":
        signoff_key = event.get("signoff_key")
        approval_phase = event.get("approval_phase")
        receipt = current_policy_receipt(prior) or {}
        small_fields = {"small_change_impact", "small_change_content_digest"}.intersection(event)
        narrow = (receipt.get("small_change", {}).get("effective_lane") == "small" and signoff_key == "code-reviewer")
        if small_fields and not narrow:
            errors.append("Small-change impact and content evidence apply only to the selected narrow code review.")
        if narrow:
            if event.get("small_change_impact") != "internal":
                errors.append("Confirm the change's internal effect with small_change_impact='internal'.")
            if approval_phase == "delivery":
                digest = event.get("small_change_content_digest")
                if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                    errors.append("Narrow delivery approval requires the reviewed small_change_content_digest.")
            elif "small_change_content_digest" in event:
                errors.append("Only delivery binds small_change_content_digest.")
        if not _nonempty_string(signoff_key):
            errors.append("approval event requires signoff_key")
        else:
            expected_actor = (
                "operator"
                if signoff_key == "operator-signoff"
                else COUNCIL_ACTOR
                if is_council_signoff_key(signoff_key)
                else signoff_key
            )
            if actor != expected_actor:
                errors.append(
                    f"approval actor must be `{expected_actor}` for signoff `{signoff_key}`"
                )
            if expected_actor != "operator" and (
                event.get("fresh_context") is not True
                or event.get("independent") is not True
            ):
                errors.append(
                    "specialist and council approvals require fresh_context=true and independent=true"
                )
        if approval_phase not in APPROVAL_PHASES:
            errors.append("approval event requires approval_phase readiness or delivery")
        elif (
            canonical_signoff_key(signoff_key) == COUNCIL_READINESS_SIGNOFF_KEY
            and approval_phase != "readiness"
        ):
            errors.append(f"{signoff_key} approval requires approval_phase=readiness")
        elif (
            canonical_signoff_key(signoff_key)
            in {COUNCIL_DELIVERY_SIGNOFF_KEY, "operator-signoff"}
            and approval_phase != "delivery"
        ):
            errors.append(f"{signoff_key} approval requires approval_phase=delivery")
        if approval_phase == "readiness" and not _nonempty_string(
            event.get("policy_receipt_id")
        ):
            errors.append("readiness approval requires server-derived policy_receipt_id")
        operator_approval = is_operator_approval_request(event)
        if operator_approval and event.get("integrity_checks") is None:
            integrity_checks, integrity_errors = dict(OPERATOR_APPROVAL_INTEGRITY_DEFAULT), ()
        else:
            # An operator approval may state true, false or null (not applicable) per
            # check; specialist readiness permits only the known-bad N/A field.
            integrity_checks, integrity_errors = _validated_integrity_checks(
                event.get("integrity_checks"), executed=not operator_approval,
                label="approval event", allow_not_applicable=operator_approval,
                specialist_readiness=_specialist_readiness_identity(signoff_key, actor, approval_phase),
            )
        errors.extend(integrity_errors)
        errors.extend(_contrary_execution_status_errors(event, "approval event"))
        if _nonempty_string(signoff_key):
            errors.extend(
                _intent_fit_errors(signoff_key, approval_phase, event, "approval event")
            )
        for field in REVIEW_APPROVAL_REQUIRED_EVIDENCE_FIELDS:
            if not _nonempty_string(event.get(field)):
                errors.append(f"approval event requires {field}")
        if errors:
            return (), tuple(errors)
        waiver_details = (
            operator_waiver_details(prior, signoff_key=signoff_key) if approval_phase == "delivery" else []
        )
        owed = [item["finding_id"] for item in waiver_details if item["pending"]]
        if owed:
            return (), (
                "complete the delivery verification required by the operator waiver for "
                + ", ".join(owed) + " before recording this approval",
            )
        limitations = str(event.get("limitations") or "Approval remains scoped to the recorded actor and affected review boundary.")
        for item in waiver_details:
            limitations += (
                f"\nOperator waiver {item['waiver_id']} for {item['finding_id']}. "
                f"Scope: {item['waiver_scope']}. Accepted risk: {item['waiver_risk']}"
            )
            if item["deferred_to"]:
                limitations += (
                    f" Owed delivery verification deferred by the operator to {item['deferred_to']}; "
                    "it was not verified in this wave."
                )
        evidence_id = _unique_record_id(prior, "ev-approval", str(signoff_key))
        repair_id = _retained_review_context_start(prior, context_id, event.get("fresh_context"))
        if repair_id is not None:
            return (), (_retained_context_description(context_id, repair_id),)
        observed = str(event["observed"])
        return (
            {
                "record_type": "executable_evidence",
                "evidence_record_id": evidence_id,
                "claim_id": f"approval:{signoff_key}",
                "claim_kind": "approval",
                "required_for_approval": True,
                "phase": "delivery",
                "approval_phase": approval_phase,
                **{field: event[field] for field in ("small_change_impact", "small_change_content_digest")
                   if field in event},
                **(
                    {"policy_receipt_id": event["policy_receipt_id"]}
                    if approval_phase == "readiness"
                    else {}
                ),
                **(
                    {INTENT_FIT_FIELD: event[INTENT_FIT_FIELD]}
                    if requires_intent_fit(signoff_key)
                    else {}
                ),
                "proposition": str(event.get("proposition") or f"{signoff_key} approves the current affected scope"),
                "counterexample_or_failure_condition": str(event.get("failure_condition") or (
                    OPERATOR_APPROVAL_FAILURE_DEFAULT
                    if operator_approval
                    else "the approval predates an affected repair or is not independently grounded"
                )),
                "execution_status": "executed",
                "public_path": str(event.get("public_path") or "wf_review_event"),
                "command_or_fixture": str(event.get("command_or_fixture") or event["artifact_or_test_id"]),
                "expected": str(event.get("expected") or (
                    OPERATOR_APPROVAL_EXPECTED_DEFAULT
                    if operator_approval
                    else "the approving actor independently verifies the current affected scope"
                )),
                "observed": observed,
                "artifact_or_test_id": str(event["artifact_or_test_id"]),
                "adjacent_controls": list(event.get("adjacent_controls") or []),
                **{
                    field: integrity_checks[field]
                    for field in INTEGRITY_CHECK_BOOLEAN_FIELDS
                },
                "known_bad_detection_method": integrity_checks[INTEGRITY_CHECK_METHOD_FIELD],
                "limitations": limitations,
                "safety_and_authorization": str(event.get("safety_and_authorization") or "Local review evidence only; no external side effects."),
                "probe_class": "none",
                "authorization_status": "not_required",
                "safe_boundary": False,
                "unexecuted_remainder_prohibited": False,
                "universal_claim": False,
                "verification_context": {
                    "actor": actor,
                    "context_id": context_id,
                    "fresh_context": bool(event.get("fresh_context")),
                    "independent": bool(event.get("independent")),
                    **_identity_context(operator, attested_by, local_user),
                },
            },
        ), ()

    if errors:
        return (), tuple(errors)
    if "waiver" in event or (
        actor == "operator"
        and event.get("run_kind") == "reverification"
        and _nonempty_string(event.get("finding_id"))
        and (current_synthesis_heads(prior).get(str(event.get("finding_id"))) or {}).get(
            "disposition"
        ) == SECURITY_UNSETTLED
    ):
        return _build_operator_close(
            prior, event, operator=operator, attested_by=attested_by, local_user=local_user
        )

    finding_id = event.get("finding_id")
    run_kind = event.get("run_kind")
    cycle = event.get("cycle")
    judgment = event.get("judgment")
    if not _nonempty_string(finding_id):
        errors.append("finding event requires finding_id")
    if run_kind not in RUN_KINDS:
        errors.append("finding event requires a valid run_kind")
    if not isinstance(cycle, int) or isinstance(cycle, bool) or cycle < 0:
        errors.append("finding event requires a non-negative integer cycle")
    if not isinstance(judgment, dict):
        errors.append("finding event requires a judgment object")
        judgment = {}
    missing_core = sorted(
        set(REVIEW_FINDING_CORE_JUDGMENT_FIELDS) - judgment.keys()
    )
    if missing_core:
        errors.append("finding judgment missing load-bearing fields: " + ", ".join(missing_core))
    for field in REVIEW_FINDING_REQUIRED_EVIDENCE_FIELDS:
        if not _nonempty_string(event.get(field)):
            errors.append(f"finding event requires {field}")
    # Credible-threat gate — the requirement that a material/critical authority delta
    # NAMES the specific capability/asset in `disposition_rationale` is a reviewer-owned
    # SEMANTIC judgment stated in the security seeds (209/213/229), not a validator check.
    # A prose-length heuristic here would be both bypassable (generic filler passes) and
    # over-strict (a valid concise basis like "read API keys" is short), so no machine
    # check is added; `disposition_rationale` remains required non-empty above.
    # Change 242k4: the status is an optional caller statement. Omitted (or null)
    # keeps `executed`; a stated value is stored exactly as stated; a value outside
    # the vocabulary is refused here, with the allowed values, before validation.
    stated_status = event.get(EXECUTION_STATUS_FIELD)
    if stated_status is None:
        execution_status = EXECUTION_STATUS_DEFAULT
    elif isinstance(stated_status, str) and stated_status in EVIDENCE_STATUSES:
        execution_status = stated_status
    else:
        execution_status = ""
        errors.append(
            "finding event evidence.execution_status must be one of: "
            + ", ".join(EXECUTION_STATUS_MEANINGS)
            + f"; got {stated_status!r}. Omit it to record the claim as executed"
        )
    integrity_checks, integrity_errors = _validated_integrity_checks(
        event.get("integrity_checks"),
        executed=execution_status == EXECUTION_STATUS_DEFAULT,
        label="finding event",
    )
    errors.extend(integrity_errors)
    triggers = event.get("review_boundaries_changed")
    if not isinstance(triggers, list) or len(triggers) != len(set(triggers)) or any(item not in FULL_COUNCIL_TRIGGERS for item in triggers):
        errors.append("review_boundaries_changed must be a duplicate-free list of canonical trigger names")
    for field in ("source_lanes", "blocking_required_lanes", "approval_recheck_lanes"):
        value = event.get(field)
        if not _string_list(value, allow_empty=field != "source_lanes"):
            errors.append(f"finding event requires duplicate-free {field}")
    if errors:
        return (), tuple(errors)

    provisional: dict[str, Any] = dict(judgment)
    provisional.update(
        {
            field: judgment.get(field, default)
            for field, default in {
                "optional_value": "none",
                "repair_scope_bounded": "unverified",
                "repair_safety": "unverified",
                "benefit_vs_fix_risk": "unverified",
                "fix_risk": "unverified",
                "rejection_basis": "none",
            }.items()
        }
    )
    action_required = derive_action_required(provisional)
    validation_status = provisional.get("validation_status")
    if validation_status == "real" and not action_required:
        missing_optional = sorted(
            set(REVIEW_FINDING_REPAIR_JUDGMENT_FIELDS) - judgment.keys()
        )
        if missing_optional:
            return (), ("non-action-required real finding judgment missing repair/disposition fields: " + ", ".join(missing_optional),)
        provisional.update(
            {field: judgment[field] for field in REVIEW_FINDING_REPAIR_JUDGMENT_FIELDS}
        )
    elif validation_status in {"invalid", "conforming"}:
        provisional["rejection_basis"] = "none"
    promotion_trigger = event.get("promotion_trigger")
    if provisional.get("rejection_basis") in PROMOTION_TRIGGER_REJECTION_BASES and not _nonempty_string(promotion_trigger):
        return (), ("selected rejection_basis requires promotion_trigger",)

    source_lanes = list(event["source_lanes"])
    blocking_lanes = list(event["blocking_required_lanes"])
    recheck_lanes = list(event["approval_recheck_lanes"])
    heads = current_synthesis_heads(prior)
    prior_head = heads.get(str(finding_id))
    waiver_obligation = pending_waiver_verification(prior, str(finding_id))
    if waiver_obligation is not None:
        if run_kind == "repair_start":
            if not any(
                row.get("record_type") == "review_run" and row.get("run_kind") == "initial_delivery"
                for row in prior
            ):
                return (), ("waiver verification requires the initial_delivery review run before repair_start",)
            if set(blocking_lanes) != set(waiver_obligation["required_lanes"]):
                return (), ("waiver verification repair_start must restore the lanes that the waiver released",)
        elif run_kind == "reverification":
            if waiver_obligation["repair_cycle"] != cycle:
                return (), ("waiver verification requires a post-waiver delivery repair_start in this cycle",)
        elif run_kind == "convergence_checkpoint":
            return (), ("complete owed waiver verification through the finding's delivery reverification",)
    if run_kind in {"readiness", "initial_delivery"} and prior_head is not None:
        return (), (
            "readiness/initial_delivery may introduce only a new finding; "
            "use repair_start or reverification for an existing finding",
        )
    if run_kind in {"repair_start", "reverification"} and prior_head is None:
        return (), (
            f"{run_kind} requires an earlier finding synthesis for `{finding_id}`",
        )
    if (
        run_kind == "repair_start"
        and prior_head.get("validation_status") != "real"
        and derive_disposition(provisional) == SECURITY_UNSETTLED
    ):
        # Change 230k6: a repair start whose judgment leaves a security gate factor
        # unverified reconsiders an existing real finding. It keeps that finding's
        # identity and history, so it does not turn a finding recorded as no issue
        # into a security candidate.
        return (), (
            f"a security reconsideration applies only to a real finding; `{finding_id}` "
            f"is recorded as `{prior_head.get('disposition')}`. Nothing was appended; "
            "record the fresh evidence as a new finding",
        )
    if run_kind == "repair_start" and actor in blocking_lanes:
        return (), (
            "repair_start actor cannot also remain in blocking_required_lanes; "
            "the repair actor cannot independently clear its own reviewer lane. "
            "Derive the current phase-correct repair action through wf_review_wave "
            "before retrying.",
        )
    if run_kind == "reverification":
        prior_blocking_lanes = set(
            _string_items(prior_head.get("blocking_required_lanes", []))
        )
        added_blocking_lanes = set(blocking_lanes) - prior_blocking_lanes
        if added_blocking_lanes:
            return (), (
                "stale reverification cannot add previously cleared "
                "blocking_required_lanes: "
                + ", ".join(sorted(added_blocking_lanes))
                + ". Nothing was appended; derive the current phase-correct "
                "lane action through wf_review_wave before retrying.",
            )
        # Wave 1tmb2: evaluate the exact finding/cycle chain BEFORE building
        # any terminal synthesis.  A rejected attempt appends nothing, so the
        # prior synthesis remains the single current-state authority.
        defect = _reverification_independence_defect(
            prior, str(finding_id), int(cycle), actor, context_id,
            event.get("fresh_context"),
        )
        if defect is not None:
            description = _independence_defect_description(
                defect, str(finding_id), int(cycle), actor, context_id
            )
            return (), (
                f"{defect}: {description}. Nothing was appended; the prior "
                "synthesis remains current. Recovery: submit the "
                "reverification from a distinct acting role and a distinct "
                "context (the implementer records repair_start; the blocking "
                "reviewer lane reverifies). The repair waiver has different "
                "semantics and is not an independence bypass.",
            )
        repair_id = _retained_review_context_start(prior, context_id, event.get("fresh_context"))
        if repair_id is not None:
            return (), (_retained_context_description(context_id, repair_id),)
        if prior_head.get("disposition") == SECURITY_UNSETTLED and (
            event.get("fresh_context") is not True or event.get("independent") is not True
        ):
            # Wave 22upa (change 22ubf): only fresh, independent evidence settles an
            # unsettled security candidate.
            return (), (
                f"a reverification of a {SECURITY_UNSETTLED} finding requires "
                "fresh_context=true and independent=true: only fresh, independent "
                "evidence settles it (or the operator closes it)",
            )
    origin_phase = _finding_origin_phases(prior).get(str(finding_id))
    evidence_phase = "delivery" if waiver_obligation is not None else (
        "readiness"
        if run_kind == "readiness"
        or (
            run_kind in {"repair_start", "reverification"}
            and origin_phase == "readiness"
        )
        else "delivery"
    )
    evidence_id = _unique_record_id(prior, "ev", str(finding_id))
    run_id = _unique_record_id(prior, "run", f"{run_kind}-{cycle}-{finding_id}")
    synthesis_id = _unique_record_id(prior, "syn", f"{finding_id}-{cycle}")
    evidence: dict[str, Any] = {
        "record_type": "executable_evidence",
        "evidence_record_id": evidence_id,
        "claim_id": finding_id,
        "claim_kind": "finding",
        "required_for_approval": False,
        "phase": evidence_phase,
        "proposition": event["proposition"],
        "counterexample_or_failure_condition": event["failure_condition"],
        "execution_status": execution_status,
        "public_path": event["public_path"],
        "command_or_fixture": event["command_or_fixture"],
        "expected": event["expected"],
        "observed": event["observed"],
        "artifact_or_test_id": event["artifact_or_test_id"],
        "adjacent_controls": list(event.get("adjacent_controls") or []),
        **{
            field: integrity_checks[field]
            for field in INTEGRITY_CHECK_BOOLEAN_FIELDS
        },
        "known_bad_detection_method": integrity_checks[INTEGRITY_CHECK_METHOD_FIELD],
        "limitations": event["limitations"],
        "safety_and_authorization": event["safety_and_authorization"],
        "probe_class": event.get("probe_class", "local_safe"),
        "authorization_status": event.get("authorization_status", "not_required"),
        "safe_boundary": bool(event.get("safe_boundary")),
        "unexecuted_remainder_prohibited": bool(event.get("unexecuted_remainder_prohibited")),
        "universal_claim": bool(event.get("universal_claim")),
        "verification_context": {
            "actor": actor,
            "context_id": context_id,
            "fresh_context": bool(event.get("fresh_context")),
            "independent": bool(event.get("independent")),
            **_identity_context(operator, attested_by, local_user),
        },
    }
    if event.get("census") is not None:
        evidence["census"] = event["census"]
    run: dict[str, Any] = {
        "record_type": "review_run",
        "review_run_id": run_id,
        "run_kind": run_kind,
        "cycle": cycle,
        "candidate_finding_ids": [finding_id],
        "source_record_ids": [evidence_id],
        "dedup_evidence_id": evidence_id,
    }
    frozen_boundary: set[str] | None = None
    for prior_run in prior:
        if (
            prior_run.get("record_type") == "review_run"
            and prior_run.get("run_kind") == "convergence_checkpoint"
        ):
            frozen_boundary = set(_string_items(prior_run.get("frozen_boundary", [])))
    if frozen_boundary is not None and str(finding_id) not in frozen_boundary:
        # A post-convergence review may discover a genuinely new deviation.
        # Derive this mechanically so callers do not hand-author protocol
        # bookkeeping merely to continue a bounded review/fix/review loop.
        run["deviation_ids"] = [str(finding_id)]
    for field in ("frozen_boundary", "deviation_ids", "reopened_finding_ids"):
        if event.get(field) is not None:
            run[field] = list(event[field])
    synthesis: dict[str, Any] = {
        "record_type": "finding_synthesis",
        "record_id": synthesis_id,
        "review_run_id": run_id,
        "cycle": cycle,
        "finding_id": finding_id,
        **provisional,
        "source_lanes": source_lanes,
        "blocking_required_lanes": blocking_lanes,
        "approval_recheck_lanes": recheck_lanes,
        **{name: name in triggers for name in FULL_COUNCIL_TRIGGERS},
        # Wave 22upa (change 22ubf): `security_unsettled` is always pending, and a
        # reverification that settles one as actionable still owes its repair.
        "repair_execution_state": (
            "not_required"
            if derive_disposition(provisional) in {"not_issue", "dont_do_later"}
            else "pending"
            if derive_disposition(provisional) == SECURITY_UNSETTLED
            or (
                run_kind == "reverification"
                and prior_head is not None
                and prior_head.get("disposition") == SECURITY_UNSETTLED
            )
            else "completed"
            if run_kind in {"reverification", "convergence_checkpoint"}
            else "pending"
        ),
        "evidence_record_id": evidence_id,
        "decision_authority": "moderator",
        "disposition_rationale": event["disposition_rationale"],
    }
    synthesis["disposition"] = derive_disposition(synthesis)
    synthesis["blocking"] = derive_blocking(synthesis)
    synthesis["review_depth"] = derive_review_depth(synthesis)
    terminal_reverification = (
        run_kind == "reverification"
        and not blocking_lanes
        and (
            (
                synthesis["disposition"] in {"do_now", "maybe_later"}
                and synthesis["repair_execution_state"] == "completed"
            )
            or (
                synthesis["disposition"] in {"not_issue", "dont_do_later"}
                and synthesis["repair_execution_state"] == "not_required"
            )
        )
    )
    if execution_status != EXECUTION_STATUS_DEFAULT and prior_head is not None:
        # Change 242k4: no gate changes. Evidence that was not executed may record
        # this event, and it may not change what a gate reads. The rule is stated
        # by outcome, so no run kind or phase label selects an easier one.
        outcomes = _non_executed_gate_outcomes(prior_head, synthesis)
        if outcomes:
            return (), (
                f"a finding event recorded as `{execution_status}` cannot "
                + " or ".join(outcomes)
                + f": that outcome requires executed evidence. `{finding_id}` keeps "
                "its current head and nothing was appended. Run a check whose result "
                "bears on the claim and record it as executed, or record this event "
                "with the lanes and repair state left as they are.",
            )
    if terminal_reverification and (
        event.get("fresh_context") is not True
        or event.get("independent") is not True
    ):
        return (), (
            "terminal reverification requires fresh_context=true and "
            "independent=true unless a distinct operator waiver is recorded",
        )
    if waiver_obligation is not None and terminal_reverification and not _waiver_verification_settled(synthesis):
        return (), ("the waiver requires proof of repair or evidence the finding no longer applies",)
    if prior_head is not None:
        synthesis["supersedes_record_id"] = prior_head["record_id"]
    if _nonempty_string(promotion_trigger):
        synthesis["promotion_trigger"] = promotion_trigger

    rows: list[dict[str, Any]] = [evidence]
    if prior_head is not None:
        cleared = set(prior_head.get("blocking_required_lanes", [])) - set(blocking_lanes)
        if cleared:
            if cleared != {actor} or event.get("fresh_context") is not True or event.get("independent") is not True:
                return (), (
                    "clearing a required lane requires the same fresh independent actor. "
                    "Derive the current phase-correct lane action through wf_review_wave "
                    "before retrying.",
                )
            reassessment_id = _unique_record_id([*prior, *rows], "ev-reassess", str(finding_id))
            reassessment = dict(evidence)
            reassessment.update(
                {
                    "evidence_record_id": reassessment_id,
                    "claim_kind": "lane_reassessment",
                    "required_for_approval": False,
                    "proposition": f"{actor} independently reassessed {finding_id} after repair",
                }
            )
            rows.append(reassessment)
            synthesis["lane_reassessment_evidence_id"] = reassessment_id
    rows.extend([run, synthesis])
    if run_kind == "reverification":
        _append_convergence_checkpoint(prior, rows, cycle, evidence["verification_context"])
    return tuple(rows), ()


def _append_convergence_checkpoint(
    prior: tuple[dict[str, Any], ...], rows: list[dict[str, Any]], cycle: int,
    context: Mapping[str, Any],
) -> None:
    """Seal the second aggregate cycle in the event that completes it."""
    if (
        cycle == 2
        and not any(
            record.get("record_type") == "review_run"
            and record.get("run_kind") == "convergence_checkpoint"
            for record in prior
        )
    ):
        combined = (*prior, *rows)
        completed_cycles, _cycle_errors = _repair_cycle_progress(combined)
        if {1, 2}.issubset(completed_cycles):
            checkpoint_id = _unique_record_id(
                combined, "run", f"convergence-{cycle}"
            )
            rows.append(
                {
                    "record_type": "review_run",
                    "review_run_id": checkpoint_id,
                    "run_kind": "convergence_checkpoint",
                    "cycle": cycle,
                    "candidate_finding_ids": [],
                    "source_record_ids": [],
                    "dedup_evidence_id": None,
                    "frozen_boundary": sorted(current_synthesis_heads(combined)),
                    "verification_context": dict(context),
                }
            )


def _contrary_execution_status_errors(
    event: Mapping[str, Any], label: str
) -> tuple[str, ...]:
    """Refuse a stated status the record would not store (change 242k4).

    An approval and an operator close always store `executed`: on an approval the
    status attests that the approving actor performed its review pass, and an
    operator close is tool-derived. A caller that states another value is refused,
    because storing `executed` over it would replace the caller's statement.
    """

    stated = event.get(EXECUTION_STATUS_FIELD)
    if stated is None or stated == EXECUTION_STATUS_DEFAULT:
        return ()
    return (
        f"{label} cannot state evidence.execution_status={stated!r}: the record "
        "stores `executed`, which attests that the review pass was performed, and "
        "the tool does not replace a stated status. An actor who cannot affirm the "
        "review records a finding or does not approve; say what was read and what "
        "was run in `limitations`. Nothing was appended.",
    )


def _synthesis_head_terminal(row: Mapping[str, Any]) -> bool:
    """Whether a synthesis head is terminal, as the review projection derives it."""

    return bool(
        row.get("disposition") in {"not_issue", "dont_do_later"}
        or (
            row.get("repair_execution_state")
            in {"completed", "operator_waived", "not_required"}
            and not _string_items(row.get("blocking_required_lanes", []))
        )
    )


def _non_executed_gate_outcomes(
    prior_head: Mapping[str, Any], synthesis: Mapping[str, Any]
) -> tuple[str, ...]:
    """Gate outcomes a superseding synthesis would produce (change 242k4).

    Evidence that was not executed may not drop a blocking lane, set the repair
    `completed` on a head with no blocking lanes left, or make terminal a head
    that was not terminal. A `completed` state with lanes still blocking gates
    nothing (closure needs empty lanes), so it is not listed.
    """

    lanes_left = _string_items(synthesis.get("blocking_required_lanes", []))
    outcomes: list[str] = []
    if set(_string_items(prior_head.get("blocking_required_lanes", []))) - set(lanes_left):
        outcomes.append("clear a required lane")
    if synthesis.get("repair_execution_state") == "completed" and not lanes_left:
        outcomes.append("complete a repair")
    if _synthesis_head_terminal(synthesis) and not _synthesis_head_terminal(prior_head):
        outcomes.append("make a finding terminal")
    return tuple(outcomes)


def _build_operator_close(
    prior: tuple[dict[str, Any], ...],
    event: Mapping[str, Any],
    *,
    operator: Mapping[str, Any] | None,
    attested_by: str | None,
    local_user: Mapping[str, Any] | None,
) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """Record an operator's decision on the current head of one finding.

    A `finding` event with `run_kind: reverification`, `actor: operator` and a `waiver`
    object in its evidence. It writes its own operator evidence (identity resolved as for
    an `operator-signoff` approval, integrity checks null) and a superseding head with the
    same judgment, `operator_waived`, `decision_authority: operator`, the waiver fields and
    the original `promotion_trigger`. It is recorded in the head's open repair cycle, or
    in the cycle the wave's next repair_start would use. An agent records it only on the
    operator's explicit instruction in the current request.

    A delivery waiver on a finding whose readiness waiver still owes delivery verification
    must carry a non-empty `deferred_to` naming the wave or spec that takes the verification
    (spec 25h7t); `verification_record_id` stays null, and review and close report the
    finding as operator-deferred, not verified. `deferred_to` on a finding with nothing owed
    is refused.
    """

    errors: list[str] = []
    actor = event.get("actor")
    context_id = event.get("context_id")
    finding_id = event.get("finding_id")
    cycle = event.get("cycle")
    waiver = event.get("waiver")
    deferral = isinstance(waiver, Mapping) and "deferred_to" in waiver
    if actor != "operator":
        errors.append(
            f"{WAIVER_DEFERRAL_REQUIRES_OPERATOR}: only the operator defers owed delivery "
            "verification; record it with actor `operator` on the operator's explicit "
            "instruction in the current request"
            if deferral
            else "an operator close (a reverification carrying `waiver`) requires actor `operator`"
        )
    if event.get("run_kind") != "reverification":
        errors.append("an operator close is recorded with run_kind `reverification`")
    if not _nonempty_string(finding_id):
        errors.append("finding event requires finding_id")
    if not isinstance(cycle, int) or isinstance(cycle, bool) or cycle < 1:
        errors.append("an operator close requires an integer cycle >= 1")
    if not isinstance(waiver, Mapping):
        errors.append(
            "an operator close requires a `waiver` object in evidence with: "
            + ", ".join(OPERATOR_CLOSE_WAIVER_FIELDS)
        )
    else:
        missing = [field for field in OPERATOR_CLOSE_WAIVER_FIELDS if not _nonempty_string(waiver.get(field))]
        unknown = sorted(
            set(waiver) - {*OPERATOR_CLOSE_WAIVER_FIELDS, "expected_head_id", "verify_at_delivery", "deferred_to"}
        )
        if missing:
            errors.append("operator close waiver requires non-empty: " + ", ".join(missing))
        if unknown:
            errors.append("operator close waiver has unknown fields: " + ", ".join(unknown))
        if "expected_head_id" in waiver and not _nonempty_string(waiver["expected_head_id"]):
            errors.append("expected_head_id must identify the reviewed finding synthesis")
        if "verify_at_delivery" in waiver and not isinstance(waiver["verify_at_delivery"], bool):
            errors.append("verify_at_delivery must be a boolean")
    if event.get("judgment") is not None:
        errors.append("an operator close keeps the current head's judgment; omit `judgment`")
    if event.get("integrity_checks") is not None:
        errors.append("an operator close runs no check of its own; omit `integrity_checks`")
    for field in ("source_lanes", "blocking_required_lanes", "approval_recheck_lanes", "review_boundaries_changed"):
        if event.get(field):
            errors.append(f"an operator close keeps the current head's lanes; omit `{field}`")
    for field in REVIEW_APPROVAL_REQUIRED_EVIDENCE_FIELDS:
        if not _nonempty_string(event.get(field)):
            errors.append(f"operator close requires {field}")
    errors.extend(_contrary_execution_status_errors(event, "operator close"))
    if errors:
        return (), tuple(errors)
    finding_id = str(finding_id)
    head = current_synthesis_heads(prior).get(finding_id)
    # Change 25h7t: while a readiness waiver's delivery verification is owed, the
    # operator may defer it to a named wave or spec. Nothing else changes.
    obligation = pending_waiver_verification(prior, finding_id)
    if obligation is not None and not _nonempty_string(waiver.get("deferred_to")):
        return (), (
            f"{WAIVER_DEFERRAL_DESTINATION_MISSING}: delivery verification is still owed for "
            "this finding; use its delivery repair action, or, on the operator's explicit "
            "direction, defer it with a non-empty `evidence.waiver.deferred_to` naming the "
            "wave or spec that takes the owed verification",
        )
    if obligation is None and deferral:
        return (), (
            f"{WAIVER_DEFERRAL_NOT_OWED}: `deferred_to` applies only to a finding whose "
            f"readiness waiver still owes delivery verification; `{finding_id}` owes none",
        )
    if obligation is not None and not any(
        row.get("record_type") == "review_run" and row.get("run_kind") == "initial_delivery"
        for row in prior
    ):
        return (), (
            f"{WAIVER_DEFERRAL_REQUIRES_DELIVERY}: an operator deferral of owed delivery "
            "verification is recorded after the initial_delivery review run",
        )
    deferred_head = (
        obligation is not None
        and head is not None
        and head.get("record_id") == obligation["head"].get("record_id")
    )
    if head is None or not (_waivable_finding(head) or deferred_head):
        state = (
            "has no current head"
            if head is None
            else f"is `{head.get('disposition')}` with repair state `{head.get('repair_execution_state')}`"
        )
        return (), (
            f"an operator close applies only to a current {SECURITY_UNSETTLED} head or "
            f"an unresolved ordinary blocking head; `{finding_id}` {state}",
        )
    security_candidate = head.get("disposition") == SECURITY_UNSETTLED
    expected_head_id = waiver.get("expected_head_id")
    if not security_candidate and expected_head_id is None:
        return (), ("ordinary finding waiver requires expected_head_id from the current review action",)
    if expected_head_id is not None and expected_head_id != head["record_id"]:
        return (), (
            f"waiver head for `{finding_id}` changed; inspect the current finding and obtain "
            "renewed explicit operator direction before recording the waiver",
        )
    origin_phase = _finding_origin_phases(prior).get(finding_id)
    verify_at_delivery = waiver.get("verify_at_delivery") is True
    if "verify_at_delivery" in waiver and (security_candidate or origin_phase != "readiness"):
        return (), ("verify_at_delivery applies only to ordinary readiness finding waivers",)
    if obligation is not None and "verify_at_delivery" in waiver:
        return (), ("verify_at_delivery cannot be set on a deferral of owed delivery verification",)
    deferred_to = str(waiver.get("deferred_to") or "").strip() if obligation is not None else None
    runs_by_id = {
        str(record.get("review_run_id")): record
        for record in prior
        if record.get("record_type") == "review_run"
    }
    head_run = runs_by_id.get(str(head.get("review_run_id"))) or {}
    head_cycle = head.get("cycle")
    open_cycle = (
        head_cycle
        if head_run.get("run_kind") in {"repair_start", "reverification"}
        and isinstance(head_cycle, int)
        and head_cycle >= 1
        and not deferred_head
        else None
    )
    expected_cycle = open_cycle if open_cycle is not None else _guided_repair_cycle(prior)
    if cycle != expected_cycle:
        where = (
            "the finding's open repair cycle"
            if open_cycle is not None
            else "the cycle the next repair_start would use"
        )
        return (), (
            f"an operator close of `{finding_id}` is recorded in {where}: cycle {expected_cycle}",
        )
    evidence_id = _unique_record_id(prior, "ev-operator-close", finding_id)
    run_id = _unique_record_id(prior, "run", f"reverification-{cycle}-{finding_id}")
    synthesis_id = _unique_record_id(prior, "syn", f"{finding_id}-{cycle}")
    integrity = OPERATOR_APPROVAL_INTEGRITY_DEFAULT
    evidence: dict[str, Any] = {
        "record_type": "executable_evidence",
        "evidence_record_id": evidence_id,
        "claim_id": finding_id,
        "claim_kind": "finding",
        "required_for_approval": False,
        "phase": "readiness" if origin_phase == "readiness" and deferred_to is None else "delivery",
        "proposition": str(event.get("proposition") or (
            f"the operator accepts the scoped risk of finding {finding_id}"
        )),
        "counterexample_or_failure_condition": str(event.get("failure_condition") or (
            "the candidate is closed without the operator's explicit, attributed decision"
        )),
        "execution_status": "executed",
        "public_path": str(event.get("public_path") or "wf_review_event"),
        "command_or_fixture": str(event.get("command_or_fixture") or event["artifact_or_test_id"]),
        "expected": str(event.get("expected") or (
            "the operator accepts the stated waiver risk; an operator close runs no check of its own"
        )),
        "observed": str(event["observed"]),
        "artifact_or_test_id": str(event["artifact_or_test_id"]),
        "adjacent_controls": list(event.get("adjacent_controls") or []),
        **{field: integrity[field] for field in INTEGRITY_CHECK_BOOLEAN_FIELDS},
        "known_bad_detection_method": (
            "not applicable: an operator close records a decision and runs no check"
        ),
        "limitations": str(event.get("limitations") or (
            "The waiver records risk acceptance. The operator ran no independent verification."
        )) + (
            f"\nThe operator deferred the owed delivery verification to {deferred_to}. "
            "No delivery verification ran in this wave."
            if deferred_to is not None else ""
        ),
        "safety_and_authorization": str(event.get("safety_and_authorization") or (
            "Local review evidence only; recorded on the operator's explicit instruction."
        )),
        "probe_class": "none",
        "authorization_status": "not_required",
        "safe_boundary": False,
        "unexecuted_remainder_prohibited": False,
        "universal_claim": False,
        "verification_context": {
            "actor": "operator",
            "context_id": context_id,
            "fresh_context": bool(event.get("fresh_context")),
            "independent": bool(event.get("independent")),
            **_identity_context(operator, attested_by, local_user),
        },
    }
    run: dict[str, Any] = {
        "record_type": "review_run",
        "review_run_id": run_id,
        "run_kind": "reverification",
        "cycle": cycle,
        "candidate_finding_ids": [finding_id],
        "source_record_ids": [evidence_id],
        "dedup_evidence_id": evidence_id,
    }
    frozen_boundary: set[str] | None = None
    for prior_run in prior:
        if (
            prior_run.get("record_type") == "review_run"
            and prior_run.get("run_kind") == "convergence_checkpoint"
        ):
            frozen_boundary = set(_string_items(prior_run.get("frozen_boundary", [])))
    if frozen_boundary is not None and finding_id not in frozen_boundary:
        run["deviation_ids"] = [finding_id]
    kept = (
        *REVIEW_FINDING_CORE_JUDGMENT_FIELDS,
        *REVIEW_FINDING_REPAIR_JUDGMENT_FIELDS,
        *FULL_COUNCIL_TRIGGERS,
        "source_lanes",
        "approval_recheck_lanes",
        "disposition_rationale",
        "promotion_trigger",
    )
    synthesis: dict[str, Any] = {
        "record_type": "finding_synthesis",
        "record_id": synthesis_id,
        "review_run_id": run_id,
        "cycle": cycle,
        "finding_id": finding_id,
        **{
            field: list(head[field]) if isinstance(head[field], list) else head[field]
            for field in kept
            if field in head
        },
        "repair_execution_state": "operator_waived",
        "blocking_required_lanes": [],
        "evidence_record_id": evidence_id,
        "decision_authority": "operator",
        **{field: str(waiver[field]) for field in OPERATOR_CLOSE_WAIVER_FIELDS},
        **({"waiver_verify_at_delivery": True} if verify_at_delivery else {}),
        **({"waiver_deferred_to": deferred_to} if deferred_to is not None else {}),
        "supersedes_record_id": head["record_id"],
    }
    synthesis["disposition"] = derive_disposition(synthesis)
    synthesis["blocking"] = derive_blocking(synthesis)
    synthesis["review_depth"] = derive_review_depth(synthesis)
    rows = [evidence, run, synthesis]
    _append_convergence_checkpoint(prior, rows, cycle, evidence["verification_context"])
    return tuple(rows), ()


def _marker_version(text: str) -> tuple[int | None, list[str]]:
    # Applicability is a wave-header declaration, not a phrase that prose,
    # examples, or archived evidence can accidentally activate.
    header_end = text.find("\n## ")
    header = text if header_end < 0 else text[:header_end]
    matches = list(_MARKER_RE.finditer(header))
    if not matches:
        return None, []
    if len(matches) != 1:
        return None, ["review evidence marker must appear exactly once"]
    return int(matches[0].group("version")), []




def _require_fields(record: Mapping[str, Any], required: frozenset[str], optional: frozenset[str], label: str) -> list[str]:
    errors: list[str] = []
    missing = sorted(required - record.keys())
    unknown = sorted(record.keys() - required - optional)
    if missing:
        errors.append(f"{label}: missing fields: {', '.join(missing)}")
    if unknown:
        errors.append(f"{label}: unknown fields: {', '.join(unknown)}")
    return errors


def _nonempty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validated_integrity_checks(
    value: object,
    *,
    executed: bool,
    label: str,
    allow_not_applicable: bool = False,
    specialist_readiness: bool = False,
) -> tuple[dict[str, Any] | None, tuple[str, ...]]:
    """Validate the exact caller-owned integrity assertion object.

    Executed approvals and findings must affirm every applicable boolean.
    Specialist readiness permits only explicit known_bad_detected null with the
    required method carrying its scope rationale. Non-executed
    findings still use the same exact, typed shape, but may honestly carry a
    false check.  Operator sign-offs (which run no check of their own) pass
    ``allow_not_applicable`` and may also carry null, meaning not applicable.
    The builder copies these values verbatim; it never expands a single
    confirmation into several claims.
    """

    if not isinstance(value, dict):
        return None, (f"{label} requires an exact integrity_checks object",)
    keys = frozenset(value)
    missing = sorted(INTEGRITY_CHECK_FIELDS - keys)
    extra = sorted(keys - INTEGRITY_CHECK_FIELDS)
    errors: list[str] = []
    if missing:
        errors.append(f"{label} integrity_checks missing fields: " + ", ".join(missing))
    if extra:
        errors.append(f"{label} integrity_checks has unsupported fields: " + ", ".join(extra))
    for field in INTEGRITY_CHECK_BOOLEAN_FIELDS:
        field_value = value.get(field)
        if field_value is None and (allow_not_applicable or (
            specialist_readiness and field == "known_bad_detected" and field in value
        )):
            continue
        if field_value is None and field in value:
            errors.append(
                f"{label} integrity_checks.{field} must be boolean: null (not "
                "applicable) is accepted on an operator-signoff approval, or only for "
                "known_bad_detected on an unaffected specialist readiness approval. "
                + READINESS_KNOWN_BAD_GUIDANCE
            )
        elif not isinstance(field_value, bool):
            errors.append(
                f"{label} integrity_checks.{field} must be boolean"
                + (" or null" if allow_not_applicable else "")
            )
        elif executed and field_value is not True:
            errors.append(
                f"executed {label} cannot carry integrity_checks.{field}=false: "
                "affirm only checks actually demonstrated; otherwise do not "
                "record the claim as executed. "
                + (
                    "When the check was not run, state evidence.execution_status "
                    "as inferred (the claim was read) or unverified. "
                    if label == "finding event"
                    else ""
                )
                + READINESS_KNOWN_BAD_GUIDANCE
            )
    method = value.get(INTEGRITY_CHECK_METHOD_FIELD)
    if not _nonempty_string(method):
        errors.append(
            f"{label} integrity_checks.{INTEGRITY_CHECK_METHOD_FIELD} "
            "must be a non-empty string"
        )
    return (dict(value) if not errors else None), tuple(errors)


def _string_list(value: object, *, allow_empty: bool = True) -> bool:
    return (
        isinstance(value, list)
        and (allow_empty or bool(value))
        and all(_nonempty_string(item) for item in value)
        and len(value) == len(set(value))
    )


def _string_items(value: object) -> list[str]:
    """Return safe string members after shape errors have already been recorded."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _enum_error(record: Mapping[str, Any], field: str, allowed: Iterable[object], label: str) -> str | None:
    if record.get(field) not in allowed:
        return f"{label}: `{field}` has unknown value {record.get(field)!r}"
    return None


def _validate_event_metadata(
    record: Mapping[str, Any], label: str, *, expected_event: str | None = None
) -> list[str]:
    errors: list[str] = []
    has_identity = EVENT_IDENTITY_FIELD in record
    has_digest = REQUEST_DIGEST_FIELD in record
    if has_identity != has_digest:
        return [f"{label}: event_identity and request_digest must appear together"]
    if not has_identity:
        return errors
    identity = record.get(EVENT_IDENTITY_FIELD)
    if not isinstance(identity, dict):
        return [f"{label}: event_identity must be an object"]
    event_kind = identity.get("event")
    required = {"wave_id", "event", "actor", "context_id"}
    if event_kind == "approval":
        required.add("signoff_key")
    elif event_kind == "finding":
        required.update({"finding_id", "run_kind", "cycle"})
    elif event_kind == "run":
        required.update({"run_kind", "cycle"})
    else:
        errors.append(f"{label}: event_identity has unknown event {event_kind!r}")
    if set(identity) != required:
        missing = sorted(required - identity.keys())
        unknown = sorted(identity.keys() - required)
        if missing:
            errors.append(f"{label}: event_identity missing fields: {', '.join(missing)}")
        if unknown:
            errors.append(f"{label}: event_identity unknown fields: {', '.join(unknown)}")
    if expected_event is not None and event_kind != expected_event:
        errors.append(f"{label}: event_identity event must be {expected_event!r}")
    if not isinstance(identity.get("wave_id"), str) or re.fullmatch(
        r"[0-9a-z]{5,6}", str(identity.get("wave_id", ""))
    ) is None:
        errors.append(f"{label}: event_identity wave_id must be a 5- or 6-character lifecycle ID")
    for field in ("actor", "context_id"):
        if not _nonempty_string(identity.get(field)):
            errors.append(f"{label}: event_identity {field} must be a non-empty string")
    if event_kind == "approval" and not _nonempty_string(identity.get("signoff_key")):
        errors.append(f"{label}: event_identity signoff_key must be a non-empty string")
    if event_kind == "finding" and not _nonempty_string(identity.get("finding_id")):
        errors.append(f"{label}: event_identity finding_id must be a non-empty string")
    if event_kind in {"finding", "run"}:
        if identity.get("run_kind") not in RUN_KINDS:
            errors.append(f"{label}: event_identity run_kind is invalid")
        cycle = identity.get("cycle")
        if isinstance(cycle, bool) or not isinstance(cycle, int) or cycle < 0:
            errors.append(f"{label}: event_identity cycle must be a non-negative integer")
    digest = record.get(REQUEST_DIGEST_FIELD)
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        errors.append(f"{label}: request_digest must be a lowercase SHA-256 hex digest")
    context = record.get("verification_context")
    if isinstance(context, dict):
        if identity.get("actor") != context.get("actor"):
            errors.append(f"{label}: event_identity actor must match verification_context")
        if identity.get("context_id") != context.get("context_id"):
            errors.append(f"{label}: event_identity context_id must match verification_context")
    if event_kind == "run":
        if identity.get("run_kind") != record.get("run_kind"):
            errors.append(f"{label}: event_identity run_kind must match its leading record")
        if identity.get("cycle") != record.get("cycle"):
            errors.append(f"{label}: event_identity cycle must match its leading record")
    if event_kind == "approval":
        expected_claim = f"approval:{identity.get('signoff_key')}"
        if record.get("claim_id") != expected_claim:
            errors.append(f"{label}: event_identity signoff_key must match claim_id")
    if event_kind == "finding" and record.get("claim_id") != identity.get("finding_id"):
        errors.append(f"{label}: event_identity finding_id must match claim_id")
    return errors


def _validate_operator_context(context: Mapping[str, Any], label: str) -> list[str]:
    errors: list[str] = []
    if "attested_by" in context:
        # Validated as stored; never re-normalized on read (wave 1zyc3).
        problem = attested_by_problem(context["attested_by"])
        if problem is not None:
            errors.append(f"{label}.attested_by: {problem}")
    if "local_user" in context:
        local_user = context["local_user"]
        local_label = f"{label}.local_user"
        if not isinstance(local_user, dict):
            errors.append(f"{local_label}: must be an object")
        else:
            errors.extend(_require_fields(local_user, frozenset({"name", "source"}), frozenset(), local_label))
            problem = local_user_name_problem(local_user.get("name"))
            if problem is not None:
                errors.append(f"{local_label}.name: {problem}")
            source_error = _enum_error(local_user, "source", (LOCAL_USER_SOURCE,), local_label)
            if source_error:
                errors.append(source_error)
    if "operator" not in context:
        return errors
    operator = context["operator"]
    label = f"{label}.operator"
    if not isinstance(operator, dict):
        return [*errors, f"{label}: must be an object"]
    errors.extend(_require_fields(operator, frozenset({"handle", "source"}), frozenset(), label))
    if not _nonempty_string(operator.get("handle")):
        errors.append(f"{label}: `handle` must be a non-empty string")
    source_error = _enum_error(operator, "source", ("explicit", "git_email"), label)
    if source_error:
        errors.append(source_error)
    return errors


def _validate_run_shape(record: Mapping[str, Any], index: int) -> list[str]:
    label = f"review_run[{index}]"
    errors = _require_fields(record, _RUN_REQUIRED, _RUN_OPTIONAL, label)
    if not _nonempty_string(record.get("review_run_id")):
        errors.append(f"{label}: `review_run_id` must be a non-empty string")
    candidates = record.get("candidate_finding_ids")
    if candidates or record.get("dedup_evidence_id") is not None:
        if not _nonempty_string(record.get("dedup_evidence_id")):
            errors.append(f"{label}: `dedup_evidence_id` must be a non-empty string for a non-empty run")
    if not isinstance(record.get("cycle"), int) or isinstance(record.get("cycle"), bool) or record.get("cycle", -1) < 0:
        errors.append(f"{label}: `cycle` must be a non-negative integer")
    enum_error = _enum_error(record, "run_kind", RUN_KINDS, label)
    if enum_error:
        errors.append(enum_error)
    for field in ("candidate_finding_ids", "source_record_ids", "deviation_ids", "reopened_finding_ids"):
        if field in record and not _string_list(record.get(field)):
            errors.append(f"{label}: `{field}` must be a duplicate-free string list")
    if record.get("run_kind") == "convergence_checkpoint":
        if not _string_list(record.get("frozen_boundary")):
            errors.append(f"{label}: convergence_checkpoint requires duplicate-free `frozen_boundary`")
    elif "frozen_boundary" in record:
        errors.append(f"{label}: `frozen_boundary` is only valid on convergence_checkpoint")
    if "verification_context" in record:
        context = record.get("verification_context")
        if not isinstance(context, dict):
            errors.append(f"{label}: `verification_context` must be an object")
        else:
            errors.extend(
                _require_fields(
                    context,
                    _VERIFICATION_CONTEXT_REQUIRED,
                    _VERIFICATION_CONTEXT_OPTIONAL,
                    f"{label}.verification_context",
                )
            )
            errors.extend(_validate_operator_context(context, f"{label}.verification_context"))
            for field in ("actor", "context_id"):
                if not _nonempty_string(context.get(field)):
                    errors.append(
                        f"{label}.verification_context: `{field}` must be a non-empty string"
                    )
            for field in ("fresh_context", "independent"):
                if not isinstance(context.get(field), bool):
                    errors.append(f"{label}.verification_context: `{field}` must be boolean")
    errors.extend(_validate_event_metadata(record, label, expected_event="run"))
    return errors


def _validate_evidence_shape(record: Mapping[str, Any], index: int) -> list[str]:
    label = f"executable_evidence[{index}]"
    errors = _require_fields(record, _EVIDENCE_REQUIRED, _EVIDENCE_OPTIONAL, label)
    for field in (
        "evidence_record_id",
        "claim_id",
        "proposition",
        "counterexample_or_failure_condition",
        "public_path",
        "command_or_fixture",
        "expected",
        "observed",
        "artifact_or_test_id",
        "known_bad_detection_method",
        "limitations",
        "safety_and_authorization",
    ):
        if not _nonempty_string(record.get(field)):
            errors.append(f"{label}: `{field}` must be a non-empty string")
    for field, allowed in (
        ("claim_kind", EVIDENCE_CLAIM_KINDS),
        ("phase", EVIDENCE_PHASES),
        ("execution_status", EVIDENCE_STATUSES),
        ("probe_class", PROBE_CLASSES),
        ("authorization_status", AUTHORIZATION_STATUSES),
    ):
        enum_error = _enum_error(record, field, allowed, label)
        if enum_error:
            errors.append(enum_error)
    if "approval_phase" in record:
        enum_error = _enum_error(
            record, "approval_phase", APPROVAL_PHASES, label
        )
        if enum_error:
            errors.append(enum_error)
        if record.get("claim_kind") != "approval":
            errors.append(f"{label}: `approval_phase` is valid only for approval evidence")
    if "small_change_impact" in record or "small_change_content_digest" in record:
        if (record.get("claim_id") != "approval:code-reviewer" or record.get("claim_kind") != "approval"
                or record.get("small_change_impact") != "internal"):
            errors.append(f"{label}: small-change impact belongs to an internal code-reviewer approval")
        digest = record.get("small_change_content_digest")
        if record.get("approval_phase") == "delivery":
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                errors.append(f"{label}: small-change delivery requires a SHA-256 content digest")
        elif "small_change_content_digest" in record:
            errors.append(f"{label}: small-change content digest belongs to delivery")
    if "policy_receipt_id" in record:
        if not _nonempty_string(record.get("policy_receipt_id")):
            errors.append(f"{label}: `policy_receipt_id` must be a non-empty string")
        if record.get("approval_phase") != "readiness":
            errors.append(
                f"{label}: `policy_receipt_id` is valid only for readiness approval evidence"
            )
    for field in (
        "required_for_approval",
        "safe_boundary",
        "unexecuted_remainder_prohibited",
        "universal_claim",
    ):
        if not isinstance(record.get(field), bool):
            errors.append(f"{label}: `{field}` must be boolean")
    not_applicable_allowed = _accepts_not_applicable_integrity(record)
    specialist_readiness = _specialist_readiness_record(record)
    for field in INTEGRITY_CHECK_BOOLEAN_FIELDS:
        value = record.get(field)
        if value is None and field in record and not (not_applicable_allowed or (
            specialist_readiness and field == "known_bad_detected"
        )):
            errors.append(
                f"{label}: `{field}` must be boolean: null (not applicable) is "
                "accepted for operator evidence, or only for known_bad_detected on "
                "an unaffected specialist readiness approval. " + READINESS_KNOWN_BAD_GUIDANCE
            )
        elif not (isinstance(value, bool) or (value is None and field in record)):
            errors.append(f"{label}: `{field}` must be boolean")
    if not _string_list(record.get("adjacent_controls")):
        errors.append(f"{label}: `adjacent_controls` must be a duplicate-free string list")

    context = record.get("verification_context")
    if not isinstance(context, dict):
        errors.append(f"{label}: `verification_context` must be an object")
    else:
        errors.extend(
            _require_fields(
                context,
                _VERIFICATION_CONTEXT_REQUIRED,
                _VERIFICATION_CONTEXT_OPTIONAL,
                f"{label}.verification_context",
            )
        )
        errors.extend(_validate_operator_context(context, f"{label}.verification_context"))
        for field in ("actor", "context_id"):
            if not _nonempty_string(context.get(field)):
                errors.append(f"{label}.verification_context: `{field}` must be a non-empty string")
        for field in ("fresh_context", "independent"):
            if not isinstance(context.get(field), bool):
                errors.append(f"{label}.verification_context: `{field}` must be boolean")

    if record.get("required_for_approval") is True:
        if record.get("phase") != "delivery" or record.get("execution_status") != "executed":
            errors.append(
                f"{label}: required approval evidence must be executed in delivery"
            )
    if record.get("claim_kind") == "approval":
        if not str(record.get("claim_id", "")).startswith("approval:"):
            errors.append(f"{label}: approval evidence claim_id must use `approval:<signoff-key>`")
        if record.get("required_for_approval") is not True:
            errors.append(f"{label}: approval evidence must be required_for_approval")
    # Wave 21j63: optional on read, so every ledger written before the
    # verdict existed stays valid; when present it follows the write rules.
    if INTENT_FIT_FIELD in record:
        claim = str(record.get("claim_id", ""))
        signoff_key = (
            claim.removeprefix("approval:")
            if record.get("claim_kind") == "approval" and claim.startswith("approval:")
            else ""
        )
        errors.extend(
            _intent_fit_errors(
                signoff_key or "non-approval evidence",
                approval_record_phase(record),
                record,
                f"{label}:",
                require_present=False,
            )
        )
    integrity_fields = (
        "test_ran_without_unintended_skip",
        "public_path_reached",
        "boundary_values_realistic",
        "assertions_non_vacuous",
        "known_bad_detected",
    )
    if record.get("execution_status") == "executed" and not (
        is_operator_approval_record(record) or is_operator_finding_evidence(record)
    ) and any(
        record.get(field) is not True and not (
            specialist_readiness and field == "known_bad_detected"
            and field in record and record[field] is None
        ) for field in integrity_fields
    ):
        errors.append(
            f"{label}: executed evidence cannot carry a false evidence-integrity "
            "check: affirm only checks actually demonstrated; otherwise do not "
            "record the claim as executed. Operator signoff and operator-close "
            "evidence retain their separate exceptions. " + READINESS_KNOWN_BAD_GUIDANCE
        )
    if record.get("claim_kind") == "lane_reassessment":
        if record.get("execution_status") != "executed":
            errors.append(f"{label}: lane reassessment evidence must be executed")
        if not isinstance(context, dict) or context.get("fresh_context") is not True or context.get("independent") is not True:
            errors.append(f"{label}: lane reassessment evidence must be fresh and independent")
    if record.get("probe_class") == "external_or_destructive":
        if record.get("execution_status") == "executed" and record.get("authorization_status") != "authorized":
            errors.append(f"{label}: external/destructive execution requires explicit authorization")
    elif record.get("authorization_status") == "authorized":
        errors.append(f"{label}: authorization is only meaningful for external/destructive probes")
    if record.get("authorization_status") == "not_authorized" and record.get("execution_status") in {"executed", "not_applicable"}:
        errors.append(f"{label}: an unauthorized probe must remain inferred or unverified")
    if record.get("safe_boundary") is True:
        if record.get("execution_status") != "inferred" or record.get("unexecuted_remainder_prohibited") is not True:
            errors.append(
                f"{label}: safe-boundary evidence must be inferred with an explicitly prohibited unexecuted remainder"
            )
    elif record.get("unexecuted_remainder_prohibited") is True:
        errors.append(f"{label}: prohibited remainder is valid only for safe-boundary evidence")

    census = record.get("census")
    if record.get("universal_claim") is True and not isinstance(census, dict):
        errors.append(f"{label}: universal_claim requires a census object")
    if census is not None:
        if not isinstance(census, dict):
            errors.append(f"{label}: `census` must be an object")
        else:
            errors.extend(_require_fields(census, _CENSUS_REQUIRED, frozenset(), f"{label}.census"))
            for field in (
                "claim",
                "boundary",
                "inclusion_policy",
                "index_freshness",
                "residual_uncertainty",
            ):
                if not _nonempty_string(census.get(field)):
                    errors.append(f"{label}.census: `{field}` must be a non-empty string")
            for field in ("tools_and_queries", "enumerated_sites", "registration_checks", "exclusions", "tool_errors"):
                if not _string_list(census.get(field)):
                    errors.append(f"{label}.census: `{field}` must be a duplicate-free string list")
            if not isinstance(census.get("total_count"), int) or isinstance(census.get("total_count"), bool) or census.get("total_count", -1) < 0:
                errors.append(f"{label}.census: `total_count` must be a non-negative integer")
            for field in ("result_truncated", "universe_closed"):
                if not isinstance(census.get(field), bool):
                    errors.append(f"{label}.census: `{field}` must be boolean")
            for field, allowed in (
                ("index_freshness", CENSUS_FRESHNESS),
                ("residual_uncertainty_status", CENSUS_UNCERTAINTY),
            ):
                enum_error = _enum_error(census, field, allowed, f"{label}.census")
                if enum_error:
                    errors.append(enum_error)
            enumerated = census.get("enumerated_sites")
            total = census.get("total_count")
            if isinstance(enumerated, list) and isinstance(total, int) and total != len(enumerated):
                errors.append(f"{label}.census: total_count must equal the enumerated_sites count")
            closed = (
                census.get("universe_closed") is True
                and census.get("result_truncated") is False
                and not census.get("tool_errors")
                and census.get("index_freshness") == "current"
                and census.get("residual_uncertainty_status") == "none"
            )
            if not closed and record.get("execution_status") != "unverified":
                errors.append(f"{label}: an open, stale, uncertain, truncated, or tool-failed census must be unverified")
    expected_event = None
    if record.get("claim_kind") == "approval":
        expected_event = "approval"
    elif record.get("claim_kind") == "finding":
        expected_event = "finding"
    errors.extend(_validate_event_metadata(record, label, expected_event=expected_event))
    return errors


def _validate_synthesis_shape(
    record: Mapping[str, Any], index: int, *, closure: bool, closed: bool = False
) -> list[str]:
    label = f"finding_synthesis[{index}]"
    errors = _require_fields(record, _SYNTHESIS_REQUIRED, _SYNTHESIS_OPTIONAL, label)
    for field in (
        "record_id", "review_run_id", "finding_id", "evidence_record_id", "disposition_rationale"
    ):
        if not _nonempty_string(record.get(field)):
            errors.append(f"{label}: `{field}` must be a non-empty string")
    if not isinstance(record.get("cycle"), int) or isinstance(record.get("cycle"), bool) or record.get("cycle", -1) < 0:
        errors.append(f"{label}: `cycle` must be a non-negative integer")

    enums = {
        "validation_status": VALIDATION_STATUSES,
        "scope_relation": SCOPE_RELATIONS,
        "contract_relevance": CONTRACT_RELEVANCES,
        "supported_reachability": TRISTATE,
        "attacker_reachability": TRISTATE,
        "authority_domain": AUTHORITY_DOMAINS,
        "authority_delta": AUTHORITY_DELTAS,
        "observable_impact": OBSERVABLE_IMPACTS,
        "containment": CONTAINMENTS,
        "fix_risk": FIX_RISKS,
        "optional_value": OPTIONAL_VALUES,
        "repair_scope_bounded": REPAIR_SCOPE_BOUNDED,
        "repair_safety": REPAIR_SAFETIES,
        "benefit_vs_fix_risk": BENEFIT_VS_FIX_RISKS,
        "rejection_basis": REJECTION_BASES,
        "disposition": DISPOSITIONS,
        "decision_authority": DECISION_AUTHORITIES,
        "review_depth": REVIEW_DEPTHS,
        "repair_execution_state": REPAIR_EXECUTION_STATES,
    }
    for field, allowed in enums.items():
        enum_error = _enum_error(record, field, allowed, label)
        if enum_error:
            errors.append(enum_error)
    for field in ("supported_reachability", "attacker_reachability", "repair_scope_bounded"):
        value = record.get(field)
        if not (isinstance(value, bool) or value == "unverified"):
            errors.append(f"{label}: `{field}` must be boolean or `unverified`")
    for field in ("introduced_or_worsened_by_wave", "blocking", *FULL_COUNCIL_TRIGGERS):
        if record.get(field) not in {False, True} or not isinstance(record.get(field), bool):
            errors.append(f"{label}: `{field}` must be boolean")
    for field in ("source_lanes", "blocking_required_lanes"):
        if not _string_list(record.get(field)):
            errors.append(f"{label}: `{field}` must be a duplicate-free string list")
    if "approval_recheck_lanes" in record and not _string_list(record.get("approval_recheck_lanes")):
        errors.append(f"{label}: `approval_recheck_lanes` must be a duplicate-free string list")
    if isinstance(record.get("source_lanes"), list) and isinstance(record.get("blocking_required_lanes"), list):
        unknown_lanes = set(_string_items(record["blocking_required_lanes"])) - set(
            _string_items(record["source_lanes"])
        )
        if unknown_lanes:
            errors.append(f"{label}: blocking required lanes must also appear in source_lanes")

    # Wave 22upa (change 22ubf): a closed wave's derived fields are not recomputed; its
    # recorded dispositions stay valid as written. In an open wave a pre-rule `maybe_later`
    # or `dont_do_later` that would now derive `security_unsettled` is accepted as written.
    expected_disposition = _validation_disposition(record, closed=closed)
    if closed:
        expected_blocking = record.get("blocking") is True
    else:
        expected_blocking = derive_blocking(record)
        expected_depth = derive_review_depth(record, disposition=expected_disposition)
        if record.get("disposition") != expected_disposition:
            errors.append(f"{label}: disposition must be derived as `{expected_disposition}`")
        if record.get("blocking") is not expected_blocking:
            errors.append(f"{label}: blocking must be derived as {str(expected_blocking).lower()}")
        if record.get("review_depth") != expected_depth:
            errors.append(f"{label}: review_depth must be derived as `{expected_depth}`")

    disposition = expected_disposition
    rejection_basis = record.get("rejection_basis")
    repair_state = record.get("repair_execution_state")
    if disposition in {"do_now", "maybe_later", "not_issue"} and rejection_basis != "none":
        errors.append(f"{label}: {disposition} requires rejection_basis `none`")
    if disposition in {"dont_do_later", SECURITY_UNSETTLED} and rejection_basis == "none":
        errors.append(f"{label}: {disposition} requires a non-none rejection_basis")
    if rejection_basis in PROMOTION_TRIGGER_REJECTION_BASES:
        if not _nonempty_string(record.get("promotion_trigger")):
            errors.append(f"{label}: rejection basis `{rejection_basis}` requires promotion_trigger")
    elif "promotion_trigger" in record:
        errors.append(f"{label}: promotion_trigger is not valid for rejection basis `{rejection_basis}`")

    if disposition in {"not_issue", "dont_do_later"}:
        if repair_state != "not_required":
            errors.append(f"{label}: {disposition} requires repair_execution_state `not_required`")
        if "follow_on_id" in record:
            errors.append(f"{label}: {disposition} must not create follow-on debt")
    elif disposition == SECURITY_UNSETTLED:
        # Never completed: it stays pending until fresh evidence settles it or the
        # operator closes it (`operator_waived`).
        if repair_state not in {"pending", "operator_waived"}:
            errors.append(
                f"{label}: {SECURITY_UNSETTLED} requires repair_execution_state "
                "`pending` or `operator_waived`"
            )
        if "follow_on_id" in record:
            errors.append(f"{label}: {disposition} must not create follow-on debt")
    elif repair_state not in {"pending", "completed", "operator_waived"}:
        errors.append(f"{label}: actionable disposition requires pending, completed, or operator_waived repair state")
    waiver_fields = OPERATOR_CLOSE_WAIVER_FIELDS
    if repair_state == "operator_waived":
        if record.get("decision_authority") != "operator":
            errors.append(f"{label}: operator_waived requires decision_authority `operator`")
        for field in waiver_fields:
            if not _nonempty_string(record.get(field)):
                errors.append(f"{label}: operator_waived requires `{field}`")
    elif any(field in record for field in waiver_fields):
        errors.append(f"{label}: waiver fields are valid only for operator_waived state")
    if "waiver_verify_at_delivery" in record and not (
        repair_state == "operator_waived" and record.get("blocking") is True
        and record["waiver_verify_at_delivery"] is True
    ):
        errors.append(f"{label}: waiver_verify_at_delivery requires an ordinary blocking operator waiver")
    if "waiver_deferred_to" in record and not (
        repair_state == "operator_waived" and _nonempty_string(record["waiver_deferred_to"])
        and "waiver_verify_at_delivery" not in record
    ):
        errors.append(f"{label}: waiver_deferred_to requires an operator waiver naming its destination")

    if record.get("blocking_required_lanes") and not expected_blocking:
        # Name the COUPLING, not just the field. The observed failure is a caller
        # softening the judgment to signal "it is repaired now", which makes
        # `blocking` derive false while the lanes it must keep are still listed.
        # Point at the guided action's `judgment_template`, which carries the
        # finding's original judgment and is the copyable fix.
        errors.append(
            f"{label}: non-blocking synthesis cannot retain blocking_required_lanes. "
            "`blocking` is DERIVED from the judgment, never declared, so retaining "
            "lanes requires a judgment that still derives blocking=true. A "
            "reverification records that the repair happened, NOT that the defect "
            "was never real: reuse the finding's original judgment from the guided "
            "action's `judgment_template` (its `blocking_constraint` states this) "
            "and let repair_execution_state carry the completion."
        )
    return errors


def _safe_material_blocker(record: Mapping[str, Any]) -> bool:
    return bool(
        derive_blocking(record)
        and record.get("supported_reachability") is True
        and record.get("observable_impact") in {"material", "critical"}
        and _nonempty_string(record.get("evidence_record_id"))
    )


def _repair_cycle_progress(
    records: Iterable[Mapping[str, Any]],
    *,
    closed: bool = False,
) -> tuple[frozenset[int], tuple[str, ...]]:
    """Derive aggregate repair-cycle completion across per-finding and batch runs.

    ``closed`` (wave 22upa, change 22ubf): a closed wave's chain is judged by each
    record's stored disposition, never re-derived.
    """

    def disposition_of(row: Mapping[str, Any]) -> str:
        return _validation_disposition(row, closed=closed)

    rows = [dict(record) for record in records]
    runs = [record for record in rows if record.get("record_type") == "review_run"]
    by_run: dict[str, list[dict[str, Any]]] = {}
    evidence_by_id = {
        str(record.get("evidence_record_id")): record
        for record in rows
        if record.get("record_type") == "executable_evidence"
        and isinstance(record.get("evidence_record_id"), str)
    }
    for record in rows:
        if record.get("record_type") == "finding_synthesis":
            by_run.setdefault(str(record.get("review_run_id")), []).append(record)

    initial_delivery_positions: list[int] = []
    origin_kind_by_finding: dict[str, str] = {}
    for run in runs:
        kind = run.get("run_kind")
        for row in by_run.get(str(run.get("review_run_id")), []):
            finding_id = row.get("finding_id")
            if isinstance(finding_id, str) and isinstance(kind, str):
                origin_kind_by_finding.setdefault(finding_id, kind)
    starts: dict[int, dict[str, int]] = {}
    terminal: dict[int, set[str]] = {}
    completed: set[int] = set()
    errors: list[str] = []

    for position, run in enumerate(runs):
        cycle = run.get("cycle")
        kind = run.get("run_kind")
        if not isinstance(cycle, int) or isinstance(cycle, bool):
            continue
        if kind == "initial_delivery":
            initial_delivery_positions.append(position)
            continue
        run_syntheses = by_run.get(str(run.get("review_run_id")), [])
        actionable = [
            row
            for row in run_syntheses
            if disposition_of(row) in REPAIR_CHAIN_DISPOSITIONS
        ]
        if kind == "repair_start":
            if cycle < 1:
                errors.append(
                    f"review run `{run.get('review_run_id')}` repair_start requires cycle >= 1"
                )
            requires_initial_delivery = not actionable or any(
                origin_kind_by_finding.get(str(row.get("finding_id"))) != "readiness"
                for row in actionable
            )
            if requires_initial_delivery and (
                not initial_delivery_positions or initial_delivery_positions[0] >= position
            ):
                errors.append(
                    f"review run `{run.get('review_run_id')}` repair_start requires preceding initial_delivery synthesis"
                )
            if cycle > 1 and cycle - 1 not in completed:
                errors.append(
                    f"repair cycle {cycle} starts before cycle {cycle - 1} completes"
                )
            if cycle in completed:
                errors.append(
                    f"repair cycle {cycle} cannot add a repair_start after aggregate completion"
                )
            if not actionable:
                errors.append(
                    f"review run `{run.get('review_run_id')}` repair_start requires an actionable synthesis row"
                )
            cycle_starts = starts.setdefault(cycle, {})
            for row in actionable:
                finding_id = row.get("finding_id")
                if not isinstance(finding_id, str):
                    continue
                if finding_id in cycle_starts:
                    errors.append(
                        f"repair cycle {cycle} has more than one repair_start for `{finding_id}`"
                    )
                else:
                    cycle_starts[finding_id] = position
        elif kind in {"reverification", "convergence_checkpoint"}:
            if kind == "reverification" and not run_syntheses:
                errors.append(
                    f"review run `{run.get('review_run_id')}` reverification requires a synthesis row"
                )
            cycle_starts = starts.get(cycle, {})
            cycle_terminal = terminal.setdefault(cycle, set())
            # A reverification may truthfully reclassify a started finding as
            # non-actionable. Convergence checkpoints, however, may also carry
            # newly observed non-actionable boundary rows that were never part
            # of the repair cycle; only their actionable rows participate.
            progress_rows = run_syntheses if kind == "reverification" else actionable
            for row in progress_rows:
                finding_id = row.get("finding_id")
                if not isinstance(finding_id, str):
                    continue
                start_position = cycle_starts.get(finding_id)
                operator_close = (
                    row.get("repair_execution_state") == "operator_waived"
                    and (
                        disposition_of(row) == SECURITY_UNSETTLED
                        or (
                            row.get("blocking") is True
                            and _operator_waiver_evidence(evidence_by_id.get(str(row.get("evidence_record_id")), {}))
                        )
                    )
                )
                if operator_close and (start_position is None or start_position >= position):
                    # Wave 22upa (change 22ubf): an operator close with no open cycle for
                    # its finding is recorded in the wave's next cycle without a
                    # repair_start; it makes no progress in that cycle.
                    continue
                if start_position is None or start_position >= position:
                    # Self-correcting (wave 1tis9): name the corrective call.
                    # A repair cycle opens with a repair_start recorded BEFORE
                    # the mutation; the reverification then clears the lane.
                    errors.append(
                        f"reverification cycle {cycle} for `{finding_id}` has no "
                        "preceding repair_start — record one first: "
                        'event="finding", run_kind="repair_start", '
                        f'cycle={cycle}, finding_id="{finding_id}" (the '
                        "implementer records it before repairing; the blocking "
                        "reviewer lane then submits this reverification)"
                    )
                    continue
                if finding_id in cycle_terminal and kind == "reverification":
                    errors.append(
                        f"repair cycle {cycle} cannot reverify terminal finding `{finding_id}` again"
                    )
                    continue
                no_required_lanes = not _string_items(
                    row.get("blocking_required_lanes", [])
                )
                repair_state = row.get("repair_execution_state")
                disposition = disposition_of(row)
                actionable_terminal = (
                    disposition in {"do_now", "maybe_later"}
                    and repair_state in {"completed", "operator_waived"}
                ) or (disposition == SECURITY_UNSETTLED and repair_state == "operator_waived")
                reclassified_terminal = (
                    disposition in {"not_issue", "dont_do_later"}
                    and repair_state == "not_required"
                )
                if no_required_lanes and (
                    actionable_terminal or reclassified_terminal
                ):
                    if repair_state != "operator_waived":
                        evidence = evidence_by_id.get(
                            str(row.get("evidence_record_id"))
                        )
                        context = (
                            evidence.get("verification_context")
                            if isinstance(evidence, Mapping)
                            else None
                        )
                        if not isinstance(context, Mapping) or (
                            context.get("fresh_context") is not True
                            or context.get("independent") is not True
                        ):
                            errors.append(
                                f"terminal reverification cycle {cycle} for "
                                f"`{finding_id}` requires fresh independent evidence"
                            )
                            continue
                    cycle_terminal.add(finding_id)
            started_findings = set(cycle_starts)
            if started_findings and started_findings.issubset(cycle_terminal):
                completed.add(cycle)

    return frozenset(completed), tuple(errors)


def _validate_relationships(
    records: list[dict[str, Any]], *, closure: bool, closed: bool = False
) -> list[str]:
    errors: list[str] = []
    runs: list[dict[str, Any]] = [record for record in records if record.get("record_type") == "review_run"]
    syntheses: list[dict[str, Any]] = [record for record in records if record.get("record_type") == "finding_synthesis"]
    evidence_rows: list[dict[str, Any]] = [
        record for record in records if record.get("record_type") == "executable_evidence"
    ]
    if not runs:
        # A newly-created planned wave opts into the protocol before any review
        # claim exists.  Its empty marker-owned JSONL block is valid; lifecycle
        # gates require the phase-appropriate run before readiness/review, and
        # closure always requires at least one sealed run.
        return [f"marked {_vocab.tier_noun('container')} requires at least one Review Run Record before closure"] if closure else []

    run_ids: dict[str, dict[str, Any]] = {}
    record_ids: dict[str, dict[str, Any]] = {}
    evidence_ids: dict[str, dict[str, Any]] = {}
    finding_origin_phases = _finding_origin_phases(records)
    run_positions: dict[str, int] = {}
    for position, run in enumerate(runs):
        run_id = run.get("review_run_id")
        if isinstance(run_id, str):
            if run_id in run_ids:
                errors.append(f"duplicate review_run_id `{run_id}`")
            else:
                run_ids[run_id] = run
                run_positions[run_id] = position
    for synthesis in syntheses:
        record_id = synthesis.get("record_id")
        if isinstance(record_id, str):
            if record_id in record_ids:
                errors.append(f"duplicate synthesis record_id `{record_id}`")
            else:
                record_ids[record_id] = synthesis
    for evidence in evidence_rows:
        evidence_id = evidence.get("evidence_record_id")
        if isinstance(evidence_id, str):
            if evidence_id in evidence_ids:
                errors.append(f"duplicate executable evidence_record_id `{evidence_id}`")
            else:
                evidence_ids[evidence_id] = evidence

    if closure and not any(
        evidence.get("claim_kind") == "approval"
        and evidence.get("required_for_approval") is True
        and evidence.get("phase") == "delivery"
        and evidence.get("execution_status") == "executed"
        for evidence in evidence_rows
    ):
        errors.append(f"marked {_vocab.tier_noun('container')} closure requires executed delivery evidence for a required approval")

    for run in runs:
        evidence_id = run.get("dedup_evidence_id")
        candidates = _string_items(run.get("candidate_finding_ids", []))
        if not candidates and evidence_id is None:
            continue
        evidence = evidence_ids.get(str(evidence_id))
        if evidence is None:
            errors.append(
                f"review run `{run.get('review_run_id')}` references missing dedup executable evidence `{evidence_id}`"
            )
        elif evidence.get("claim_kind") not in {"dedup", "census"} and not (
            len(candidates) == 1
            and evidence.get("claim_kind") == "finding"
            and evidence.get("claim_id") == candidates[0]
        ):
            errors.append(
                f"review run `{run.get('review_run_id')}` sealed-universe evidence must be dedup/census or its sole finding evidence"
            )
        elif (
            evidence.get("execution_status") != "executed"
            # Change 242k4: a one-candidate run may reuse its own finding evidence
            # as the sealed-universe proof, whatever that finding's status. Separate
            # dedup and census evidence must still be executed.
            and evidence.get("claim_kind") != "finding"
        ):
            errors.append(
                f"review run `{run.get('review_run_id')}` dedup evidence must be executed"
            )
        elif records.index(evidence) > records.index(run):
            errors.append(
                f"review run `{run.get('review_run_id')}` cannot be sealed before its dedup evidence"
            )
    for synthesis in syntheses:
        evidence_id = synthesis.get("evidence_record_id")
        evidence = evidence_ids.get(str(evidence_id))
        if evidence is None:
            errors.append(
                f"synthesis `{synthesis.get('record_id')}` references missing executable evidence `{evidence_id}`"
            )
        elif evidence.get("claim_id") != synthesis.get("finding_id"):
            errors.append(
                f"synthesis `{synthesis.get('record_id')}` evidence claim_id must equal finding_id"
            )
        elif evidence.get("claim_kind") != "finding":
            errors.append(
                f"synthesis `{synthesis.get('record_id')}` evidence must have claim_kind `finding`"
            )
        elif records.index(evidence) > records.index(synthesis):
            errors.append(
                f"synthesis `{synthesis.get('record_id')}` cannot precede its executable finding evidence"
            )
        elif evidence.get("execution_status") in {"unverified", "not_applicable"} and (
            synthesis.get("blocking") is True if closed else derive_blocking(synthesis)
        ):
            errors.append(
                f"blocking synthesis `{synthesis.get('record_id')}` cannot rely on unverified/not_applicable evidence"
            )

    by_run: dict[str, list[dict[str, Any]]] = {}
    for synthesis in syntheses:
        run_id = synthesis.get("review_run_id")
        by_run.setdefault(str(run_id), []).append(synthesis)
        run = run_ids.get(str(run_id))
        if run is None:
            errors.append(f"synthesis `{synthesis.get('record_id')}` references unknown review run `{run_id}`")
        elif synthesis.get("cycle") != run.get("cycle"):
            errors.append(f"synthesis `{synthesis.get('record_id')}` cycle does not match its review run")
        elif records.index(synthesis) < records.index(run):
            errors.append(f"synthesis `{synthesis.get('record_id')}` cannot precede its sealing review run")

    for run_id, run in run_ids.items():
        candidates = run.get("candidate_finding_ids")
        if not isinstance(candidates, list):
            continue
        safe_candidates = _string_items(candidates)
        found = [row.get("finding_id") for row in by_run.get(run_id, []) if isinstance(row.get("finding_id"), str)]
        missing = sorted(set(safe_candidates) - set(found))
        extra = sorted(set(found) - set(safe_candidates))
        duplicates = sorted(item for item in set(found) if found.count(item) > 1)
        if missing:
            errors.append(f"review run `{run_id}` missing synthesis rows for: {', '.join(missing)}")
        if extra:
            errors.append(f"review run `{run_id}` has synthesis rows outside sealed candidates: {', '.join(extra)}")
        if duplicates:
            errors.append(f"review run `{run_id}` has duplicate synthesis rows for: {', '.join(duplicates)}")

    heads: dict[str, str] = {}
    used_reassessments: set[str] = set()
    ordered_syntheses = sorted(
        syntheses,
        key=lambda row: (run_positions.get(str(row.get("review_run_id")), 10**9), records.index(row)),
    )
    for row in ordered_syntheses:
        finding_id = row.get("finding_id")
        record_id = row.get("record_id")
        if not isinstance(finding_id, str) or not isinstance(record_id, str):
            continue
        supersedes = row.get("supersedes_record_id")
        prior_head = heads.get(finding_id)
        if prior_head is None:
            if supersedes is not None:
                errors.append(f"synthesis `{record_id}` supersedes a record before its finding chain begins")
        elif supersedes != prior_head:
            errors.append(f"synthesis `{record_id}` must supersede current head `{prior_head}`")
        if supersedes is not None:
            prior = record_ids.get(str(supersedes))
            if prior is None:
                errors.append(f"synthesis `{record_id}` supersedes unknown record `{supersedes}`")
            elif prior.get("finding_id") != finding_id:
                errors.append(f"synthesis `{record_id}` crosses finding supersession chains")
            else:
                cleared = set(_string_items(prior.get("blocking_required_lanes", []))) - set(
                    _string_items(row.get("blocking_required_lanes", []))
                )
                downgraded = prior.get("blocking") is True and row.get("blocking") is not True
                if cleared or downgraded:
                    waived = row.get("repair_execution_state") == "operator_waived"
                    reassessment = evidence_ids.get(str(row.get("lane_reassessment_evidence_id")))
                    context = reassessment.get("verification_context") if reassessment else None
                    origin_phase = finding_origin_phases.get(finding_id)
                    reassessment_phase = reassessment.get("phase") if reassessment else None
                    # Readiness findings historically completed during delivery review.
                    # Keep those valid while allowing the new same-phase readiness path;
                    # delivery findings must never be cleared by an earlier phase.
                    phase_is_valid = (
                        reassessment_phase in {"readiness", "delivery"}
                        if origin_phase == "readiness"
                        else reassessment_phase == origin_phase
                    )
                    reassessed = bool(
                        reassessment
                        and reassessment.get("claim_kind") == "lane_reassessment"
                        and reassessment.get("claim_id") == finding_id
                        and reassessment.get("execution_status") == "executed"
                        and phase_is_valid
                        and isinstance(context, dict)
                        and {canonical_council_actor(lane) for lane in cleared}
                        == {canonical_council_actor(context.get("actor"))}
                        and context.get("fresh_context") is True
                        and context.get("independent") is True
                    )
                    reassessment_id = str(row.get("lane_reassessment_evidence_id"))
                    if reassessed and reassessment_id in used_reassessments:
                        reassessed = False
                    elif reassessed:
                        used_reassessments.add(reassessment_id)
                    if not (waived or reassessed):
                        errors.append(
                            f"synthesis `{record_id}` cannot clear a required-lane block without lane reassessment evidence or operator waiver"
                        )
        heads[finding_id] = record_id

    for current in record_ids.values():
        if (
            _validation_disposition(current, closed=closed) in {"do_now", "maybe_later"}
            and current.get("repair_execution_state") == "completed"
            and run_ids.get(str(current.get("review_run_id")), {}).get("run_kind")
            not in {"reverification", "convergence_checkpoint"}
        ):
            errors.append(
                f"synthesis `{current.get('record_id')}` for `{current.get('finding_id')}` may be completed only by reverification"
            )

    if closure:
        for finding_id, record_id in heads.items():
            current = record_ids[record_id]
            if _validation_disposition(current, closed=closed) in REPAIR_CHAIN_DISPOSITIONS and current.get(
                "repair_execution_state"
            ) not in {"completed", "operator_waived"}:
                errors.append(
                    f"current synthesis `{record_id}` for `{finding_id}` must be completed or operator-waived before closure"
                )
            if current.get("blocking_required_lanes"):
                errors.append(
                    f"current synthesis `{record_id}` for `{finding_id}` retains unresolved required lanes. "
                    "Derive the current phase-correct lane action through wf_review_wave "
                    "before retrying."
                )

    last_cycle = -1
    completed_cycles, cycle_errors = _repair_cycle_progress(records, closed=closed)
    errors.extend(cycle_errors)
    frozen_boundary: set[str] | None = None
    for position, run in enumerate(runs):
        cycle = run.get("cycle")
        kind = run.get("run_kind")
        if not isinstance(cycle, int) or isinstance(cycle, bool):
            continue
        if kind not in {"readiness", "initial_delivery"}:
            if cycle < last_cycle:
                errors.append(f"review run `{run.get('review_run_id')}` decreases the wave cycle")
            last_cycle = max(last_cycle, cycle)
        if kind in {"readiness", "initial_delivery"} and cycle != 0:
            errors.append(f"review run `{run.get('review_run_id')}` kind `{kind}` requires cycle 0")
        if kind == "convergence_checkpoint":
            if cycle < 2 or not {1, 2}.issubset(completed_cycles):
                errors.append("convergence_checkpoint requires two completed repair cycles")
            frozen_boundary = set(_string_items(run.get("frozen_boundary", [])))

        candidates_for_run = set(_string_items(run.get("candidate_finding_ids", [])))
        deviations_for_run = set(_string_items(run.get("deviation_ids", [])))
        reopened_for_run = set(_string_items(run.get("reopened_finding_ids", [])))
        if deviations_for_run - candidates_for_run:
            errors.append(f"review run `{run.get('review_run_id')}` deviation_ids must be sealed candidates")
        if reopened_for_run - candidates_for_run:
            errors.append(f"review run `{run.get('review_run_id')}` reopened_finding_ids must be sealed candidates")
        prior_findings = {
            row.get("finding_id")
            for prior_run in runs[:position]
            for row in by_run.get(str(prior_run.get("review_run_id")), [])
            if isinstance(row.get("finding_id"), str)
        }
        unknown_reopens = reopened_for_run - prior_findings
        if unknown_reopens:
            errors.append(
                f"review run `{run.get('review_run_id')}` reopens unknown findings: {', '.join(sorted(unknown_reopens))}"
            )

        if frozen_boundary is not None and kind != "convergence_checkpoint":
            for finding_id in candidates_for_run - frozen_boundary - deviations_for_run:
                row = next(
                    (item for item in by_run.get(str(run.get("review_run_id")), []) if item.get("finding_id") == finding_id),
                    None,
                )
                evidence = evidence_ids.get(str(row.get("evidence_record_id"))) if row else None
                safely_evidenced = bool(
                    row is not None
                    and _safe_material_blocker(row)
                    and evidence is not None
                    and (
                        evidence.get("execution_status") == "executed"
                        or (
                            evidence.get("safe_boundary") is True
                            and evidence.get("execution_status") == "inferred"
                            and evidence.get("unexecuted_remainder_prohibited") is True
                        )
                    )
                )
                if not safely_evidenced:
                    errors.append(
                        f"review run `{run.get('review_run_id')}` exceeds frozen boundary with `{finding_id}` without acknowledged deviation or safely evidenced material blocker"
                    )
    if {1, 2}.issubset(completed_cycles) and frozen_boundary is None:
        errors.append("two completed repair cycles require a convergence_checkpoint")
    return errors


def _validate_operator_close_links(
    records: list[dict[str, Any]], *, closed: bool
) -> list[str]:
    """Link typed waivers to the operator and the exact finding they supersede."""

    errors: list[str] = []
    syntheses = [record for record in records if record.get("record_type") == "finding_synthesis"]
    evidence_rows = [record for record in records if record.get("record_type") == "executable_evidence"]
    evidence_ids = {
        str(record.get("evidence_record_id")): record for record in evidence_rows
    }
    synthesis_ids = {str(row.get("record_id")): row for row in syntheses}
    run_kinds = {
        str(row.get("review_run_id")): row.get("run_kind")
        for row in records if row.get("record_type") == "review_run"
    }
    origin_phases = _finding_origin_phases(records)
    deferral_record_ids = {
        entry["deferral_record_id"]
        for history in operator_waiver_history(records).values()
        for entry in history
        if entry.get("deferral_record_id")
    }
    operator_close_evidence: set[str] = set()
    for synthesis in syntheses:
        if synthesis.get("repair_execution_state") != "operator_waived":
            continue
        security_candidate = _validation_disposition(synthesis, closed=closed) == SECURITY_UNSETTLED
        evidence_id = str(synthesis.get("evidence_record_id"))
        evidence = evidence_ids.get(evidence_id, {})
        operator_evidence = is_operator_finding_evidence(evidence)
        verify_at_delivery = synthesis.get("waiver_verify_at_delivery") is True
        if not (security_candidate or _operator_waiver_evidence(evidence) or verify_at_delivery):
            # Historical ordinary waiver rows can predate the typed operator-close event.
            continue
        if not operator_evidence:
            errors.append(
                f"synthesis `{synthesis.get('record_id')}`: an operator_waived "
                f"{synthesis.get('disposition')} synthesis requires linked evidence whose "
                "verification_context.actor is `operator` (the operator close)"
            )
            continue
        operator_close_evidence.add(evidence_id)
        deferral = "waiver_deferred_to" in synthesis
        if deferral and synthesis.get("record_id") not in deferral_record_ids:
            errors.append(
                f"synthesis `{synthesis.get('record_id')}`: waiver_deferred_to is valid only on "
                "an operator waiver that settles owed delivery verification"
            )
            continue
        if security_candidate:
            continue
        previous = synthesis_ids.get(str(synthesis.get("supersedes_record_id")))
        unchanged_fields = (
            *REVIEW_FINDING_CORE_JUDGMENT_FIELDS, *REVIEW_FINDING_REPAIR_JUDGMENT_FIELDS,
            *FULL_COUNCIL_TRIGGERS, "source_lanes", "approval_recheck_lanes", "promotion_trigger",
        )
        if not (
            previous and previous.get("blocking") is True
            and (
                _waivable_finding(previous)
                or (deferral and previous.get("repair_execution_state") == "operator_waived")
            )
            and run_kinds.get(str(synthesis.get("review_run_id"))) == "reverification"
            and not synthesis.get("blocking_required_lanes")
            and all(synthesis.get(field) == previous.get(field) for field in unchanged_fields)
            and (not verify_at_delivery or origin_phases.get(str(synthesis.get("finding_id"))) == "readiness")
        ):
            errors.append(
                f"synthesis `{synthesis.get('record_id')}`: an ordinary typed waiver must "
                "preserve the judgment and review scope of the unresolved blocking head it supersedes"
            )
    for evidence in evidence_rows:
        if (
            _operator_waiver_evidence(evidence)
            and str(evidence.get("evidence_record_id")) not in operator_close_evidence
        ):
            errors.append(
                f"executable evidence `{evidence.get('evidence_record_id')}`: operator finding "
                "evidence without affirmed integrity checks is valid only as the operator "
                "close of an eligible finding"
            )

    return errors


def validate_review_evidence_records(
    records: Iterable[Mapping[str, Any]],
    *,
    closure: bool = False,
    closed: bool = False,
) -> tuple[str, ...]:
    """Validate already-parsed canonical records independent of their container.

    ``closed`` (wave 22upa, change 22ubf): the records belong to a wave whose record
    `Status` is `closed`. Derived fields (`disposition`, `blocking`, `review_depth`) are
    not recomputed and the repair-chain checks read each record's stored disposition, so
    a closed wave's recorded dispositions stay valid as written. Schema, identity,
    digests, chain linkage and the projection checks still run.
    """

    rows = [dict(record) for record in records]
    errors: list[str] = []
    for index, record in enumerate(rows):
        record_type = record.get("record_type")
        if record_type == "review_run":
            errors.extend(_validate_run_shape(record, index))
        elif record_type == "executable_evidence":
            errors.extend(_validate_evidence_shape(record, index))
        elif record_type == "finding_synthesis":
            errors.extend(_validate_synthesis_shape(record, index, closure=closure, closed=closed))
        elif record_type == REVIEW_POLICY_RECEIPT_RECORD_TYPE:
            errors.extend(
                f"review_policy_receipt[{index}]: {error}"
                for error in validate_policy_receipt(record)
            )
        else:
            errors.append(f"record[{index}]: unknown record_type {record_type!r}")
    receipts = [
        record
        for record in rows
        if record.get("record_type") == REVIEW_POLICY_RECEIPT_RECORD_TYPE
    ]
    receipt_ids: set[str] = set()
    for position, receipt in enumerate(receipts):
        receipt_id = str(receipt.get("receipt_id") or "")
        if receipt_id in receipt_ids:
            errors.append(f"review_policy_receipt duplicate receipt_id: {receipt_id}")
        if position == 0:
            if "supersedes_receipt_id" in receipt:
                errors.append("genesis review_policy_receipt may not supersede a receipt")
        else:
            parent = str(receipt.get("supersedes_receipt_id") or "")
            expected_parent = str(receipts[position - 1].get("receipt_id") or "")
            if parent != expected_parent:
                errors.append(
                    "review_policy_receipt chain must supersede the immediately "
                    f"previous receipt ({expected_parent})"
                )
        parent_id = (
            GENESIS_RECEIPT_PARENT
            if position == 0
            else str(receipts[position - 1].get("receipt_id") or "")
        )
        try:
            expected_id = derive_receipt_id(
                receipt_semantic_fields(receipt), parent_id
            )
        except (KeyError, TypeError, ValueError):
            expected_id = ""
        if expected_id and receipt_id != expected_id:
            errors.append(
                "review_policy_receipt receipt_id does not match its semantic fields and parent"
            )
        receipt_ids.add(receipt_id)
    errors.extend(_validate_relationships(rows, closure=closure, closed=closed))
    errors.extend(_validate_operator_close_links(rows, closed=closed))
    if closure and not errors:
        for finding_id, history in operator_waiver_history(rows).items():
            if history[-1]["pending"]:
                errors.append(f"finding `{finding_id}` still requires the waiver's delivery verification")
    return tuple(errors)


def read_review_event_ledger(
    wave_path: Path,
) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """Read the fixed sibling ledger and validate its canonical byte envelope."""

    path_error = _review_authority_path_error(wave_path)
    if path_error:
        return (), (f"canonical review event ledger path is unsafe: {path_error}",)
    path = review_event_path(wave_path)
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return (), (f"canonical review event ledger is missing: {path.name}",)
    except OSError as exc:
        # Path-free like the missing-file sibling above: OSError.__str__
        # embeds the absolute path, and this string ships to operators
        # through tool diagnostics (1uzwh delivery-council finding).
        cause = exc.strerror or type(exc).__name__
        return (), (
            f"canonical review event ledger is unreadable: {path.name}: {cause}",
        )
    return parse_review_event_bytes(data)


def validate_external_review_evidence(
    wave_path: Path,
    *,
    closure: bool = False,
    wave_text: str | None = None,
    closed: bool = False,
) -> ReviewEvidenceValidation:
    """Validate one wave directly from its declaration and fixed sibling ledger.

    ``wave_text`` (wave 200xy, change 200v1): the record text a caller already
    read under its own read rule (docs-lint reads record documents through the
    member-doc rule); when given, the record is not read again."""

    wave_md = Path(wave_path)
    if wave_md.name != _vocab.RECORD_FILENAME:
        wave_md = wave_md / _vocab.RECORD_FILENAME
    path_error = _review_authority_path_error(wave_md)
    if path_error:
        authority_errors = (f"review authority path is unsafe: {path_error}",)
        return ReviewEvidenceValidation(
            None, (), authority_errors, authority_errors=authority_errors
        )
    try:
        text = _canonicalize_finding_synthesis_markers(
            wave_md.read_text(encoding="utf-8") if wave_text is None else wave_text
        )
    except (OSError, UnicodeError) as exc:
        # Path-free like the ledger-read sibling below (1uzwh idiom): the
        # permission cause rendered the absolute path and the decode cause
        # named no file at all (1v1de).
        authority_errors = (_unreadable_wave_record_error(wave_md, exc),)
        return ReviewEvidenceValidation(
            None, (), authority_errors, authority_errors=authority_errors
        )
    source, source_errors = parse_review_evidence_source(text)
    if source != REVIEW_EVIDENCE_SOURCE:
        errors = list(source_errors)
        if source is None and not errors:
            errors.append(
                f"wave header must declare `{REVIEW_EVIDENCE_SOURCE_DECLARATION}`"
            )
        legacy_marker, legacy_marker_errors = _marker_version(text)
        if legacy_marker is not None or legacy_marker_errors:
            # Retired 1.13-era inline-authority wave: fail closed with the
            # manual migration path. The inline reader was deleted (wave
            # 1to78); this wave never silently reclassifies as legacy prose.
            errors.append(
                "legacy inline review-evidence wave is no longer readable; "
                "migrate manually: move each record line from the fenced "
                "`jsonl` block into a sibling `events.jsonl` ledger (one JSON "
                "object per line, LF-terminated), replace the "
                "`review-evidence-protocol:` header line with "
                f"`{REVIEW_EVIDENCE_SOURCE_DECLARATION}`, and regenerate the "
                "Finding Synthesis projection by replaying the last typed "
                "review event"
            )
        authority_errors = tuple(errors)
        return ReviewEvidenceValidation(
            None, (), authority_errors, authority_errors=authority_errors
        )
    projection_errors: list[str] = []
    marker, marker_errors = _marker_version(text)
    projection_errors.extend(marker_errors)
    if marker is not None:
        projection_errors.append(
            f"external review evidence {_vocab.tier_noun('container')} must not retain review-evidence-protocol"
        )
    section_matches = list(_SECTION_RE.finditer(change_doc_checklist.comment_visible_text(text)))
    if len(section_matches) != 1:
        projection_errors.append(
            f"external {_vocab.tier_noun('container')} must contain exactly one `## Finding Synthesis` projection"
        )
    else:
        body = text[section_matches[0].start("body"):section_matches[0].end("body")]
        if body.count(FINDING_SYNTHESIS_MARKER_BEGIN) != 1 or body.count(
            FINDING_SYNTHESIS_MARKER_END
        ) != 1:
            projection_errors.append(
                "Finding Synthesis projection must contain exactly one canonical owned marker pair"
            )
        if _JSONL_FENCE_RE.search(body):
            projection_errors.append(
                "external Finding Synthesis projection must not embed a jsonl authority"
            )
    records, parse_errors = read_review_event_ledger(wave_md)
    authority_errors = [*source_errors, *parse_errors]
    authority_errors.extend(
        validate_review_evidence_records(records, closure=closure, closed=closed)
    )
    errors = (*authority_errors, *projection_errors)
    return ReviewEvidenceValidation(
        PROTOCOL_VERSION,
        records,
        tuple(errors),
        authority_errors=tuple(authority_errors),
        projection_errors=tuple(projection_errors),
    )


__all__ = [
    "EVENTS_FILENAME",
    "EVENT_IDENTITY_FIELD",
    "FINDING_SYNTHESIS_MARKER_BEGIN",
    "FINDING_SYNTHESIS_MARKER_END",
    "FULL_COUNCIL_TRIGGERS",
    "PROJECT_STATE_PUBLICATION_LOCK_REL",
    "PROTOCOL_VERSION",
    "ProjectPublicationUnavailable",
    "publication_unavailable_detail",
    "REQUEST_DIGEST_FIELD",
    "REVIEW_STATUS_MARKER_BEGIN",
    "REVIEW_STATUS_MARKER_END",
    "SEVERITY_ORDER",
    "REVIEW_EVIDENCE_SOURCE",
    "REVIEW_EVIDENCE_SOURCE_DECLARATION",
    "ReviewAuthority",
    "ReviewEvidenceValidation",
    "ATTESTED_BY_MAX_LENGTH",
    "attested_by_problem",
    "build_compact_review_event",
    "combined_review_evidence",
    "build_identified_review_event",
    "canonicalize_finding_synthesis_markers",
    "canonical_review_event_bytes",
    "canonical_review_events_bytes",
    "current_synthesis_heads",
    "derive_review_event_identity",
    "derive_action_required",
    "normalize_attested_by",
    "derive_blocking",
    "derive_disposition",
    "predates_security_rule",
    "security_candidate_state",
    "security_factor_unsettled",
    "unsettled_security_factors",
    "CRITERION_STATUS_LINE_PREFIX",
    "CRITERION_STATUS_SIGNOFF_KEYS",
    "criterion_note_hash",
    "criterion_status_changes",
    "criterion_status_map",
    "derive_review_depth",
    "empty_external_finding_synthesis_section",
    "format_criterion_status_line",
    "parse_criterion_status_line",
    "is_canonical_wave_events_path",
    "is_id_shaped_wave_dir_name",
    "lane_has_signoff_in_evidence",
    "normalize_review_event_request",
    "parse_review_event_bytes",
    "closed_legacy_inline_record",
    "parse_review_evidence_source",
    "prepare_review_evidence",
    "project_state_publication_lock",
    "prose_max_severity",
    "read_review_event_ledger",
    "resolve_review_authority",
    "review_evidence_has_any_signoff_line",
    "render_review_evidence_projection",
    "render_review_status_projection",
    "review_event_path",
    "review_event_request_digest",
    "review_evidence_human_table",
    "review_evidence_summary",
    "review_evidence_summary_line",
    "review_status_human_table",
    "required_review_status_keys",
    "review_status_rows",
    "review_status_signoff_keys",
    "validate_external_review_evidence",
    "validate_review_evidence_records",
    "delivery_approval_admissions",
    "delivery_section_change_advisories",
    "receipt_change_ids",
    "wave_record_closed",
    "wave_status_match",
]
