"""Memory response handlers; lifecycle compositions remain in server_impl."""
from __future__ import annotations

from wave_lint_lib.constants import OPEN_CONTAINER_STATUSES

import contextlib
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Iterable, Optional

from lifecycle_gate_support import _diagnostic
from lifecycle_lock import path_free_exception_text
from review_evidence import read_review_event_ledger


def _rollback_member_present(path: Path) -> bool:
    """Whether a consolidation-rollback member exists (``Path.exists`` reading).

    ``os.stat`` rather than ``Path.exists``, which reads any ``OSError`` as
    absent from Python 3.14 (wave 1zrak) and let the rollback report itself
    complete while a member it could not inspect remained. Only not-found and
    ``NotADirectoryError`` mean absent; every other ``OSError`` propagates to
    the rollback-incomplete report.
    """
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


# ---------------------------------------------------------------------------
# Agent memory tools (wave 1ro44 / 1p8gy): add / search / brief / reconcile
# ---------------------------------------------------------------------------
#
# The record FILES under docs/agents/memory/ are the source of truth (few,
# small, live); the semantic index is an optional retrieval assist and its
# absence has explicit lexical recovery. Decay is a ranking view, never a mutation.

# Advisory caps (1p8gy Req 6: named constants, response bloat is a hot-path
# concern). A briefing is a nudge, not a document — five entries is what an
# agent actually reads before acting.
MEMORY_BRIEF_CAP = 5
MEMORY_SEARCH_CAP = 20
# Change 244fh: queryless audit order for the memory review.
MEMORY_ORDER_LEAST_RECENTLY_REVIEWED = "least_recently_reviewed"
MEMORY_SEARCH_ORDERS = (MEMORY_ORDER_LEAST_RECENTLY_REVIEWED,)
MEMORY_QUERY_CHECK_CAP = 5
MEMORY_QUERY_MIN_LOGIT = -4.0
MEMORY_PROPOSE_CAP = 20
MEMORY_CONSOLIDATE_GROUP_CAP = 10
MEMORY_CONSOLIDATE_MEMBER_CAP = 5
MEMORY_SUMMARY_EXCERPT_CHARS = 280
MEMORY_BRIEF_CONTEXTS = (
    "session_start", "pre_implementation", "review", "close", "setup", "file_edit",
)


def _memory_mod():
    import wf_server.server_impl as server_impl
    return server_impl._load_script("memory_records")


def _memory_fence(root: Path) -> Optional[str]:
    """Register a WRITER-OWNED fence token BEFORE a record filesystem mutation.
    Returns the token on success; None means the caller must REFUSE the mutation
    (an unfenced write could leave another process serving stale). The token
    must be passed to ``_memory_finalize`` so this writer clears ONLY its own
    fence (a concurrent writer's fence must survive)."""
    import wf_server.server_impl as server_impl
    try:
        tok = server_impl._load_script("index_state_store").memory_fence(
            root / ".wavefoundry" / "index"
        )
        return tok if isinstance(tok, str) and tok else None
    except Exception:
        return None


def _memory_finalize(root: Path, token: Optional[str] = None) -> None:
    """Remove THIS writer's fence token + advance the generation after a
    mutation, and evict the local cache. Best-effort: if the durable finalize
    fails, the token remains so every process keeps bypassing the cache (no
    stale serve) until the next successful mutation or the TTL self-heals it."""
    import wf_server.server_impl as server_impl
    _MEMORY_RECORDS_CACHE.pop(str(root), None)
    try:
        server_impl._load_script("index_state_store").memory_finalize(
            root / ".wavefoundry" / "index", token
        )
    except Exception:
        pass


# Exact lifecycle-id token (v2 scheme): 5-char base36, digit-led, at least one
# letter, bounded by non-alphanumerics so `1abcd` is never found inside
# `1abcde` (delivery-review prefix-collision finding). Mirrors the derivation
# grammar in index_state_store.WAVE_ID_TOKEN.
_LIFECYCLE_ID_TOKEN_RE = re.compile(r"(?<![a-z0-9])(?=[0-9]*[a-z])[0-9][a-z0-9]{4}(?![a-z0-9])")


def _lifecycle_id_tokens(text: str) -> set[str]:
    return set(_LIFECYCLE_ID_TOKEN_RE.findall(str(text).lower()))


# Hot-path caches (delivery-review perf finding): memory advisories fire on
# code_read/code_impact/code_callhierarchy, so re-reading every record file and
# re-decompressing the cluster artifact per call is the wrong cost. Both caches
# are keyed on a cheap on-disk signature and invalidate the instant the backing
# state changes (a memory write bumps the dir signature; a graph rebuild bumps
# the artifact stat). Bounded: one dict entry per repo root.
_MEMORY_RECORDS_CACHE: dict[str, tuple[Any, list[dict[str, Any]]]] = {}
_MEMORY_BETWEENNESS_CACHE: dict[str, tuple[Any, dict[str, float]]] = {}


_MEMORY_KEY_BYPASS = "__bypass__"


def _memory_cache_key(root: Path):
    """Bounded cache key from the durable memory seqlock — NO per-call tree
    walk. One of:
    - ``None`` — the memory root is absent/uncontained (reads → []);
    - ``_MEMORY_KEY_BYPASS`` — the durable state is UNREADABLE or DIRTY (a
      mutation is in flight, or a finalize failed leaving dirty set); the cache
      is bypassed (always reload fresh) so no process serves stale;
    - ``(epoch, generation, dir_mtime_ns)`` — the normal key. The random epoch
      defeats the delete/recreate ABA; the monotonic generation advances on
      every mutation/invalidate across processes; the dir mtime additionally
      catches add/delete/rename.
    """
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    mem_dir = mem.canonical_memory_root(root)
    if mem_dir is None or not mem_dir.is_dir():
        return None
    try:
        dir_mtime = int(mem_dir.stat().st_mtime_ns)
    except OSError:
        return None
    state = server_impl._load_script("index_state_store").read_memory_state(
        root / ".wavefoundry" / "index"
    )
    if state is None or state.get("dirty"):
        return _MEMORY_KEY_BYPASS
    return (str(state.get("epoch", "")), int(state.get("generation", 0)), dir_mtime)


def _memory_records_cached(root: Path, statuses: Optional[Iterable[str]]) -> list[dict[str, Any]]:
    """All parseable records for ``root``, cached on the bounded key.

    Caches the FULL (all-status) set and filters by status in memory. A key
    change reloads; an unreadable generation BYPASSES the cache (fresh load,
    no store); an absent/uncontained dir → [].
    """
    key_sig = _memory_cache_key(root)
    if key_sig is None:
        return []
    load = _memory_mod().load_memory_records

    def _filter(records):
        if statuses is None:
            return list(records)
        wanted = set(statuses)
        return [r for r in records if r["status"] in wanted]

    if key_sig == _MEMORY_KEY_BYPASS:
        return _filter(load(root))  # durable state unavailable — never cache
    key = str(root)
    cached = _MEMORY_RECORDS_CACHE.get(key)
    if cached and cached[0] == key_sig:
        records = cached[1]
    else:
        records = load(root)  # all statuses
        _MEMORY_RECORDS_CACHE[key] = (key_sig, records)
    return _filter(records)


def _memory_betweenness_by_file(root: Path) -> dict[str, float]:
    """Max persisted betweenness per file from the published communities (top-200).

    Wave 1xny6: read from the community rows through the generation-bound
    snapshot. The per-call cache key is the snapshot's community content
    fingerprint, which replaces the retired artifact's ``(mtime_ns, size)`` —
    the same invalidation intent, keyed on content that actually identifies the
    ranking rather than on a file that no longer exists. Graceful absence: {}
    when no communities are published — ranking falls back to decayed
    confidence alone (AC-12 degrade path).
    """
    import wf_server.server_impl as server_impl
    try:
        gs = server_impl._graph_snapshot_module()
        snapshot = gs.acquire(root, "project")
    except Exception:
        return {}
    if not snapshot.clusters_present:
        return {}
    art_sig = (snapshot.community_fingerprint, snapshot.community_content_generation)
    key = str(root)
    cached = _MEMORY_BETWEENNESS_CACHE.get(key)
    if cached and cached[0] == art_sig:
        return cached[1]
    try:
        scores: dict[str, float] = {}
        for entry in ((snapshot.clusters or {}).get("betweenness") or {}).get("ranking") or []:
            node_id = str(entry.get("node_id") or "")
            file_part = node_id.split("::", 1)[0]
            score = float(entry.get("score") or 0.0)
            if file_part and score > scores.get(file_part, 0.0):
                scores[file_part] = score
        _MEMORY_BETWEENNESS_CACHE[key] = (art_sig, scores)
        return scores
    except Exception:
        return {}


def _memory_view(record: dict[str, Any], decay: dict[str, Any]) -> dict[str, Any]:
    summary = str(record.get("summary") or "")
    view = {
        "memory_id": record["memory_id"],
        "title": record.get("title"),
        "kind": record["kind"],
        "status": record["status"],
        "confidence": record.get("confidence"),
        "effective_confidence": round(float(decay.get("effective_confidence") or 0.0), 3),
        "decay_basis": decay.get("decay_basis"),
        "summary": summary[:MEMORY_SUMMARY_EXCERPT_CHARS],
        "target_refs": record.get("target_refs") or [],
        "evidence_refs": record.get("evidence_refs") or [],
        "path": str(Path(record["path"]).as_posix()) if record.get("path") else None,
        "created_at": record.get("created_at"),
        "updated_at": record.get("updated_at"),
    }
    for key in (
        "source_event", "validation", "validated_by", "action_delta",
        "validation_rationale", "evidence_verified",
        "current_target_verified", "canonical_overlap", "record_type",
        "archived_at", "archive_reason", "archive_path", "pointer_to",
        "pending_archive",
    ):
        if record.get(key) is not None:
            view[key] = record[key]
    if record.get("superseded_by"):
        view["superseded_by"] = record["superseded_by"]
    if record.get("keywords"):
        view["keywords"] = record["keywords"]
    if decay.get("needs_reverification"):
        view["needs_reverification"] = True
    if "revalidation_reasons" in decay:
        # Change 246to: the derived flag's reasons, in their fixed order.
        view["revalidation_reasons"] = list(decay["revalidation_reasons"])
    return view


def _memory_ranked(
    root: Path,
    records: list[dict[str, Any]],
    *,
    relevance_rank_by_id: Optional[dict[str, int]] = None,
    commit_times_override: Optional[dict[str, list[int]]] = None,
    availability: Optional[dict[str, bool]] = None,
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Policy-partitioned freshness/relevance ordering.

    Exact-target handling (at caller filters/promotion), base confidence,
    surfaced status, and kind family remain policy boundaries. Adaptive
    effective confidence and optional semantic relevance order only inside
    them; persisted betweenness is the final scored tie-break before memory id.
    Returns ``[(record, decay)]`` best-first.

    Freshness is read ONCE for the whole batch (delivery-review perf finding):
    all file targets across the records are collected and their windowed
    commit timestamps fetched in a single store query, then per-record churn
    is computed in memory — no per-target store open, no per-call cluster
    decompress (betweenness is cached).

    Change 246to: every record's targets are resolved against one lazy
    ``memory_ref_tree`` per batch (it walks only when a bare-name ref first
    needs it), and commit times are fetched and filtered
    by each target's canonical path (the ref when ``resolved``, its
    ``resolved_path`` when ``suffix_only``), so a bare-name target churns
    like its full path. The decay dicts carry the revalidation flag.

    Change 24but: when the caller passes an ``availability`` dict, its
    ``churn_available`` key is set to False when the commit-time read could
    not use the index store (absent, unopenable, unexpected schema, or the
    read raised), so a zero churn count is never read as clean. With no file
    target, or with ``commit_times_override``, nothing is read from the store
    and churn counts as available. The return value is the same either way.
    """
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    index_dir = root / ".wavefoundry" / "index"
    betweenness = _memory_betweenness_by_file(root)

    resolutions: dict[int, dict[str, Any]] = {}
    file_targets: set[str] = set()
    if records:
        ref_tree = mem.lazy_memory_ref_tree(root)
        for record in records:
            resolution = mem.resolve_memory_refs(
                root, targets=record.get("target_refs") or [], tree=ref_tree)
            resolutions[id(record)] = resolution
            file_targets.update(mem.revalidation_state(resolution)["canonical_paths"])
    commit_times: dict[str, list[int]] = {}
    churn_available = True
    if commit_times_override is not None:
        # Wave 1tis8: an evaluation caller freezes a commit-history snapshot so
        # its scoring is deterministic. It passes that snapshot in EXPLICITLY —
        # it must never rebind the shared `index_state_store.file_commit_times`
        # global, because this server is long-lived and concurrent: overlapping
        # calls restore out of order and leave a frozen subset installed for
        # every later reader.
        commit_times = {
            path: list(times)
            for path, times in commit_times_override.items()
            if path in file_targets
        }
    elif file_targets:
        try:
            commit_times, churn_available = server_impl._load_script(
                "index_state_store").file_commit_times_read(index_dir, file_targets)
        except Exception:
            commit_times, churn_available = {}, False
    if availability is not None:
        availability["churn_available"] = churn_available

    def _churn_provider(path: str, since_ts: Optional[int]) -> int:
        times = commit_times.get(path)
        if not times:
            return 0
        if since_ts is None:
            return len(times)
        return sum(1 for t in times if t > since_ts)

    def _centrality(record: dict[str, Any]) -> float:
        best = 0.0
        for ref in record.get("target_refs") or []:
            if ref.startswith(("symbol:", "community:")):
                continue
            best = max(best, betweenness.get(ref, 0.0))
        return best

    relevance_ranks = relevance_rank_by_id or {}
    missing_relevance_rank = max(relevance_ranks.values(), default=0) + 1
    scored = []
    for record in records:
        decay = mem.apply_decay(
            record,
            index_dir=index_dir,
            churn_provider=_churn_provider,
            commit_times_by_path=commit_times,
            resolution=resolutions.get(id(record)),
        )
        scored.append((record, decay, _centrality(record)))
    scored.sort(
        key=lambda item: mem.memory_policy_sort_key(
            item[0],
            item[1],
            relevance_rank=relevance_ranks.get(
                item[0]["memory_id"], missing_relevance_rank
            ) if relevance_ranks else 0,
            centrality=item[2],
        )
    )
    return [(record, decay) for record, decay, _c in scored]


def _single_decay(root: Path, record: Optional[dict[str, Any]]) -> dict[str, Any]:
    """One record's decay and revalidation flag, through the batch ranker so
    churn reads canonical paths (change 246to)."""
    if not record:
        return {}
    return _memory_ranked(root, [record])[0][1]


# Per-tool advisory cap on hot read tools (1p8gy Req 6): a nudge in a
# response an agent is reading for OTHER content — three entries max.
MEMORY_ADVISORY_CAP = 3


def _memory_advisories_for_path(root: Path, path: str, symbol: str = "") -> list[dict[str, Any]]:
    """Capped active-memory advisories for a file/symbol (1p8gy AC-5).

    Graceful absence everywhere: no memory directory, no matches, or any
    failure → [] and the host tool's response is unchanged. The empty-match
    short-circuit keeps the hot read tools at directory-scan cost; ranking
    (decay + centrality) runs only when something matched.
    """
    try:
        mem = _memory_mod()
        records = _memory_records_cached(root, mem.DEFAULT_SURFACED_STATUSES)
        if not records:
            return []
        matched = [r for r in records if mem.match_targets(r, path=path, symbol=symbol)]
        if not matched:
            return []
        ranked = _memory_ranked(root, matched)
        surfaced = ranked[:MEMORY_ADVISORY_CAP]
        _credit_exploration_avoided_surface(root, surfaced, [path], mem)
        return [_memory_view(r, d) for r, d in surfaced]
    except Exception:
        return []


def _memory_advisories_for_wave(root: Path, wave: dict[str, Any]) -> list[dict[str, Any]]:
    """Capped advisories relevant to a wave (1p8gy AC-6): records whose
    evidence/target refs mention the wave id or an admitted change id, plus
    any fragile_file advisory flagged needs-reverification. Graceful absence.
    """
    try:
        mem = _memory_mod()
        records = _memory_records_cached(root, mem.DEFAULT_SURFACED_STATUSES)
        if not records:
            return []
        # Exact lifecycle-id token matching (delivery-review finding): collect
        # the wave/change id TOKENS and match refs by whole-token equality, so
        # a memory that references `1abcde` never attaches to wave `1abcd` (the
        # old `ident in ref` substring test did). `_lifecycle_id_tokens` finds
        # 5-char digit-led base36 tokens bounded by non-alphanumerics.
        wave_tokens: set[str] = set()
        wave_id = str(wave.get("wave_id") or wave.get("id") or "")
        if wave_id:
            wave_tokens |= _lifecycle_id_tokens(wave_id)
        for change in wave.get("changes") or []:
            cid = str(change.get("id") or change) if not isinstance(change, str) else change
            if cid:
                wave_tokens |= _lifecycle_id_tokens(cid)
        if not wave_tokens:
            return []

        def _mentions_wave(record: dict[str, Any]) -> bool:
            refs = (record.get("evidence_refs") or []) + (record.get("target_refs") or [])
            return any(_lifecycle_id_tokens(ref) & wave_tokens for ref in refs)

        matched = [r for r in records if _mentions_wave(r)]
        ranked = _memory_ranked(root, matched)
        views = [_memory_view(r, d) for r, d in ranked[:MEMORY_ADVISORY_CAP]]
        # Standing fragile-file warnings that need re-verification surface at
        # lifecycle checkpoints even without a wave-id link.
        if len(views) < MEMORY_ADVISORY_CAP:
            seen = {v["memory_id"] for v in views}
            fragile = [r for r in records
                       if r["kind"] == "fragile_file" and r["memory_id"] not in seen]
            for record, decay in _memory_ranked(root, fragile):
                if decay.get("needs_reverification") and len(views) < MEMORY_ADVISORY_CAP:
                    views.append(_memory_view(record, decay))
        surfaced_matched = [
            pair for pair in ranked[:MEMORY_ADVISORY_CAP]
            if pair[0]["memory_id"] in {view["memory_id"] for view in views}
        ]
        _credit_exploration_avoided_surface(
            root, surfaced_matched, sorted(wave_tokens), mem, evidence_match=True
        )
        return views
    except Exception:
        return []


def _credit_exploration_avoided_surface(
    root: Path,
    surfaced_pairs: list,
    target_list: list,
    mem: Any,
    *,
    evidence_match: bool = False,
) -> None:
    """Fail-isolated 1svuk credit for advisories surfaced by memory_brief.

    Telemetry-only: resolves the current OPEN wave and accrues the SEPARATE,
    labeled estimated-exploration-avoided metric grounded in each surfaced
    record's measured ``source_exploration_cost`` (discounted by a bounded
    attribution). Never raises, never changes the advisory output, and never
    touches the measured Context Efficiency total.
    """
    import wf_server.server_impl as server_impl
    try:
        # Attribute to the OPEN (active/implementing) wave specifically — not
        # `current_wave`, which returns the first open wave in lifecycle order
        # and can surface a readied (planned) wave that sorts ahead of the
        # implementing one (they coexist under the single-OPEN rule).
        wave = next(
            (w for w in server_impl.list_waves(root) if w.get("status") in OPEN_CONTAINER_STATUSES),
            None,
        )
        if not wave:
            return
        wave_id = str(wave.get("wave_id") or wave.get("id") or "").strip()
        if not wave_id:
            return
        ea = server_impl._load_script("exploration_avoided")
        items = []
        for record, _decay in surfaced_pairs:
            if evidence_match:
                refs = (
                    list(record.get("evidence_refs") or [])
                    + list(record.get("target_refs") or [])
                )
                matched = bool(target_list) and any(
                    target in _lifecycle_id_tokens(ref)
                    for target in target_list for ref in refs
                )
            else:
                matched = bool(target_list) and any(
                    mem.match_targets(record, path=t) for t in target_list
                )
            if not matched:
                continue
            origin_tokens: set[str] = set()
            for ref in record.get("evidence_refs") or []:
                origin_tokens |= _lifecycle_id_tokens(str(ref))
            items.append({
                "memory_id": record.get("memory_id"),
                "source_origin": (
                    sorted(origin_tokens)[0]
                    if origin_tokens else record.get("memory_id")
                ),
                "source_exploration_cost": record.get("source_exploration_cost"),
                "match_confidence": 1.0,
            })
        context_key = json.dumps(
            sorted({str(target) for target in target_list}),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        ea.credit_surface(
            root, wave_id, items, cited=False, context_key=context_key
        )
    except Exception:
        return


# ---------------------------------------------------------------------------
# Admission floor (change 249aq). Every write path refuses in this order:
# the content check over every caller field (refs included), then ref
# resolution of the record that would be admitted, then the anchor check of a
# rewrite or supersession. A refusal at one step never runs the next, so a
# diagnostic that names a ref never names one that failed the content check.
# ---------------------------------------------------------------------------


def _content_problem(reasons: dict[str, list[str]]) -> str:
    """A refusal sentence naming fields and reason codes, never the text."""
    parts = [f"{field} ({', '.join(codes)})" for field, codes in reasons.items()]
    return (
        "content matched a forbidden memory pattern in " + "; ".join(parts)
        + "; forbidden by the memory schema, and the offending text is not echoed back"
    )


def _content_reason_codes(reasons: dict[str, list[str]]) -> list[str]:
    return sorted({code for codes in reasons.values() for code in codes})


def _rationale_inputs_refusal(
    action_delta: str, validation_rationale: str, recovery_tool: str,
) -> tuple[str, str, Optional[dict[str, Any]]]:
    """Strip and check the optional public rationale lines (change 24bij).

    Only the public ``memory_add`` and ``memory_consolidate(create)`` entry
    points call this, before the project-state lock. The private
    ``_action_delta``/``_validation_rationale`` path that ``memory_validate``
    reaches is deliberately left unchecked here, so its own rules stay the
    only rules on that path. Returns the stripped values and, when a value is
    refused, the ``invalid_memory_record`` error response (nothing written).
    """
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    values = {
        "action_delta": str(action_delta or "").strip(),
        "validation_rationale": str(validation_rationale or "").strip(),
    }
    refused = [label for label, value in values.items() if not mem.memory_single_line(value)]
    problems = [f"{label} must be a single line" for label in refused]
    limit = mem.MEMORY_RATIONALE_MAX_CHARS
    over_limit = [label for label, value in values.items() if len(value) > limit]
    content_reasons = mem.forbidden_content_reasons(
        {label: [value] for label, value in values.items() if value})
    if content_reasons:
        problems.append(_content_problem(content_reasons))
    problems.extend(f"{label} exceeds {limit} characters" for label in over_limit)
    if not problems:
        return values["action_delta"], values["validation_rationale"], None
    field = (refused or list(content_reasons) or over_limit)[0]
    hint = f"<at most {limit} characters>" if not refused and not content_reasons else "<one line>"
    return "", "", server_impl._response(
        "error",
        {"written": False, "problems": problems,
         **({"content_reasons": content_reasons,
             "rejected_reasons": _content_reason_codes(content_reasons)}
            if content_reasons else {})},
        diagnostics=[_diagnostic(
            "invalid_memory_record", "; ".join(problems),
            recovery_tools=[recovery_tool],
            recovery_usage=f"{recovery_tool}(..., {field}='{hint}')",
        )],
        next_tools=[recovery_tool],
        usage="",
    )


def _ref_unresolved_response(blocking: list[dict[str, Any]], data: dict[str, Any],
                             recovery_tool: str) -> dict[str, Any]:
    """The ``memory_ref_unresolved`` refusal naming each blocking ref and state."""
    import wf_server.server_impl as server_impl
    named = []
    for entry in blocking:
        text = f"{entry['role']} {entry['ref']!r} is {entry['state']}"
        if entry["state"] == "suffix_only" and entry.get("resolved_path"):
            text += f" (use {entry['resolved_path']})"
        named.append(text)
    view = [
        {key: entry[key] for key in ("ref", "role", "form", "state", "resolved_path") if key in entry}
        for entry in blocking
    ]
    return server_impl._response(
        "error", {**data, "unresolved_refs": view},
        diagnostics=[_diagnostic(
            "memory_ref_unresolved",
            "Refused: every target and checkable evidence ref must resolve in the "
            "current working tree; " + "; ".join(named) + ". Nothing was written.",
            recovery_tools=[recovery_tool],
            recovery_usage="name each file by its full repo-relative path, or drop the ref")],
        next_tools=[recovery_tool], usage="")


def _persisted_refs(mem: Any, values: Iterable[str]) -> list[str]:
    """The refs a rendered record will carry: a value that starts with a
    backtick is written as given, so only its backticked spans are refs."""
    out: list[str] = []
    for value in values:
        text = str(value)
        if text.lstrip().startswith("`"):
            out.extend(mem._BACKTICK_RE.findall(text))
        else:
            out.append(text)
    return out


def _unterminated_refs(mem: Any, role: str, values: Iterable[str]) -> list[dict[str, Any]]:
    """Blocking entries for values with an unbalanced backtick, or backtick-led
    values with no closed span. Their unclosed text would be written but never
    read back as a ref, so it is refused as ``unresolved`` under its own text."""
    out: list[dict[str, Any]] = []
    for value in values:
        text = str(value)
        # An odd backtick count leaves a dangling tail the reader never sees.
        if text.count("`") % 2 or (
                text.lstrip().startswith("`") and not mem._BACKTICK_RE.findall(text)):
            out.append({"ref": text.strip().strip("`").strip(), "role": role,
                        "form": "other", "state": "unresolved"})
    return out


_WITHHELD_VIEW_KEYS = {
    "record_title": "title", "record_summary": "summary",
    "record_evidence": "evidence_refs", "record_targets": "target_refs",
    # Change 24885: the remaining stored fields a record view repeats.
    "record_action_delta": "action_delta",
    "record_validation_rationale": "validation_rationale",
    "record_source_event": "source_event",
    "record_memory_id": "memory_id", "record_path": "path",
}
# Change 24885: stored fields whose match refuses rewrite as well as promote
# and retain; rewrite replaces title, summary and refs with checked values.
_REWRITE_REFUSING_FIELDS = (
    "record_action_delta", "record_validation_rationale", "record_source_event",
)


def _stored_record_reasons(mem: Any, root: Path, record: Optional[dict[str, Any]]
                           ) -> dict[str, list[str]]:
    """Content reasons per stored field of a record or record view.

    Change 249aq checked title, summary and refs; change 24885 adds
    ``action_delta``, ``validation_rationale``, ``source_event`` (checked as
    the record lint checks its rendered line, so a generated decision-log
    event's hash separator stays exempt), ``memory_id`` and the path, which a
    hand-edited file can name differently from its id.
    """
    import wave_lint_lib.wave_validators as wave_validators
    if not record:
        return {}
    path_text = ""
    if record.get("path"):
        path = Path(str(record["path"]))
        try:
            path_text = path.resolve().relative_to(Path(root).resolve()).as_posix()
        except (OSError, ValueError):
            path_text = path.as_posix() if not path.is_absolute() else path.name
    reasons = mem.forbidden_content_reasons({
        "record_title": [record.get("title") or ""],
        "record_summary": [record.get("summary") or ""],
        "record_evidence": list(record.get("evidence_refs") or []),
        "record_targets": list(record.get("target_refs") or []),
        "record_action_delta": [record.get("action_delta") or ""],
        "record_validation_rationale": [record.get("validation_rationale") or ""],
        "record_memory_id": [record.get("memory_id") or ""],
        "record_path": [path_text],
    })
    source_event = record.get("source_event")
    if source_event:
        # The same f-string memory_records.render_memory_record writes.
        codes = wave_validators._memory_forbidden_match(f"Source event: `{source_event}`")
        if codes:
            reasons["record_source_event"] = sorted(codes)
    return reasons


def _withheld_id(memory_id: str, reasons: dict[str, list[str]]) -> str:
    """``memory_id``, or its withheld form when the stored id matched."""
    codes = reasons.get("record_memory_id")
    return f"[withheld: {', '.join(codes)}]" if codes else memory_id


def _withhold_view(view: Optional[dict[str, Any]],
                   reasons: dict[str, list[str]]) -> Optional[dict[str, Any]]:
    """A record view with each stored field that failed the content check
    withheld, so no response echoes stored forbidden text (change 249aq)."""
    if not view or not reasons:
        return view
    out = dict(view)
    for field, codes in reasons.items():
        key = _WITHHELD_VIEW_KEYS.get(field)
        if key in ("evidence_refs", "target_refs"):
            out[key] = []
        elif key:
            out[key] = f"[withheld: {', '.join(codes)}]"
    out["withheld_reasons"] = _content_reason_codes(reasons)
    return out


def _untrusted_diagnostic(untrusted: list[str]) -> dict[str, Any]:
    return _diagnostic(
        "memory_untrusted_evidence",
        "Evidence comes from text this repository's reviewers did not write (a URL, "
        "a dependency tree or a scratch or cache path): " + ", ".join(repr(r) for r in untrusted)
        + ". Confirm the lesson against a source in the repository before relying on it.",
        recovery_tools=["code_read"], recovery_usage="")


def _anchor_refusal(mem: Any, root: Path, original_targets: list[str], new_refs: dict[str, Any],
                    retarget_reason: str, tree: Any, data: dict[str, Any],
                    recovery_tool: str) -> Optional[dict[str, Any]]:
    """Refusal when a rewrite or supersession drops its concrete anchor.

    An original target still resolves when its state is ``resolved`` or
    ``suffix_only``; targets compare by resolved path (a ``symbol:`` target by
    its text). When none still resolves, a ``retarget_reason`` is required.
    """
    import wf_server.server_impl as server_impl

    def _anchors(entries: list[dict[str, Any]]) -> set[str]:
        out: set[str] = set()
        for entry in entries:
            if entry["role"] != "target" or entry["state"] not in ("resolved", "suffix_only"):
                continue
            out.add(entry.get("resolved_path") or entry["ref"])
        return out

    original_entries = mem.resolve_memory_refs(root, targets=original_targets, tree=tree)["refs"]
    original = _anchors(original_entries)
    new = _anchors(new_refs["refs"])
    if original:
        if original & new:
            return None
        # Change 24885: an anchor whose stored ref matched the content check
        # is left out of the response; the refusal itself is unchanged.
        withheld = {
            entry.get("resolved_path") or entry["ref"] for entry in original_entries
            if mem.forbidden_content_reasons({
                "ref": [entry["ref"], entry.get("resolved_path") or ""]})
        }
        shown = sorted(original - withheld)
        hidden = len(original & withheld)
        listed = ", ".join(shown)
        if hidden:
            listed += ("; " if listed else "") + (
                f"{hidden} more withheld because the stored ref matched a forbidden pattern")
        return server_impl._response(
            "error", {**data, "original_anchors": shown,
                      **({"withheld_anchor_count": hidden} if hidden else {})},
            diagnostics=[_diagnostic(
                "memory_rewrite_anchor_dropped",
                "Refused: the new targets must keep at least one original target that "
                "still resolves (" + listed + "). Nothing changed.",
                recovery_tools=[recovery_tool],
                recovery_usage="include a still-resolving original target in the new targets")],
            next_tools=[recovery_tool], usage="")
    if str(retarget_reason or "").strip():
        return None
    return server_impl._response(
        "error", data,
        diagnostics=[_diagnostic(
            "memory_retarget_reason_required",
            "Refused: no original target still resolves, so the new targets need a "
            "single-line retarget_reason saying why they replace the old ones. Nothing changed.",
            recovery_tools=[recovery_tool],
            recovery_usage="pass retarget_reason='<old target> was split into <new target>'")],
        next_tools=[recovery_tool], usage="")


def memory_add_response(
    root: Path,
    kind: str,
    summary: str,
    evidence: list,
    targets: list,
    title: str = "",
    confidence: float = 0.6,
    status: str = "candidate",
    supersedes: str = "",
    memory_id: str = "",
    abort_if_duplicate: bool = False,
    retarget_reason: str = "",
    action_delta: str = "",
    validation_rationale: str = "",
) -> dict[str, Any]:
    """Validate without mutation, then serialize duplicate scan + write.

    ``action_delta`` and ``validation_rationale`` are stripped and checked
    here, before the lock, then written through the private parameters.
    """
    action_delta, validation_rationale, refusal = _rationale_inputs_refusal(
        action_delta, validation_rationale, "memory_add")
    if refusal is not None:
        return refusal
    return _memory_add_response_locked(
        root, kind, summary, evidence, targets, title=title,
        confidence=confidence, status=status, supersedes=supersedes,
        memory_id=memory_id, abort_if_duplicate=abort_if_duplicate,
        retarget_reason=retarget_reason,
        _action_delta=action_delta, _validation_rationale=validation_rationale,
    )


def _memory_add_response_locked(
    root: Path,
    kind: str,
    summary: str,
    evidence: list,
    targets: list,
    title: str = "",
    confidence: float = 0.6,
    status: str = "candidate",
    supersedes: str = "",
    memory_id: str = "",
    abort_if_duplicate: bool = False,
    _lock_held: bool = False,
    _source_event: str = "",
    _validation: str = "",
    _validated_by: str = "",
    _action_delta: str = "",
    _validation_rationale: str = "",
    _evidence_verified: Optional[bool] = None,
    _current_target_verified: Optional[bool] = None,
    _canonical_overlap: str = "",
    _defer_index_refresh: bool = False,
    _source_exploration_cost: Optional[int] = None,
    retarget_reason: str = "",
    _anchor_targets: Optional[list] = None,
) -> dict[str, Any]:
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    retarget_reason = str(retarget_reason or "")
    problems: list[str] = []
    kind = (kind or "").strip()
    status = (status or "candidate").strip()
    evidence = [str(e).strip() for e in (evidence or []) if str(e).strip()]
    targets = [str(t).strip() for t in (targets or []) if str(t).strip()]
    if kind not in mem.MEMORY_KINDS:
        problems.append(f"unknown kind {kind!r}; allowed: {', '.join(mem.MEMORY_KINDS)}")
    if status not in ("candidate", "active"):
        problems.append("new records start as 'candidate' or 'active' — other statuses are reconciliation outcomes")
    if not (summary or "").strip():
        problems.append("summary is required (the lesson, phrased as what changes the next action)")
    if not evidence:
        problems.append("evidence refs are required — memory without evidence is opinion")
    if not targets:
        problems.append("target refs are required — an advisory needs something to attach to")
    try:
        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            raise ValueError
    except (TypeError, ValueError):
        problems.append("confidence must be a number in [0.0, 1.0]")
    # Security boundary (delivery-review finding 2026-07-13): ids are path
    # components — validate caller-supplied ids and supersedes references
    # against the memory-id grammar BEFORE any filesystem access.
    for label, value in (("memory_id", memory_id), ("supersedes", supersedes)):
        if value:
            try:
                mem.validate_memory_id(value)
            except ValueError as exc:
                problems.append(f"{label}: {exc}")
    if not mem.memory_single_line(retarget_reason):
        problems.append("retarget_reason must be a single line")
    # Forbidden-content pre-write scan (1p8gy Req 8; reasons by change 249aq).
    # Scan EVERY caller-controlled field that gets persisted, refs included,
    # BEFORE any ref is resolved, and NEVER echo the rejected text: the
    # refusal names fields and reason codes only.
    content_reasons = mem.forbidden_content_reasons({
        "title": [title or ""],
        "summary": [summary or ""],
        "evidence": list(evidence),
        "targets": list(targets),
        "retarget_reason": [retarget_reason],
    })
    if content_reasons:
        problems.append(_content_problem(content_reasons))
    if problems:
        return server_impl._response(
            "error",
            {"written": False, "problems": problems,
             **({"content_reasons": content_reasons,
                 "rejected_reasons": _content_reason_codes(content_reasons)}
                if content_reasons else {})},
            diagnostics=[_diagnostic(
                "invalid_memory_record", "; ".join(problems),
                recovery_tools=["memory_add"],
                recovery_usage="memory_add(kind='fragile_file', summary=..., evidence=[...], targets=[...])",
            )],
            next_tools=["memory_add"],
            usage="",
        )
    if not _lock_held:
        with server_impl.project_state_publication_lock(root):
            return _memory_add_response_locked(
                root, kind, summary, evidence, targets, title=title,
                confidence=confidence, status=status, supersedes=supersedes,
                memory_id=memory_id, abort_if_duplicate=abort_if_duplicate,
                _lock_held=True,
                _source_event=_source_event, _validation=_validation,
                _validated_by=_validated_by, _action_delta=_action_delta,
                _validation_rationale=_validation_rationale,
                _evidence_verified=_evidence_verified,
                _current_target_verified=_current_target_verified,
                _canonical_overlap=_canonical_overlap,
                _defer_index_refresh=_defer_index_refresh,
                _source_exploration_cost=_source_exploration_cost,
                retarget_reason=retarget_reason,
                _anchor_targets=_anchor_targets,
            )
    # Change 249aq: resolve the new record's refs, then check the anchor of a
    # rewrite or supersession, before any filesystem write.
    # No tree is passed: the walk runs only when a bare-name ref needs it.
    ref_tree = None
    resolution = mem.resolve_memory_refs(
        root, evidence=_persisted_refs(mem, evidence), targets=_persisted_refs(mem, targets),
        tree=ref_tree)
    resolution["blocking"] = (_unterminated_refs(mem, "target", targets)
                              + _unterminated_refs(mem, "evidence", evidence)
                              + resolution["blocking"])
    if resolution["blocking"]:
        return _ref_unresolved_response(resolution["blocking"], {"written": False}, "memory_add")
    anchor_source = _anchor_targets
    if anchor_source is None and supersedes:
        try:
            _prior_anchor = mem.parse_memory_record(mem._contained_record_path(root, supersedes))
        except (OSError, ValueError):
            _prior_anchor = None
        if _prior_anchor:
            anchor_source = list(_prior_anchor.get("target_refs") or [])
    if anchor_source is not None:
        refusal = _anchor_refusal(mem, root, list(anchor_source), resolution, retarget_reason,
                                  ref_tree, {"written": False}, "memory_add")
        if refusal is not None:
            return refusal
    explicit = bool(memory_id)
    base_id = memory_id or mem.mint_memory_id(root, title or summary)

    # Duplicate detection (wave 1stwl) — DETECTION ONLY. Compare a pseudo-record
    # of this add against existing active/candidate records. Non-blocking by
    # default (the record is still written and a possible_duplicate advisory is
    # attached); with abort_if_duplicate the write is refused without mutating
    # anything. Detection never marks superseded/merges/deletes.
    _dup_matches = mem.find_duplicates(
        {"memory_id": memory_id or "", "kind": kind, "summary": summary,
         "evidence_refs": list(evidence), "target_refs": list(targets),
         "status": status},
        mem.load_memory_records(root, statuses=("active", "candidate")),
    )

    def _dup_phrase() -> str:
        return ", ".join(
            f"{m['memory_id']} ({'/'.join(m['signals'])})" for m in _dup_matches
        )

    if _dup_matches and abort_if_duplicate:
        return server_impl._response(
            "error", {"written": False, "duplicates": _dup_matches},
            diagnostics=[_diagnostic(
                "possible_duplicate",
                "Refused: possible duplicate of " + _dup_phrase()
                + " (abort_if_duplicate=True; nothing was written or changed).",
                recovery_tools=["memory_search", "memory_add"],
                recovery_usage="memory_add(..., abort_if_duplicate=False) to write anyway")],
            next_tools=["memory_search"], usage="",
        )

    # Wave 1tdl8: a successor record inherits the superseded record's measured
    # `source_exploration_cost` — the grounding exploration is shared by
    # construction through the explicit supersession link (this covers both
    # memory_validate rewrites and hand-authored memory_add(supersedes=...)).
    # An explicitly provided cost wins over inheritance. Inheritance never
    # stamps a record without supersession lineage, and only a POSITIVE
    # measured cost is carried (zero grounds nothing).
    _inherited_cost: Optional[int] = _source_exploration_cost
    if _inherited_cost is None and supersedes:
        try:
            _prior_record = mem.parse_memory_record(
                mem._contained_record_path(root, supersedes)
            )
            _prior_cost = (
                _prior_record.get("source_exploration_cost")
                if _prior_record
                else None
            )
            if _prior_cost is not None and int(_prior_cost) > 0:
                _inherited_cost = int(_prior_cost)
        except (OSError, ValueError):
            _inherited_cost = None

    def _render(mid: str) -> str:
        return mem.render_memory_record(
            memory_id=mid, kind=kind, summary=summary, evidence=evidence,
            targets=targets, title=title, confidence=confidence, status=status,
            supersedes=supersedes,
            source_event=_source_event, validation=_validation,
            validated_by=_validated_by, action_delta=_action_delta,
            validation_rationale=_validation_rationale,
            evidence_verified=_evidence_verified,
            current_target_verified=_current_target_verified,
            canonical_overlap=_canonical_overlap,
            source_exploration_cost=_inherited_cost,
            retarget_reason=retarget_reason.strip(),
        )

    # Fence the durable seqlock BEFORE any filesystem write (delivery-review
    # round 4): if the fence cannot be established, refuse the mutation — an
    # unfenced write could leave a second MCP process serving a stale advisory.
    # The token is writer-owned; finalize clears ONLY this token.
    _fence_token = _memory_fence(root)
    if _fence_token is None:
        return server_impl._response(
            "error", {"written": False},
            diagnostics=[_diagnostic(
                "memory_state_unwritable",
                "Cannot establish the memory-state fence (memory-state.sqlite is "
                "unwritable). Refusing the write so no process serves a stale advisory.",
                recovery_tools=["memory_add"], recovery_usage="")],
            next_tools=["memory_add"], usage="",
        )
    diagnostics: list[dict[str, Any]] = []
    if resolution["untrusted"]:
        diagnostics.append(_untrusted_diagnostic(resolution["untrusted"]))
    if _dup_matches:
        diagnostics.append(_diagnostic(
            "possible_duplicate",
            "Written as requested, but this record possibly duplicates "
            + _dup_phrase() + " — detection only; reconcile explicitly if it is "
            "a duplicate (nothing was auto-superseded or merged).",
            recovery_tools=["memory_search", "memory_reconcile"],
            recovery_usage="memory_search(target=...) to compare"))
    try:
        # Atomic creation: exclusive-create, retry only generated-id
        # collisions, surface the conflict for an explicit id. No TOCTOU.
        try:
            path, memory_id = mem.create_memory_record(root, _render, base_id, explicit=explicit)
        except ValueError as exc:
            return server_impl._response(
                "error", {"written": False},
                diagnostics=[_diagnostic("invalid_memory_record", str(exc),
                                         recovery_tools=["memory_add"],
                                         recovery_usage="memory_add(memory_id='mem-<kebab-slug>', ...)")],
                next_tools=["memory_add"], usage="",
            )
        except FileExistsError as exc:
            return server_impl._response(
                "error", {"written": False},
                diagnostics=[_diagnostic("memory_record_exists", str(exc),
                                         recovery_tools=["memory_reconcile"],
                                         recovery_usage=f"memory_reconcile(memory_id={base_id!r}, status='superseded', superseded_by=<new id>)")],
                next_tools=["memory_search"], usage="",
            )
        if supersedes:
            try:
                mem.reconcile_memory_record(root, supersedes, "superseded", superseded_by=memory_id)
            except (FileNotFoundError, ValueError) as exc:
                diagnostics.append(_diagnostic(
                    "supersedes_target_not_updated",
                    f"The new record was written but {supersedes!r} could not be marked superseded: {exc}",
                    recovery_tools=["memory_reconcile"],
                    recovery_usage=f"memory_reconcile(memory_id={supersedes!r}, status='superseded', superseded_by={memory_id!r})",
                ))
    finally:
        # Clear THIS writer's fence + advance the generation. A concurrent
        # writer's fence survives (only our token is removed).
        _memory_finalize(root, _fence_token)
    if not _defer_index_refresh:
        server_impl._trigger_background_index_refresh_for_paths(root, [path])
    record = mem.parse_memory_record(path)
    decay = _single_decay(root, record)
    return server_impl._response(
        "ok",
        {"written": True, "record": _memory_view(record, decay) if record else {"memory_id": memory_id},
         "untrusted_refs": list(resolution["untrusted"])},
        diagnostics=diagnostics,
        next_tools=["memory_search", "memory_brief"],
        usage=f"memory_search(target={targets[0]!r})",
    )


def _draft_view(d: dict[str, Any], resolution: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    view = {
        "kind": d["kind"], "title": d["title"], "summary": d["summary"],
        "evidence": list(d["evidence"]), "targets": list(d["targets"]),
        "source_event": d["source_event"],
        "source_exploration_cost": d["source_exploration_cost"],
    }
    if resolution is not None:
        # Change 249aq: the agent sees each ref's resolution before judging.
        view["resolution"] = [
            {key: entry[key] for key in ("ref", "role", "form", "state", "resolved_path") if key in entry}
            for entry in resolution["refs"]
        ]
        view["blocking_refs"] = [entry["ref"] for entry in resolution["blocking"]]
        view["untrusted_refs"] = list(resolution["untrusted"])
    return view


def _draft_content_reasons(mem: Any, d: dict[str, Any]) -> list[str]:
    """Reason codes for a draft's persisted fields (change 249aq)."""
    return _content_reason_codes(mem.forbidden_content_reasons({
        "title": [d.get("title") or ""],
        "summary": [d.get("summary") or ""],
        "evidence": list(d.get("evidence") or []),
        "targets": list(d.get("targets") or []),
    }))


def memory_propose_response(
    root: Path,
    wave_id: str = "",
    mode: str = "dry_run",
    limit: int = MEMORY_PROPOSE_CAP,
    *,
    _defer_index_refresh: bool = False,
    source_events: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Serialize create-mode duplicate scan + batch write as one operation."""
    import wf_server.server_impl as server_impl
    lock = (
        server_impl.project_state_publication_lock(root)
        if (mode or "").strip() == "create"
        else contextlib.nullcontext()
    )
    with lock:
        return _memory_propose_response_locked(
            root,
            wave_id=wave_id,
            mode=mode,
            limit=limit,
            defer_index_refresh=_defer_index_refresh,
            source_events=source_events,
        )


def _memory_propose_response_locked(
    root: Path,
    wave_id: str = "",
    mode: str = "dry_run",
    limit: int = MEMORY_PROPOSE_CAP,
    *,
    defer_index_refresh: bool = False,
    source_events: Optional[list[str]] = None,
    _historical_batch: bool = False,
) -> dict[str, Any]:
    """Draft candidate memory records from a wave's typed review evidence.

    Reads the wave's ``events.jsonl`` heads + admitted spec Decision Logs
    and drafts durable-shaped ``candidate`` records (never auto-promoted).
    ``dry_run`` (default) returns the drafts; ``create`` requires explicit
    source-event selection, skipping exact/normalized duplicates so
    re-runs are idempotent (1stwl detector). Local-only, read-then-draft.
    """
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    supply = server_impl._load_script("memory_supply")
    wave_id = (wave_id or "").strip()
    mode = (mode or "dry_run").strip()
    if mode not in ("dry_run", "create"):
        return server_impl._response(
            "error", {"valid_modes": ["dry_run", "create"]},
            diagnostics=[_diagnostic(
                "invalid_arguments", f"unknown mode {mode!r}; use 'dry_run' or 'create'",
                recovery_tools=["memory_propose"],
                recovery_usage="memory_propose(wave_id='<id>', mode='dry_run')")],
            next_tools=["memory_propose"], usage="")
    if not wave_id:
        return server_impl._response(
            "error", {"proposed": []},
            diagnostics=[_diagnostic(
                "invalid_arguments", "provide a wave_id to draft memory candidates from",
                recovery_tools=["wf_current_wave", "memory_propose"],
                recovery_usage="memory_propose(wave_id='<id>')")],
            next_tools=["wf_current_wave"], usage="")
    try:
        n = max(1, min(int(limit), MEMORY_PROPOSE_CAP))
    except (TypeError, ValueError):
        n = MEMORY_PROPOSE_CAP
    # Wave 1z8tt: memory_propose and the backfill claim flow (which calls this
    # function) are the only resolvers that fall back to the read-only archive.
    wave_dir, wave_error = supply.resolve_wave_dir(root, wave_id, include_archive=True)
    if wave_error:
        return server_impl._response(
            "error",
            {"proposed": [], "records_proposed": 0, "records_promoted": 0,
             "records_written": 0},
            diagnostics=[_diagnostic(
                wave_error,
                "Wave id is ambiguous." if wave_error == "ambiguous_wave_id"
                else "Wave was not found.",
                recovery_tools=["wf_list_waves", "memory_propose"],
                recovery_usage="wf_list_waves()")],
            next_tools=["wf_list_waves"], usage="")
    # Read the complete eligible set, then page AFTER suppressing durable
    # dispositions. Otherwise the first 20 already-validated sources would
    # permanently hide source 21+ on every subsequent run.
    omitted_sources: list[dict[str, str]] = []
    drafts = supply.draft_candidates(
        root, wave_id, limit=None,
        wave_dir=wave_dir, profile=supply.wave_profile(root, wave_dir),
        omitted_sources=omitted_sources,
    )

    # Idempotent supply (AC-5): skip a draft whose (kind, targets, normalized
    # summary) already exists (existing corpus + earlier in this run). The
    # shared wave-id evidence ref is deliberately NOT a skip reason — every
    # same-wave draft carries it — so dedup keys on normalized_content only.
    accumulated = list(mem.load_memory_records(root))
    disposition_sources = {
        str(record.get("source_event") or "")
        for record in accumulated
        if record.get("source_event")
    }
    try:
        purged_source_digests = mem.load_purged_source_event_digests(root)
    except (ValueError, OSError):
        return server_impl._response(
            "error",
            {"proposed": [], "records_proposed": 0, "records_promoted": 0,
             "records_written": 0},
            diagnostics=[_diagnostic(
                "memory_disposition_authority_unreadable",
                "Cannot read the repo-visible purged-source authority; proposal refused to avoid regenerating finalized history.",
                recovery_tools=["memory_propose"],
                recovery_usage="repair or restore .wavefoundry/memory-purge-dispositions.json, then retry",
            )],
            next_tools=["memory_propose"],
            usage="",
        )
    if source_events is not None:
        if (not isinstance(source_events, list) or len(source_events) > MEMORY_PROPOSE_CAP
                or any(not isinstance(item, str) or not item or len(item) > 2048 for item in source_events)
                or len(set(source_events)) != len(source_events)):
            return server_impl._response("error", {"records_written": 0},
                diagnostics=[_diagnostic("invalid_memory_selection", "Select a bounded list of distinct source-event IDs.", recovery_tools=["memory_propose"], recovery_usage="")], next_tools=["memory_propose"], usage="")
        change_ids = set(supply._admitted_change_ids(wave_dir, supply.wave_profile(root, wave_dir)))
        known = {d["source_event"] for d in drafts} | {
            str(record.get("source_event")) for record in accumulated
            if supply.memory_record_belongs_to_wave(record, wave_dir.name, change_ids)}
        unknown = [item for item in source_events if item not in known and not (
            mem.source_event_digest(item) in purged_source_digests and
            supply.memory_record_belongs_to_wave({"source_event": item}, wave_dir.name, change_ids))]
        if unknown:
            return server_impl._response("error", {"records_written": 0},
                diagnostics=[_diagnostic("invalid_memory_selection", "Selection contains unknown or currently ineligible sources; nothing written.", recovery_tools=["memory_propose"], recovery_usage="memory_propose(wave_id=<id>, mode='dry_run')")], next_tools=["memory_propose"], usage="")
        selected = set(source_events)
        drafts = [d for d in drafts if d["source_event"] in selected]
    elif mode == "create" and not _historical_batch:
        return server_impl._response("ok", {"records_written": 0, "proposed": [], "selection_required": True, "omitted_sources": omitted_sources},
            diagnostics=[_diagnostic("memory_selection_required", "Review future action and canonical overlap, then explicitly select source_events. No candidates created.", recovery_tools=["memory_propose"], recovery_usage="memory_propose(wave_id=<id>, mode='dry_run')")], next_tools=["memory_propose"], usage="")
    if mode == "create" and source_events == []:
        return server_impl._response("ok", {"records_written": 0, "proposed": [], "written": [], "mode": mode}, diagnostics=[], next_tools=[], usage="")
    unique: list[dict[str, Any]] = []
    eligible_count = 0
    skipped_duplicates = 0
    skipped_dispositions = 0
    # Change 249aq: a draft whose content matches a forbidden pattern is
    # withheld by reason; its title and summary are never returned.
    withheld: list[dict[str, Any]] = []
    rejected_by_reason: dict[str, int] = {}
    for d in drafts:
        if (
            d["source_event"] in disposition_sources
            or mem.source_event_digest(d["source_event"]) in purged_source_digests
        ):
            skipped_dispositions += 1
            continue
        reasons = _draft_content_reasons(mem, d)
        if reasons:
            withheld.append({"source_event": d["source_event"], "reasons": reasons})
            for code in reasons:
                rejected_by_reason[code] = rejected_by_reason.get(code, 0) + 1
            continue
        pseudo = {"memory_id": "", "kind": d["kind"], "summary": d["summary"],
                  "evidence_refs": list(d["evidence"]), "target_refs": list(d["targets"]),
                  "status": "candidate"}
        matches = mem.find_duplicates(pseudo, accumulated)
        if any("normalized_content" in m["signals"] for m in matches):
            skipped_duplicates += 1
            continue
        eligible_count += 1
        if len(unique) < n:
            unique.append(d)
        # Continue tracking the complete eligible set after the response page
        # fills. This lets the coordinator distinguish an exactly-full final
        # page from a page with additional durable sources without returning
        # those source bodies.
        accumulated.append(pseudo)
        disposition_sources.add(d["source_event"])

    if not drafts:
        return server_impl._response(
            "ok",
            {"proposed": [], "records_proposed": 0, "records_promoted": 0,
             "records_written": 0,
             "skipped_duplicates": 0, "skipped_dispositions": 0, "mode": mode,
             "omitted_sources": omitted_sources, "rejected_by_reason": {}, "withheld": []},
            diagnostics=[_diagnostic(
                "no_material_evidence",
                "No durable-shaped evidence to draft from this wave (Decision Logs "
                "with a code anchor, or repaired real-defect findings). Sparse by design.",
                recovery_tools=["memory_propose"], recovery_usage="")],
            next_tools=["memory_search"], usage="")

    if mode == "dry_run":
        ref_tree = mem.memory_ref_tree(root) if unique else None
        return server_impl._response(
            "ok",
            {"proposed": [
                _draft_view(d, mem.resolve_memory_refs(
                    root, evidence=d["evidence"], targets=d["targets"], tree=ref_tree))
                for d in unique],
             "rejected_by_reason": dict(sorted(rejected_by_reason.items())),
             "withheld": withheld,
             "records_proposed": len(unique), "records_promoted": 0,
             "records_written": 0, "omitted_sources": omitted_sources,
             "records_remaining": max(0, eligible_count - len(unique)),
             "exhausted": eligible_count <= len(unique),
             "skipped_duplicates": skipped_duplicates,
             "skipped_dispositions": skipped_dispositions, "mode": "dry_run"},
            diagnostics=[], next_tools=["memory_propose"],
            usage=f"memory_propose(wave_id={wave_id!r}, mode='create', source_events=[<reviewed source IDs>])")

    # create: fence the seqlock, then write each unique draft as a candidate.
    # Withheld drafts were removed above; each still gets its skip diagnostic.
    withheld_diagnostics = [
        _diagnostic(
            "memory_draft_skipped_forbidden",
            f"A draft from {item['source_event']} was skipped: content matched a "
            f"forbidden pattern ({', '.join(item['reasons'])}; not echoed).",
            recovery_tools=[], recovery_usage="")
        for item in withheld
    ]
    if any(supply.eligible_repository_targets(root, d["targets"]) != d["targets"] for d in unique):
        return server_impl._response("error", {"records_written": 0}, diagnostics=[_diagnostic("memory_target_changed", "A selected target became ineligible; nothing written.", recovery_tools=["memory_propose"], recovery_usage="")], next_tools=["memory_propose"], usage="")
    if not unique:
        return server_impl._response("ok", {"records_written": 0, "records_promoted": 0, "records_proposed": 0, "records_remaining": 0, "exhausted": True, "written": [], "proposed": [], "skipped_dispositions": skipped_dispositions, "skipped_duplicates": skipped_duplicates, "rejected_by_reason": dict(sorted(rejected_by_reason.items())), "withheld": withheld, "mode": mode}, diagnostics=withheld_diagnostics, next_tools=[], usage="")
    _fence_token = _memory_fence(root)
    if _fence_token is None:
        return server_impl._response(
            "error", {"written": []},
            diagnostics=[_diagnostic(
                "memory_state_unwritable",
                "Cannot establish the memory-state fence; refusing the batch write.",
                recovery_tools=["memory_propose"], recovery_usage="")],
            next_tools=["memory_propose"], usage="")
    written: list[dict[str, Any]] = []
    diagnostics: list[dict[str, Any]] = list(withheld_diagnostics)
    try:
        for d in unique:
            base_id = mem.mint_memory_id(root, d["title"] or d["summary"])

            def _render(mid: str, _d: dict[str, Any] = d) -> str:
                return mem.render_memory_record(
                    memory_id=mid, kind=_d["kind"], summary=_d["summary"],
                    evidence=list(_d["evidence"]), targets=list(_d["targets"]),
                    title=_d["title"], status="candidate",
                    source_exploration_cost=_d["source_exploration_cost"],
                    source_event=_d["source_event"], validation="pending")

            try:
                path, mid = mem.create_memory_record(root, _render, base_id, explicit=False)
                written.append({
                    "memory_id": mid, "kind": d["kind"],
                    "path": str(path.relative_to(root)).replace("\\", "/"),
                    "source_event": d["source_event"]})
            except (ValueError, FileExistsError, OSError) as exc:
                diagnostics.append(_diagnostic(
                    "memory_draft_write_failed",
                    f"A draft from {d['source_event']} could not be written: {exc}",
                    recovery_tools=[], recovery_usage=""))
    finally:
        _memory_finalize(root, _fence_token)
    if written and not defer_index_refresh:
        server_impl._trigger_background_index_refresh_for_paths(root, [root / w["path"] for w in written])
    return server_impl._response(
        "ok",
        {"proposed": [_draft_view(d) for d in unique], "written": written,
         "rejected_by_reason": dict(sorted(rejected_by_reason.items())),
         "withheld": withheld,
         "records_proposed": len(unique), "records_promoted": 0,
         "records_written": len(written),
         "records_remaining": max(0, eligible_count - len(unique)),
         "exhausted": eligible_count <= len(unique),
         "skipped_duplicates": skipped_duplicates,
         "skipped_dispositions": skipped_dispositions, "mode": "create"},
        diagnostics=diagnostics,
        next_tools=["memory_validate", "memory_search"],
        usage="memory_validate(memory_id=<id>, verdict='promote', action_delta=..., rationale=..., evidence_verified=True, current_target_verified=True, canonical_overlap='none')")


def memory_backfill_response(
    root: Path,
    mode: str = "dry_run",
    limit: int = 20,
    *,
    entry_path: str = "manual",
) -> dict[str, Any]:
    """Inventory and mechanically draft one bounded historical-memory batch."""
    import wf_server.server_impl as server_impl
    backfill = server_impl._load_script("memory_backfill")
    import publication_control
    reason = publication_control.publication_block_reason(root, "memory_backfill")
    if reason is not None:
        return server_impl._response("error", {}, diagnostics=[_diagnostic("upgrade_in_progress", reason)],
                                     next_tools=["wf_upgrade"], usage="wf_upgrade_status()")
    mode_s = str(mode or "dry_run").strip().lower()
    if mode_s not in {"dry_run", "create"}:
        return server_impl._response(
            "error",
            {"mode": mode_s},
            diagnostics=[_diagnostic("invalid_arguments", "mode must be dry_run or create")],
            next_tools=["memory_backfill"],
        )
    entry_path_s = str(entry_path or "manual").strip().lower()
    if entry_path_s not in backfill.ENTRY_PATHS:
        return server_impl._response(
            "error",
            {
                "valid_entry_paths": sorted(backfill.ENTRY_PATHS),
            },
            diagnostics=[
                _diagnostic(
                    "invalid_arguments",
                    "entry_path must be manual, setup, or upgrade",
                )
            ],
            next_tools=["memory_backfill"],
        )
    try:
        candidate_budget = max(1, min(int(limit), backfill.MAX_CANDIDATES_PER_CALL))
    except (TypeError, ValueError):
        candidate_budget = backfill.MAX_CANDIDATES_PER_CALL
    try:
        # Wave 1z8tt: archived waves a live wave shadows are skipped; report
        # each one (advisory) and count them in the run summary. One walk
        # yields both the rows and the shadowed list.
        inventory, shadowed = backfill.inventory_closed_waves(root, with_shadowed=True)
    except OSError as exc:
        return server_impl._response(
            "error",
            {"mode": mode_s, "entry_path": entry_path_s},
            diagnostics=[
                _diagnostic(
                    "historical_memory_inventory_failed",
                    f"Historical wave inventory was refused: {exc}",
                    recovery_tools=["memory_backfill"],
                    recovery_usage="repair the local docs/waves path, then retry",
                )
            ],
            next_tools=["memory_backfill"],
        )
    if mode_s == "dry_run":
        return server_impl._response(
            "dry_run",
            {
                "mode": mode_s,
                "entry_path": entry_path_s,
                "eligible_waves": sum(
                    1 for item in inventory if item["status"] in backfill._CLOSED_STATES
                ),
                "unsupported_waves": sum(
                    1 for item in inventory if item["status"] == "unsupported"
                ),
                "unreadable_waves": sum(
                    1 for item in inventory if item["status"] == "unreadable"
                ),
                "archived_waves_shadowed": len(shadowed),
                "limits": {
                    "waves": backfill.MAX_WAVES_PER_CALL,
                    "candidates": candidate_budget,
                    "response_bytes": backfill.MAX_RESPONSE_BYTES,
                },
            },
            diagnostics=backfill.shadowed_archive_diagnostics(shadowed),
            next_tools=["memory_backfill"],
            usage="memory_backfill(mode='create')",
        )

    try:
        processed: list[dict[str, Any]] = []
        with server_impl.project_state_publication_lock(root):
            run_id = backfill.ensure_run(root, "manual")
            backfill.sync_inventory(
                root, run_id, inventory=inventory, shadowed=shadowed
            )
            processed, summary, worklist = _memory_backfill_batch_locked(
                root,
                backfill=backfill,
                run_id=run_id,
                candidate_budget=candidate_budget,
            )
    except Exception as exc:
        return server_impl._response("error", {"mode": mode_s}, diagnostics=[_diagnostic(
            "memory_backfill_state_unavailable", "Memory backfill state unavailable: " + type(exc).__name__)],
            next_tools=["memory_backfill"], usage="repair the local memory state, then retry memory_backfill")
    payload = {
        **summary,
        **worklist,
        "archived_waves_shadowed": len(shadowed),
        "mode": "create",
        "processed": processed,
        "limits": {
            "waves": backfill.MAX_WAVES_PER_CALL,
            "candidates": min(
                int(limit) if isinstance(limit, int) else backfill.MAX_CANDIDATES_PER_CALL,
                backfill.MAX_CANDIDATES_PER_CALL,
            ),
            "response_bytes": backfill.MAX_RESPONSE_BYTES,
        },
    }
    if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > backfill.MAX_RESPONSE_BYTES:
        payload["processed"] = [
            {
                key: (
                    str(value)[:2048]
                    if key in {"error", "message"}
                    else value
                )
                for key, value in row.items()
            }
            for row in processed[:1]
        ]
        payload["last_failure"] = str(payload.get("last_failure") or "")[:2048]
        payload["response_truncated"] = True
    if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > backfill.MAX_RESPONSE_BYTES:
        # Retain the run-level state/census contract and drop only per-wave
        # presentation detail. Candidate bodies never appear in this response.
        payload["processed"] = []
        payload["last_failure"] = str(payload.get("last_failure") or "")[:256]
    states = {item["state"] for item in worklist["validation_worklist"]}
    next_tools = []
    steps = []
    if "pending" in states:
        next_tools.append("memory_validate")
        steps.append("Validate only pending entries in data.validation_worklist.")
    if "missing" in states:
        steps.append("Investigate missing records by source event before retrying.")
    if summary["failures"]:
        steps.append("Check failed waves before retrying.")
    if states or summary["failures"] or summary["remaining_waves"]:
        next_tools.append("memory_backfill")
        steps.append("Call memory_backfill(mode='create') to continue.")
    usage = " ".join(steps) or "Historical memory backfill is complete."
    return server_impl._response(
        "ok",
        payload,
        diagnostics=backfill.shadowed_archive_diagnostics(shadowed),
        next_tools=next_tools,
        usage=usage,
    )


def _memory_backfill_batch_locked(
    root: Path,
    *,
    backfill: Any,
    run_id: str,
    candidate_budget: int,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Process one bounded historical-memory batch while publication is held.

    This is the on-demand memory producer; setup and upgrade only inventory.
    An empty validation page does not prove all waves have been processed.
    """
    import wf_server.server_impl as server_impl
    processed: list[dict[str, Any]] = []
    remaining_budget = max(
        1,
        min(int(candidate_budget), backfill.MAX_CANDIDATES_PER_CALL),
    )
    for _ in range(backfill.MAX_WAVES_PER_CALL):
        if remaining_budget <= 0:
            break
        claim = backfill.claim_next(root, run_id)
        if claim is None:
            break
        wave_id = claim["wave_id"]
        try:
            proposed = _memory_propose_response_locked(
                root,
                wave_id=wave_id,
                mode="create",
                limit=remaining_budget,
                _historical_batch=True,
            )
            if proposed.get("status") != "ok":
                message = "; ".join(
                    str(item.get("message") or item.get("code") or "backfill failed")
                    for item in proposed.get("diagnostics", [])
                )
                backfill.fail_claim(
                    root, run_id, wave_id, claim["claim_token"], message
                )
                processed.append(
                    {"wave_id": wave_id, "outcome": "failed", "error": message}
                )
                continue
            data = proposed.get("data", {})
            count = int(data.get("records_written") or 0)
            draft_write_failures = [
                item
                for item in proposed.get("diagnostics", [])
                if item.get("code")
                in {"memory_draft_skipped_forbidden", "memory_draft_write_failed"}
            ]
            if draft_write_failures:
                message = "; ".join(
                    str(item.get("message") or item.get("code"))
                    for item in draft_write_failures
                )
                backfill.fail_claim(
                    root, run_id, wave_id, claim["claim_token"], message
                )
                processed.append(
                    {"wave_id": wave_id, "outcome": "failed", "error": message}
                )
                continue
            no_source = any(
                item.get("code") == "no_material_evidence"
                for item in proposed.get("diagnostics", [])
            )
            supply = server_impl._load_script("memory_supply")
            wave_dir, _wave_error = supply.resolve_wave_dir(
                root, wave_id, include_archive=True
            )
            ledger_errors: tuple[str, ...] = ()
            if wave_dir is not None:
                _ledger_rows, ledger_errors = read_review_event_ledger(wave_dir)
            if no_source and ledger_errors:
                outcome = "unsupported"
            else:
                outcome = "no_source" if no_source else "extracted"
            exhausted = no_source or bool(data.get("exhausted"))
            source_records = list(data.get("written") or ())
            # Crash recovery: a previous attempt may have committed the
            # candidate file but died before completing the SQLite claim.
            # Recover stable source identities from the current record
            # corpus so the pending-validation census cannot go false-zero.
            if wave_dir is not None:
                source_events = {
                    str(draft.get("source_event") or "")
                    for draft in supply.draft_candidates(
                        root, wave_id, limit=None, wave_dir=wave_dir,
                        profile=supply.wave_profile(root, wave_dir),
                    )
                }
                for record in _memory_mod().load_memory_records(root):
                    if str(record.get("source_event") or "") in source_events:
                        source_records.append(
                            {
                                "source_event": record.get("source_event"),
                                "memory_id": record.get("memory_id"),
                            }
                        )
            backfill.complete_claim(
                root,
                run_id,
                wave_id,
                claim["claim_token"],
                outcome=outcome,
                candidate_count=count,
                source_records=source_records,
                exhausted=exhausted,
            )
            remaining_budget -= count
            processed.append(
                {
                    "wave_id": wave_id,
                    "outcome": outcome,
                    "candidates_written": count,
                    "exhausted": exhausted,
                }
            )
        except Exception as exc:  # noqa: BLE001 — persist exact failed wave
            backfill.fail_claim(
                root, run_id, wave_id, claim["claim_token"], str(exc)
            )
            processed.append(
                {"wave_id": wave_id, "outcome": "failed", "error": str(exc)}
            )
    summary = backfill.run_summary(root, run_id)
    worklist = backfill.validation_worklist(
        root, run_id, limit=backfill.MAX_CANDIDATES_PER_CALL
    )
    return processed, summary, worklist


def _memory_file_target_exists(root: Path, target: str) -> bool:
    """Whether a new admission may name ``target`` (change 249aq delegates).

    True unless ``resolve_memory_refs`` puts the target in ``blocking``, so a
    ``suffix_only``, ``ambiguous`` or ``unresolved`` target fails; a lone
    ``symbol:`` or ``community:`` target is ``unchecked`` and passes.
    """
    target = str(target or "").strip()
    if not target:
        return True
    return not _memory_mod().resolve_memory_refs(root, targets=[target])["blocking"]


def memory_validate_response(
    root: Path,
    memory_id: str,
    verdict: str,
    action_delta: str,
    rationale: str,
    evidence_verified: bool,
    current_target_verified: bool,
    canonical_overlap: str,
    *,
    rewrite_kind: str = "",
    rewrite_title: str = "",
    rewrite_summary: str = "",
    rewrite_evidence: Optional[list] = None,
    rewrite_targets: Optional[list] = None,
    rewrite_confidence: float = 0.8,
    retarget_reason: str = "",
) -> dict[str, Any]:
    """Record a focused agent judgment over one evidence-derived candidate.

    Change 249aq refuses ``promote``, ``retain`` and ``rewrite`` in this order:
    the content check over every caller field and, for promote and retain,
    the pending record's own refs; then ref resolution of the record that
    would be admitted (the pending record's refs for promote and retain, only
    ``rewrite_targets`` and ``rewrite_evidence`` for rewrite); then, for
    rewrite, the anchor check against the pending record's targets.
    ``reject`` is always allowed.
    """
    import wf_server.server_impl as server_impl
    import publication_control
    reason = publication_control.publication_block_reason(root, "memory_validate")
    if reason is not None:
        return server_impl._response("error", {}, diagnostics=[_diagnostic("upgrade_in_progress", reason)],
                                     next_tools=["wf_upgrade"], usage="wf_upgrade_status()")
    mem = _memory_mod()
    memory_id = str(memory_id or "").strip()
    verdict = str(verdict or "").strip()
    canonical_overlap = str(canonical_overlap or "").strip()
    problems: list[str] = []
    try:
        mem.validate_memory_id(memory_id)
    except ValueError as exc:
        problems.append(str(exc))
    if verdict not in ("promote", "retain", "reject", "rewrite"):
        problems.append("verdict must be promote, retain, reject, or rewrite")
    if canonical_overlap not in ("none", "supplements", "duplicates"):
        problems.append("canonical_overlap must be none, supplements, or duplicates")
    for label, value in (("action_delta", action_delta), ("rationale", rationale)):
        value = str(value or "")
        stripped = value.strip()
        if not stripped or not mem.memory_single_line(value):
            problems.append(f"{label} must be a non-empty single line")
        if len(stripped) > mem.MEMORY_RATIONALE_MAX_CHARS:
            problems.append(f"{label} exceeds {mem.MEMORY_RATIONALE_MAX_CHARS} characters")
    if verdict in ("promote", "retain", "rewrite"):
        if not evidence_verified:
            problems.append(f"{verdict} requires evidence_verified=True")
        if not current_target_verified:
            problems.append(f"{verdict} requires current_target_verified=True")
        if canonical_overlap == "duplicates":
            problems.append(
                f"{verdict} cannot duplicate a canonical contract; reject the draft"
            )
    rewrite_evidence = [
        str(value).strip() for value in (rewrite_evidence or []) if str(value).strip()
    ]
    rewrite_targets = [
        str(value).strip() for value in (rewrite_targets or []) if str(value).strip()
    ]
    if verdict == "rewrite":
        if rewrite_kind not in mem.MEMORY_KINDS:
            problems.append(f"rewrite_kind must be one of {', '.join(mem.MEMORY_KINDS)}")
        if not str(rewrite_summary or "").strip():
            problems.append("rewrite_summary is required for rewrite")
        if not rewrite_evidence:
            problems.append("rewrite_evidence is required for rewrite")
        if not rewrite_targets:
            problems.append("rewrite_targets is required for rewrite")
        try:
            rewrite_confidence = float(rewrite_confidence)
            if not 0.0 <= rewrite_confidence <= 1.0:
                raise ValueError
        except (TypeError, ValueError):
            problems.append("rewrite_confidence must be a number in [0.0, 1.0]")
    retarget_reason = str(retarget_reason or "")
    if not mem.memory_single_line(retarget_reason):
        problems.append("retarget_reason must be a single line")
    # Every caller-controlled field that can reach the record must pass the
    # same pre-write forbidden-content boundary as memory_add. Report only
    # field names and reason codes so rejected secrets never echo.
    content_reasons = mem.forbidden_content_reasons({
        "action_delta": [action_delta],
        "rationale": [rationale],
        "rewrite_title": [rewrite_title],
        "rewrite_summary": [rewrite_summary],
        "rewrite_evidence": rewrite_evidence,
        "rewrite_targets": rewrite_targets,
        "retarget_reason": [retarget_reason],
    })
    if content_reasons:
        problems.append(_content_problem(content_reasons))
    if problems:
        return server_impl._response(
            "error", {"validated": False, "problems": problems,
                      **({"content_reasons": content_reasons,
                          "rejected_reasons": _content_reason_codes(content_reasons)}
                         if content_reasons else {})},
            diagnostics=[_diagnostic(
                "invalid_memory_validation", "; ".join(problems),
                recovery_tools=["memory_validate"], recovery_usage="")],
            next_tools=["memory_validate"], usage="")

    with server_impl.project_state_publication_lock(root):
        records = {record["memory_id"]: record for record in mem.load_memory_records(root)}
        record = records.get(memory_id)
        if record is None:
            return server_impl._response(
                "error", {"validated": False},
                diagnostics=[_diagnostic(
                    "memory_record_not_found", f"Memory record {memory_id!r} was not found.",
                    recovery_tools=["memory_search"], recovery_usage="memory_search()")],
                next_tools=["memory_search"], usage="")
        # The stored record's fields are checked for content before anything
        # names them: promote and retain refuse, and every response withholds
        # a field that matched (reject is the recovery, so it must not echo).
        stored_reasons = _stored_record_reasons(mem, root, record)
        if not record.get("source_event"):
            return server_impl._response(
                "error", {"validated": False},
                diagnostics=[_diagnostic(
                    "memory_not_evidence_derived",
                    "Only evidence-derived records carrying Source event can use agent validation.",
                    recovery_tools=["memory_reconcile"], recovery_usage="")],
                next_tools=["memory_reconcile"], usage="")
        if record.get("validation") != "pending":
            return server_impl._response(
                "error", {"validated": False,
                          "record": _withhold_view(_memory_view(record, {}), stored_reasons)},
                diagnostics=[_diagnostic(
                    "memory_validation_not_pending",
                    "Agent validation requires an evidence-derived candidate with "
                    "Validation: pending. Finalized or malformed records are not rewritten "
                    "implicitly.",
                    recovery_tools=["memory_search"],
                    recovery_usage="memory_search(include_history=True)")],
                next_tools=["memory_search"], usage="")
        untrusted_refs: list[str] = []
        # Change 24885: rewrite also refuses on the stored fields it would
        # carry or that describe the stored judgment; it still proceeds on a
        # matching title, summary or ref, which it replaces.
        refusing = (stored_reasons if verdict in ("promote", "retain") else {
            field: codes for field, codes in stored_reasons.items()
            if field in _REWRITE_REFUSING_FIELDS
        } if verdict == "rewrite" else {})
        if refusing:
            return server_impl._response(
                "error", {"validated": False, "content_reasons": refusing,
                          "rejected_reasons": _content_reason_codes(refusing)},
                diagnostics=[_diagnostic(
                    "invalid_memory_validation", _content_problem(refusing)
                    + "; reject the candidate",
                    recovery_tools=["memory_validate"], recovery_usage="")],
                next_tools=["memory_validate"], usage="")
        if verdict in ("promote", "retain"):
            resolution = mem.resolve_memory_refs(
                root, evidence=record.get("evidence_refs") or [],
                targets=record.get("target_refs") or [])
            if resolution["blocking"]:
                return _ref_unresolved_response(
                    resolution["blocking"], {"validated": False}, "memory_validate")
            untrusted_refs = list(resolution["untrusted"])
        elif verdict == "rewrite":
            ref_tree = mem.memory_ref_tree(root)
            resolution = mem.resolve_memory_refs(
                root, evidence=_persisted_refs(mem, rewrite_evidence),
                targets=_persisted_refs(mem, rewrite_targets), tree=ref_tree)
            resolution["blocking"] = (_unterminated_refs(mem, "target", rewrite_targets)
                                      + _unterminated_refs(mem, "evidence", rewrite_evidence)
                                      + resolution["blocking"])
            if resolution["blocking"]:
                return _ref_unresolved_response(
                    resolution["blocking"], {"validated": False}, "memory_validate")
            refusal = _anchor_refusal(
                mem, root, list(record.get("target_refs") or []), resolution,
                retarget_reason, ref_tree, {"validated": False}, "memory_validate")
            if refusal is not None:
                return refusal
            untrusted_refs = list(resolution["untrusted"])

        rewritten: Optional[dict[str, Any]] = None
        rewrite_source: Optional[dict[str, Any]] = None
        if verdict == "rewrite":
            # A previous attempt may have created the replacement and then
            # failed while superseding the source. Reuse that exact corrected
            # record so retry converges instead of creating suffixed duplicates.
            existing_rewrite = next((
                candidate for candidate in records.values()
                if candidate["memory_id"] != memory_id
                and candidate.get("source_event") == record["source_event"]
                and candidate.get("validation") == "promote"
                and candidate.get("status") == "active"
                and candidate.get("kind") == rewrite_kind
                and candidate.get("summary") == str(rewrite_summary).strip()
                and sorted(candidate.get("evidence_refs") or [])
                == sorted(rewrite_evidence)
                and sorted(candidate.get("target_refs") or [])
                == sorted(rewrite_targets)
                and (not rewrite_title or candidate.get("title") == rewrite_title)
            ), None)
            if existing_rewrite is not None:
                rewrite_source = existing_rewrite
                rewritten = _withhold_view(
                    _memory_view(existing_rewrite, {}),
                    _stored_record_reasons(mem, root, existing_rewrite))
            else:
                # Wave 1tdl8: the rewrite record inherits the rewritten
                # candidate's measured grounding cost (the rewrite path applies
                # supersession to the OLD record afterwards, so the inherited
                # cost is passed explicitly here rather than via `supersedes`).
                _prior_cost = record.get("source_exploration_cost")
                add = _memory_add_response_locked(
                    root, rewrite_kind, rewrite_summary, rewrite_evidence, rewrite_targets,
                    title=rewrite_title, confidence=rewrite_confidence, status="active",
                    abort_if_duplicate=False, _lock_held=True,
                    _source_event=record["source_event"], _validation="promote",
                    _validated_by="agent", _action_delta=str(action_delta).strip(),
                    _validation_rationale=str(rationale).strip(),
                    _evidence_verified=True, _current_target_verified=True,
                    _canonical_overlap=canonical_overlap,
                    retarget_reason=retarget_reason,
                    _anchor_targets=list(record.get("target_refs") or []),
                    _source_exploration_cost=(
                        int(_prior_cost)
                        if _prior_cost is not None and int(_prior_cost) > 0
                        else None
                    ),
                )
                if add.get("status") != "ok" or not add.get("data", {}).get("written"):
                    return server_impl._response(
                        "error", {"validated": False, "rewrite": add},
                        diagnostics=[_diagnostic(
                            "memory_rewrite_create_failed",
                            "The corrected record was not created; the source candidate is unchanged.",
                            recovery_tools=["memory_validate"], recovery_usage="")],
                        next_tools=["memory_validate"], usage="")
                rewrite_source = add["data"]["record"]
                rewritten = _withhold_view(
                    rewrite_source, _stored_record_reasons(mem, root, rewrite_source))
            replacement_id = rewrite_source["memory_id"]
        else:
            replacement_id = ""

        fence = _memory_fence(root)
        if fence is None:
            return server_impl._response(
                "error", {"validated": False, "rewrite_record": rewritten},
                diagnostics=[_diagnostic(
                    "memory_state_unwritable",
                    "Cannot establish the memory-state fence; validation was not recorded."
                    + (" The corrected record exists and must be reconciled manually."
                       if rewritten else ""),
                    recovery_tools=["memory_reconcile", "memory_validate"],
                    recovery_usage="")],
                next_tools=["memory_search"], usage="")
        try:
            path = mem.record_memory_validation(
                root, memory_id, verdict=verdict,
                action_delta=str(action_delta).strip(),
                rationale=str(rationale).strip(),
                evidence_verified=bool(evidence_verified),
                current_target_verified=bool(current_target_verified),
                canonical_overlap=canonical_overlap,
                superseded_by=replacement_id,
            )
        except (OSError, ValueError, FileNotFoundError) as exc:
            # Change 24885: exception text names the id or path; leave it out
            # when either matched the stored check.
            detail = (type(exc).__name__ if stored_reasons.keys() & {"record_memory_id", "record_path"}
                      else str(exc))
            return server_impl._response(
                "error", {"validated": False, "rewrite_record": rewritten},
                diagnostics=[_diagnostic(
                    "memory_validation_write_failed",
                    f"Validation could not be recorded: {detail}."
                    + (" The corrected record exists; retry the same validation to "
                       "reuse it, or supersede the source manually."
                       if rewritten else ""),
                    recovery_tools=["memory_reconcile", "memory_validate"],
                    recovery_usage="")],
                next_tools=["memory_search"], usage="")
        finally:
            _memory_finalize(root, fence)
        changed = [path]
        if rewrite_source and rewrite_source.get("path"):
            changed.append(root / rewrite_source["path"])
        server_impl._trigger_background_index_refresh_for_paths(root, changed)
        updated = mem.parse_memory_record(path)
        return server_impl._response(
            "ok",
            {"validated": True, "verdict": verdict,
             "record": (_withhold_view(_memory_view(updated, {}),
                                       _stored_record_reasons(mem, root, updated))
                        if updated else {"memory_id": _withheld_id(memory_id, stored_reasons)}),
             "rewrite_record": rewritten, "untrusted_refs": untrusted_refs,
             **({"withheld_reasons": _content_reason_codes(stored_reasons)}
                if stored_reasons else {})},
            diagnostics=[_untrusted_diagnostic(untrusted_refs)] if untrusted_refs else [],
            next_tools=["memory_search", "memory_brief"],
            usage="memory_search(include_history=True)")


def _docs_model_identity(index: Any) -> Any:
    """The docs ``model_versions`` entry the index loaded, or None."""
    meta = getattr(index, "_meta", None) or {}
    return ((meta.get("project") or {}).get("model_versions") or {}).get("docs")


def _record_epoch(index: Any, epoch_out: Optional[dict[str, Any]], *, loaded: bool) -> None:
    """Store the epoch signature this snapshot read in ``epoch_out["token"]``.

    After a load it is the loaded signature. When the load raised, it is the
    partial signature of the epoch the snapshot sees, or None, so a fallback
    read during a build still reports the advisory (wave 248lb).
    """
    if epoch_out is None:
        return
    if loaded:
        epoch_out["token"] = (getattr(index, "_loaded_meta_signature", None) or {}).get("project")
        return
    import wf_server.server_impl as server_impl
    try:
        partial = server_impl._partial_epoch_state(index.index_dir)
    except Exception:  # noqa: BLE001 - advisory only; the caller is already falling back
        partial = None
    epoch_out["token"] = ("partial",) + tuple(partial) if partial is not None else None


def _memory_query_records(
    root: Path, records: list[dict[str, Any]], query: str, index: Optional[server_impl.WaveIndex],
    epoch_out: Optional[dict[str, Any]] = None,
) -> tuple[Optional[list[dict[str, Any]]], dict[str, Any]]:
    """Return screened RRF candidates, or None for explicit lexical recovery.

    The calling agent still decides relevance and applicability. A model logit
    is not proof that a memory answers the question or establishes authority.

    Wave 248lb: the index is read in two short ``read_snapshot`` transactions,
    so a build in progress serves the last published docs rows. The first
    loads the index (filling ``_meta``, which sets the query precision); the
    query is embedded with no snapshot held; the second reloads, checks that
    the docs model identity still equals the first load's, and runs the one
    dense read. The reranker runs after both. ``epoch_out["token"]`` receives
    the epoch signature the last snapshot read, including one whose load raised.
    """
    import wf_server.server_impl as server_impl
    import tensorwell_client
    token = None
    returned = False
    retrieval = {
        "method": "lexical_policy", "qualification": "unavailable",
        "checked_candidate_cap": MEMORY_QUERY_CHECK_CAP, "checked_candidates": 0,
        "support_verified": False, "fallback_reason": "semantic_index_unavailable",
    }
    if index is None:
        return None, retrieval
    try:
        vectors = server_impl._load_script("sqlite_vector_store")
        with vectors.read_snapshot(index.index_dir):
            try:
                index._ensure_loaded()
            except Exception:
                _record_epoch(index, epoch_out, loaded=False)
                raise
            _record_epoch(index, epoch_out, loaded=True)
            if index._docs_vector_layer is None:
                return None, retrieval
            first_model = _docs_model_identity(index)
        retrieval["fallback_reason"] = "memory_candidate_state_unavailable"
        ranking = server_impl._load_script("memory_eval")
        by_id = {r["memory_id"]: r for r in records}
        if len(by_id) != len(records):
            return None, retrieval
        try:
            body_paths, expected_hashes = _memory_mod().memory_body_paths(root, records)
        except ValueError:
            return None, retrieval
        except OSError:
            retrieval["fallback_reason"] = "memory_source_state_stale"
            return None, retrieval
        vector = index._memory_query_vector(query)
        retrieval["fallback_reason"] = "semantic_index_unavailable"
        with vectors.read_snapshot(index.index_dir):
            try:
                index._ensure_loaded()
            except Exception:
                _record_epoch(index, epoch_out, loaded=False)
                raise
            _record_epoch(index, epoch_out, loaded=True)
            if index._docs_vector_layer is None or _docs_model_identity(index) != first_model:
                # A model-change rebuild completed between the snapshots: the
                # vector and the rows would come from different models.
                return None, retrieval
            retrieval["fallback_reason"] = "memory_candidate_state_unavailable"
            dense = index._memory_dense_scores(
                vector, list(body_paths), expected_hashes=expected_hashes,
            )
        if dense.get("source_current") is False:
            retrieval["fallback_reason"] = "memory_source_state_stale"
            return None, retrieval
        if not dense["complete"]:
            # Includes intentionally unindexed historical bodies. Do not force
            # archive embedding or pass an incomplete dense stream as complete.
            retrieval["fallback_reason"] = "memory_vector_coverage_incomplete"
            return None, retrieval
        scores = dense["scores"]
        if any(not math.isfinite(float(value)) for value in scores.values()):
            return None, retrieval
        semantic = [body_paths[path] for path in sorted(scores, key=lambda p: (-scores[p], body_paths[p]))]
        lexical = ranking.lexical_bm25_order(records, query)[:MEMORY_SEARCH_CAP]
        order = ranking.reciprocal_rank_fusion([semantic, lexical])[:MEMORY_QUERY_CHECK_CAP]
        retrieval["semantic_assist"] = bool(semantic)
        if order:
            retrieval["fallback_reason"] = "memory_relevance_model_unavailable"
            reranker = index._get_memory_reranker()
            if reranker is None:
                return None, retrieval
            texts = [str(by_id[mid].get("summary") or by_id[mid].get("title") or "") for mid in order]
            token = tensorwell_client.attempt("memory_reranking", reranker)
            raw = list(reranker.rerank(query, texts))
            returned = True
            tensorwell_client.provider_returned(token)
            if len(raw) != len(order) or any(isinstance(value, (bool, str, bytes)) for value in raw):
                tensorwell_client.finish_attempt(token, returned=True, accepted=False, reason="caller_rejected")
                return None, retrieval
            values = [float(value) for value in raw]
            if not all(math.isfinite(value) for value in values):
                tensorwell_client.finish_attempt(token, returned=True, accepted=False, reason="caller_rejected")
                return None, retrieval
            retrieval["checked_candidates"] = len(order)
            selected = [mid for mid, score in zip(order, values) if score >= MEMORY_QUERY_MIN_LOGIT]
            tensorwell_client.finish_attempt(token, returned=True, accepted=True)
        else:
            selected = []
        retrieval.update(method="hybrid_rrf", qualification="model_relevance",
                         fallback_reason=None)
        return [by_id[mid] for mid in selected], retrieval
    except Exception:
        if token is not None:
            tensorwell_client.finish_attempt(token, returned=returned, accepted=False,
                reason="caller_rejected" if returned else "inference_failed")
        # Never put query/model exception text into the response. Recovery is
        # the old eligible all-token lexical path, not unchecked dense hits.
        return None, retrieval


def _revalidation_rank(decay: dict[str, Any]) -> int:
    """Audit signal rank (change 246to Requirement 5): 0 unresolved, 1 churn,
    2 not canonical alone, 3 no reason."""
    reasons = decay.get("revalidation_reasons") or []
    if "target_unresolved" in reasons:
        return 0
    if "target_churn" in reasons:
        return 1
    if "target_not_canonical" in reasons:
        return 2
    return 3


def memory_search_response(
    root: Path,
    query: str = "",
    target: str = "",
    symbol: str = "",
    kind: str = "",
    status: str = "",
    include_history: bool = False,
    limit: int = 10,
    index: Optional[server_impl.WaveIndex] = None,
    order: str = "",
) -> dict[str, Any]:
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    n = max(1, min(int(limit), MEMORY_SEARCH_CAP))
    order = (order or "").strip()
    if order and order not in MEMORY_SEARCH_ORDERS:
        return server_impl._response(
            "error", {"records": [], "count": 0},
            diagnostics=[_diagnostic("invalid_arguments",
                                     f"unknown order {order!r}; allowed: {', '.join(MEMORY_SEARCH_ORDERS)}",
                                     recovery_tools=["memory_search"], recovery_usage="memory_search()")],
            next_tools=["memory_search"], usage="",
        )
    if order and query:
        # Change 244fh: an audit order lists the corpus; it never reorders a
        # relevance-ranked query result.
        return server_impl._response(
            "error", {"records": [], "count": 0},
            diagnostics=[_diagnostic("invalid_arguments",
                                     f"order={order!r} applies only to queryless listings; omit query",
                                     recovery_tools=["memory_search"],
                                     recovery_usage=f"memory_search(status='active', order='{order}', limit=15)")],
            next_tools=["memory_search"], usage="",
        )
    if kind and kind not in mem.MEMORY_KINDS:
        return server_impl._response(
            "error", {"records": [], "count": 0},
            diagnostics=[_diagnostic("invalid_arguments",
                                     f"unknown kind {kind!r}; allowed: {', '.join(mem.MEMORY_KINDS)}",
                                     recovery_tools=["memory_search"], recovery_usage="memory_search()")],
            next_tools=["memory_search"], usage="",
        )
    statuses = (
        [status]
        if status
        else (None if include_history else list(mem.DEFAULT_SURFACED_STATUSES))
    )
    records = mem.load_memory_records(root, statuses=statuses)
    register_records: list[dict[str, Any]] = []
    if not include_history and not status and (query or target or symbol):
        register_records = mem.load_archive_register_entries(root)
        records.extend(register_records)
    if kind:
        records = [r for r in records if r["kind"] == kind]
    if target or symbol:
        records = [r for r in records if mem.match_targets(r, path=target, symbol=symbol)]
    retrieval = {"method": "policy", "qualification": "not_requested",
                 "checked_candidate_cap": MEMORY_QUERY_CHECK_CAP, "checked_candidates": 0,
                 "support_verified": False, "fallback_reason": None}
    query_order: Optional[dict[str, int]] = None
    epoch: dict[str, Any] = {}
    if query:
        n = min(n, MEMORY_QUERY_CHECK_CAP)
        selected, retrieval = _memory_query_records(root, records, query, index, epoch_out=epoch)
        if selected is not None:
            records = selected
            query_order = {r["memory_id"]: i for i, r in enumerate(records)}
        else:
            # Existing all-token containment and authority ordering remain the
            # explicit recovery path when semantic/relevance infrastructure fails.
            tokens = [t for t in re.split(r"[^a-z0-9_]+", query.lower()) if t]
            def _text_match(r: dict[str, Any]) -> bool:
                haystack = " ".join([
                    (r.get("summary") or ""), (r.get("title") or ""),
                    " ".join(r.get("target_refs") or []),
                    " ".join(r.get("evidence_refs") or []),
                    " ".join(r.get("keywords") or []),
                ]).lower()
                return bool(tokens) and all(t in haystack for t in tokens)
            records = [r for r in records if _text_match(r)]
    ranked = _memory_ranked(root, records)
    if order == MEMORY_ORDER_LEAST_RECENTLY_REVIEWED:
        # Change 246to: signal rank first (target_unresolved, then
        # target_churn, then target_not_canonical alone, then none); within a
        # rank change 244fh's oldest review first (the ``Updated:`` date a
        # recorded check rewrites), then weakest, then id; before the cap.
        ranked.sort(key=lambda pair: (
            _revalidation_rank(pair[1]),
            str(pair[0].get("updated_at") or ""),
            float(pair[1].get("effective_confidence") or 0.0),
            pair[0]["memory_id"],
        ))
    if query_order is not None:
        # Preserve selected RRF order while retaining existing decay/provenance
        # metadata. Relevance ordering does not establish instruction authority.
        ranked.sort(key=lambda pair: query_order[pair[0]["memory_id"]])
    views = [_memory_view(record, decay) for record, decay in ranked[:n]]
    diagnostics = []
    if retrieval["qualification"] == "unavailable":
        model_unavailable = retrieval["fallback_reason"] == "memory_relevance_model_unavailable"
        # Change 22r96: the repository-selected setup launcher, as structured
        # recovery; the explanation stays in the message.
        from setup_commands import setup_recovery
        setup = setup_recovery(root) if model_unavailable else None
        recovery = (
            "Check the reranker disable setting and local model/runtime availability; "
            "run " + setup["recovery_usage"] + " if provisioning is needed. After correcting availability, "
            "restart the MCP server to clear any cached model-load failure; "
            "an index refresh alone does not clear that cache."
            if model_unavailable else "Run index_health() and follow its index recovery guidance."
        )
        fallback = _diagnostic(
            "memory_query_fallback", "Memory relevance screening is unavailable; "
            "results use all-token lexical matching and policy ordering. "
            "The calling agent must assess each record's relevance and support. " + recovery,
            recovery_tools=[] if model_unavailable else ["index_health"],
            recovery_usage=setup["recovery_usage"] if model_unavailable else "index_health()",
        )
        if setup is not None:
            fallback.update(recovery_argv=setup["recovery_argv"], recovery_shell=setup["recovery_shell"])
        diagnostics.append(fallback)
    if not views:
        diagnostics.append(_diagnostic(
            "no_memory_matches",
            "No memory records matched. Memory is evidence-backed and sparse by design — "
            "absence of a record is not absence of risk.",
            recovery_tools=[],
            recovery_usage="",
        ))
    result = server_impl._response(
        "ok",
        {"records": views, "count": len(views),
         "statuses_searched": statuses or list(mem.MEMORY_STATUSES),
         "archive_register_entry_count": sum(
             1 for record in records
             if record.get("record_type") == "archive_register_entry"
         ),
         "archived_body_count": sum(
             1 for record in records
             if record.get("record_type") == "archive_body"
         ),
         "semantic_assist": bool(query_order is not None and retrieval.get("semantic_assist")),
         "retrieval": retrieval},
        diagnostics=diagnostics,
        next_tools=["memory_brief", "memory_reconcile"],
        usage="memory_brief(context='pre_implementation')",
    )
    signature = epoch.get("token")
    if isinstance(signature, tuple) and signature[:1] == ("partial",) \
            and server_impl._is_partial_epoch(signature[1:]):
        # Wave 248lb: the shared partial-read advisory, not a fallback. A
        # ranked result came from stored rows; a fallback's records came from
        # the memory files themselves, like docs_search's live walk.
        result = server_impl._attach_partial_index_coverage(
            result, root, signature[1:], "memory_search",
            source="stored_rows" if retrieval.get("method") == "hybrid_rrf" else "live_filesystem")
    return result


def _revalidation_counts(
    ranked: list[tuple[dict[str, Any], dict[str, Any]]], churn_available: bool
) -> dict[str, Any]:
    """Change 24but: read-only revalidation counts for ``memory_brief``.

    Counted over active records of the unfiltered ``_memory_ranked`` output,
    before the briefing, target and limit filters, with the same derived
    reasons ``memory_eval.maintenance_signals`` counts. Counts only, never
    memory ids.
    """
    reasons = [decay.get("revalidation_reasons") or []
               for record, decay in ranked if record.get("status") == "active"]
    return {
        "active_records": len(reasons),
        "target_unresolved": sum(1 for item in reasons if "target_unresolved" in item),
        "target_churn": sum(1 for item in reasons if "target_churn" in item),
        "target_not_canonical": sum(1 for item in reasons if "target_not_canonical" in item),
        "churn_available": bool(churn_available),
    }


def memory_brief_response(
    root: Path,
    context: str = "pre_implementation",
    targets: Optional[list] = None,
    limit: int = MEMORY_BRIEF_CAP,
) -> dict[str, Any]:
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    context = (context or "pre_implementation").strip()
    if context not in MEMORY_BRIEF_CONTEXTS:
        return server_impl._response(
            "error", {"advisories": [], "count": 0},
            diagnostics=[_diagnostic("invalid_arguments",
                                     f"unknown context {context!r}; allowed: {', '.join(MEMORY_BRIEF_CONTEXTS)}",
                                     recovery_tools=["memory_brief"], recovery_usage="memory_brief()")],
            next_tools=["memory_brief"], usage="",
        )
    n = max(1, min(int(limit), MEMORY_BRIEF_CAP))
    target_list = [str(t).strip() for t in (targets or []) if str(t).strip()]
    records = mem.load_memory_records(root, statuses=mem.DEFAULT_SURFACED_STATUSES)
    availability: dict[str, bool] = {}
    ranked = _memory_ranked(root, records, availability=availability)
    revalidation = _revalidation_counts(ranked, availability.get("churn_available", True))
    ranked = [(r, d) for r, d in ranked if d.get("briefing_included", True)]
    if target_list:
        # Change 249aq: a targeted briefing shows only records that match a
        # target; an empty result is normal and carries no diagnostic.
        ranked = [(r, d) for r, d in ranked
                  if any(mem.match_targets(r, path=t) for t in target_list)]
    advisories = []
    community_scoped = []
    for record, decay in ranked[:n]:
        view = _memory_view(record, decay)
        if any(ref.startswith("community:") for ref in record.get("target_refs") or []):
            community_scoped.append(view)
        else:
            advisories.append(view)
    active_records = [record for record in records if record.get("status") == "active"]
    fragile_by_target: dict[str, list[str]] = {}
    for record in active_records:
        if record.get("kind") != "fragile_file":
            continue
        for target in record.get("target_refs") or []:
            target_s = mem._canonical_ref(str(target))
            if target_s:
                fragile_by_target.setdefault(target_s, []).append(str(record.get("memory_id") or ""))
    consolidation_candidates = [
        {"target": target, "memory_ids": ids}
        for target, ids in sorted(fragile_by_target.items())
        if len(ids) > 1
    ]
    active_count = len(active_records)
    data = {
        "context": context,
        "advisories": advisories,
        "count": len(advisories) + len(community_scoped),
        "cap": n,
        "total_surfaceable": len(ranked),
        "active_memory_budget": {
            "cap": mem.ACTIVE_MEMORY_CAP,
            "active_count": active_count,
            "remaining": max(0, mem.ACTIVE_MEMORY_CAP - active_count),
        },
        "revalidation": revalidation,
    }
    if active_count >= mem.ACTIVE_MEMORY_CAP:
        data["curation_required"] = True
        data["consolidation_candidates"] = consolidation_candidates
    if community_scoped:
        data["community_scoped"] = community_scoped
    # 1svuk (telemetry-only, fail-isolated): accrue the SEPARATE estimated
    # exploration-avoided metric for the advisories actually surfaced here. This
    # never alters `data`/`advisories` (AC-6 invariance) and never touches the
    # measured Context Efficiency total.
    try:
        _credit_exploration_avoided_surface(root, ranked[:n], target_list, mem)
    except Exception:
        pass
    return server_impl._response(
        "ok", data,
        diagnostics=[],
        next_tools=["memory_search", "memory_reconcile"],
        usage="memory_search(query=...)",
    )


def memory_reconcile_response(
    root: Path,
    memory_id: str,
    status: str,
    superseded_by: str = "",
    archive_reason: str = "",
    eligibility_confirmed: bool = False,
    retain_for_history: bool = False,
    check_note: str = "",
) -> dict[str, Any]:
    """Serialize status/archive reconciliation across server processes."""
    import wf_server.server_impl as server_impl
    with server_impl.project_state_publication_lock(root):
        return _memory_reconcile_response_locked(
            root,
            memory_id,
            status,
            superseded_by=superseded_by,
            archive_reason=archive_reason,
            eligibility_confirmed=eligibility_confirmed,
            retain_for_history=retain_for_history,
            check_note=check_note,
        )


def _reconcile_check_refusal(root: Path, mem: Any, memory_id: str, status: str,
                             check_note: str) -> tuple[Optional[dict[str, Any]], list[str]]:
    """Change 246to: the recorded-check rules, before any write.

    Returns ``(refusal, check_flags)``. A note must be one line and pass the
    content check. A keep (``active`` on any record that is not a
    ``candidate``: the same-status keep and a reactivation of a retired
    record) needs a note and is refused while a target sets
    ``target_unresolved``.
    ``check_flags`` are the record's revalidation reasons just before the
    check, for the ``Check flags:`` line.
    """
    import wf_server.server_impl as server_impl
    if check_note and not mem.memory_single_line(check_note):
        return server_impl._response("error", {"updated": False}, diagnostics=[_diagnostic(
            "invalid_arguments", "check_note must be a single line. Nothing was written.",
            recovery_tools=["memory_reconcile"], recovery_usage="")],
            next_tools=["memory_reconcile"], usage=""), []
    note_reasons = mem.forbidden_content_reasons({"check_note": [check_note]})
    if note_reasons:
        return server_impl._response(
            "error", {"updated": False, "content_reasons": note_reasons,
                      "rejected_reasons": _content_reason_codes(note_reasons)},
            diagnostics=[_diagnostic(
                "invalid_arguments", _content_problem(note_reasons) + ". Nothing was written.",
                recovery_tools=["memory_reconcile"], recovery_usage="")],
            next_tools=["memory_reconcile"], usage=""), []
    if status == "archived":
        if check_note:
            return server_impl._response("error", {"updated": False}, diagnostics=[_diagnostic(
                "invalid_arguments", "check_note does not apply to archival. Nothing was written.",
                recovery_tools=["memory_reconcile"], recovery_usage="")],
                next_tools=["memory_reconcile"], usage=""), []
        return None, []
    try:
        record_path = mem._contained_record_path(root, memory_id)
    except ValueError:
        return None, []
    record = mem.parse_memory_record(record_path) if record_path.is_file() else None
    if record is None:
        return None, []
    # A keep is any transition to active from a non-candidate status: the
    # same-status keep and a reactivation of a retired record. Promoting a
    # candidate is admission (249as) and needs neither the note nor the check.
    keep = status == "active" and record.get("status") != "candidate"
    if keep and not check_note:
        return server_impl._response("error", {"updated": False}, diagnostics=[_diagnostic(
            "memory_check_required",
            "A keep or reactivation of a record is a recorded check: pass a single-line check_note "
            "saying what you checked. Nothing was written.",
            recovery_tools=["memory_reconcile"],
            recovery_usage=f"memory_reconcile(memory_id={memory_id!r}, status='active', "
                           "check_note='checked <target>; lesson still holds')")],
            next_tools=["memory_reconcile"], usage=""), []
    if not check_note:
        return None, []
    resolution = mem.resolve_memory_refs(root, targets=record.get("target_refs") or [])
    if keep:
        unresolved = mem.revalidation_state(resolution)["unresolved"]
        if unresolved:
            # A stored ref that matches the content check is left out of the
            # response and only counted (the way _anchor_refusal withholds).
            shown = [entry for entry in unresolved
                     if not mem.forbidden_content_reasons({"ref": [entry["ref"]]})]
            hidden = len(unresolved) - len(shown)
            view = [{key: entry[key] for key in ("ref", "form", "state") if key in entry}
                    for entry in shown]
            named = "; ".join(f"target {entry['ref']!r} is {entry['state']}" for entry in shown)
            if hidden:
                named += ("; " if named else "") + (
                    f"{hidden} more withheld because the stored ref matched a forbidden pattern")
            return server_impl._response(
                "error", {"updated": False, "unresolved_targets": view,
                          **({"withheld_target_count": hidden} if hidden else {})},
                diagnostics=[_diagnostic(
                    "memory_target_unresolved",
                    "Refused: a keep needs every target to resolve in the current working tree; "
                    + named + ". Rewrite the record with the current path or retire it. "
                    "Nothing was written.",
                    recovery_tools=["memory_add", "memory_reconcile"],
                    recovery_usage=f"memory_reconcile(memory_id={memory_id!r}, status='stale', "
                                   "check_note='<what you found>')")],
                next_tools=["memory_add", "memory_reconcile"], usage=""), []
    decay = _memory_ranked(root, [record])[0][1]
    return None, list(decay.get("revalidation_reasons") or [])


def _memory_reconcile_response_locked(
    root: Path,
    memory_id: str,
    status: str,
    superseded_by: str = "",
    archive_reason: str = "",
    eligibility_confirmed: bool = False,
    retain_for_history: bool = False,
    check_note: str = "",
) -> dict[str, Any]:
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    check_note = str(check_note or "").strip()
    refusal, check_flags = _reconcile_check_refusal(
        root, mem, (memory_id or "").strip(), (status or "").strip(), check_note)
    if refusal is not None:
        return refusal
    # Fence BEFORE the status rewrite (delivery-review round 4): refuse if the
    # durable fence cannot be established. Token is writer-owned.
    _fence_token = _memory_fence(root)
    if _fence_token is None:
        return server_impl._response(
            "error", {"updated": False},
            diagnostics=[_diagnostic(
                "memory_state_unwritable",
                "Cannot establish the memory-state fence (memory-state.sqlite is "
                "unwritable). Refusing the reconcile so no process serves a stale advisory.",
                recovery_tools=["memory_reconcile"], recovery_usage="")],
            next_tools=["memory_search"], usage="",
        )
    try:
        try:
            normalized_status = (status or "").strip()
            if normalized_status == "archived":
                if not retain_for_history:
                    return server_impl._response("error", {"updated": False}, diagnostics=[_diagnostic(
                        "memory_retention_decision_required",
                        "Archival retains history. Set retain_for_history=true only after confirming this retired record remains historically important; otherwise use memory_purge.",
                        recovery_tools=["memory_purge"], recovery_usage="memory_purge(memory_id=..., reviewed=true)")],
                        next_tools=["memory_purge"], usage="")
                archived = mem.archive_memory_record(
                    root,
                    (memory_id or "").strip(),
                    reason=(archive_reason or "").strip(),
                    eligibility_confirmed=bool(eligibility_confirmed),
                )
                path = archived["archive_path"]
            else:
                archived = None
                path = mem.reconcile_memory_record(
                    root, (memory_id or "").strip(), normalized_status,
                    superseded_by=(superseded_by or "").strip(),
                    check_note=check_note,
                    checked_at=mem.check_timestamp() if check_note else "",
                    check_flags=check_flags,
                )
        except (FileNotFoundError, ValueError) as exc:
            return server_impl._response(
                "error", {"updated": False},
                diagnostics=[_diagnostic("memory_reconcile_failed", str(exc),
                                         recovery_tools=["memory_search"],
                                         recovery_usage="memory_search(include_history=True)")],
                next_tools=["memory_search"], usage="",
            )
    finally:
        _memory_finalize(root, _fence_token)
    changed_paths = [path]
    if archived:
        changed_paths.extend([
            root / mem.MEMORY_DIR / f"{(memory_id or '').strip()}.md",
            archived["register_path"],
        ])
    server_impl._trigger_background_index_refresh_for_paths(root, changed_paths)
    record = mem.parse_memory_record(path)
    decay = _single_decay(root, record)
    data = {
        "updated": True,
        "record": _memory_view(record, decay) if record else {"memory_id": memory_id},
    }
    if archived:
        data.update({
            "archived": True,
            "moved": archived["moved"],
            "no_op": archived["no_op"],
            "register_entry": _memory_view(archived["register_entry"], {}),
        })
    return server_impl._response(
        "ok",
        data,
        diagnostics=[],
        next_tools=["memory_search"],
        usage="memory_search(include_history=True)",
    )


def memory_purge_response(root: Path, memory_id: str, reviewed: bool = False,
                          eligibility_confirmed: bool = False) -> dict[str, Any]:
    """Permanently purge one reviewed, non-historic retired memory record."""
    import wf_server.server_impl as server_impl
    if not reviewed:
        return server_impl._response("error", {"purged": False}, diagnostics=[_diagnostic(
            "memory_purge_requires_review", "Purge is irreversible. Review the record and call again with reviewed=true.",
            recovery_tools=["memory_search"], recovery_usage="memory_search(include_history=True)")],
            next_tools=["memory_search"], usage="")
    mem = _memory_mod()
    with server_impl.project_state_publication_lock(root):
        fence = _memory_fence(root)
        if fence is None:
            return server_impl._response("error", {"purged": False}, diagnostics=[_diagnostic(
                "memory_state_unwritable", "Cannot establish the memory-state fence.")],
                next_tools=["memory_purge"], usage="")
        try:
            # Preserve source-event finality before removing its only corpus
            # record. The compact hash-only disposition lives in one
            # repo-visible file outside the indexed memory corpus, so it
            # survives index rebuilds and fresh clones. Refuse purge if that
            # write cannot be made: deletion must never make finalized history
            # eligible for proposal again.
            validated_id = mem.validate_memory_id(memory_id)
            _source_path, source = mem.resolve_purge_memory_source(
                root,
                validated_id,
                eligibility_confirmed=eligibility_confirmed,
            )
            if source is not None:
                source_event = str(source.get("source_event") or "").strip()
                if source_event:
                    disposition_path = mem.record_purged_source_event(root, source_event)
            result = mem.purge_memory_record(root, memory_id, eligibility_confirmed=eligibility_confirmed)
        except (FileNotFoundError, ValueError, OSError) as exc:
            return server_impl._response("error", {"purged": False}, diagnostics=[_diagnostic(
                # Wave 1zls7 (1zodv): path-free; an OSError renders its class,
                # errno name and repository-relative filename only.
                "memory_purge_failed", path_free_exception_text(exc, root, prefix_class=False),
                recovery_tools=["memory_purge", "memory_search"],
                recovery_usage=(
                    f"memory_purge(memory_id={memory_id!r}, reviewed=True)  # retry "
                    "the state-derived purge; inspect with memory_search(include_history=True)"
                ))], next_tools=["memory_purge", "memory_search"], usage="")
        finally:
            _memory_finalize(root, fence)
    server_impl._trigger_background_index_refresh_for_paths(root, [root / mem.MEMORY_ARCHIVE_MANIFEST])
    purge_data = {**result, "irreversible": True}
    if source is not None and source.get("source_event"):
        purge_data["disposition_path"] = str(disposition_path.relative_to(root).as_posix())
    return server_impl._response("ok", purge_data, diagnostics=[],
        next_tools=["memory_search"], usage="memory_search(include_history=True)")


def memory_consolidate_response(
    root: Path,
    mode: str = "dry_run",
    memory_ids: Optional[list[str]] = None,
    title: str = "",
    summary: str = "",
    reviewed: bool = False,
    eligibility_confirmed: bool = False,
    limit: int = 10,
    action_delta: str = "",
    validation_rationale: str = "",
) -> dict[str, Any]:
    """Preview or apply one small, explicitly reviewed memory consolidation.

    ``action_delta`` and ``validation_rationale`` apply only to ``create``:
    they are checked before the locked preflight and written on the
    replacement; ``dry_run`` ignores them.
    """
    import wf_server.server_impl as server_impl
    mem = _memory_mod()
    mode = str(mode or "dry_run").strip().lower()
    if mode not in {"dry_run", "create"}:
        return server_impl._response("error", {"mode": mode}, diagnostics=[_diagnostic(
            "invalid_arguments", "mode must be dry_run or create")],
            next_tools=["memory_consolidate"], usage="")
    try:
        group_limit = max(1, min(int(limit), MEMORY_CONSOLIDATE_GROUP_CAP))
    except (TypeError, ValueError):
        group_limit = MEMORY_CONSOLIDATE_GROUP_CAP
    records = mem.load_memory_records(root, statuses=("active", "candidate"))
    groups: dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]] = {}
    for record in records:
        targets = tuple(sorted(set(record.get("target_refs") or [])))
        if targets:
            groups.setdefault((str(record.get("kind") or ""), targets), []).append(record)
    proposals: list[dict[str, Any]] = []
    skipped_groups: list[dict[str, Any]] = []
    for (kind, targets), members in sorted(groups.items()):
        members.sort(key=lambda item: item["memory_id"])
        if len(members) < 2:
            if len(skipped_groups) < group_limit:
                skipped_groups.append({
                    "kind": kind,
                    "targets": list(targets),
                    "memory_ids": [item["memory_id"] for item in members],
                    "reason": "fewer_than_two_related_records",
                })
            continue
        selected_members = members[:MEMORY_CONSOLIDATE_MEMBER_CAP]
        source_views = []
        for item in selected_members:
            source_summary = str(item.get("summary") or "")
            source_views.append({
                "memory_id": item["memory_id"],
                "title": item.get("title"),
                "kind": item.get("kind"),
                "status": item.get("status"),
                "summary": source_summary[:MEMORY_SUMMARY_EXCERPT_CHARS],
                "summary_truncated": len(source_summary) > MEMORY_SUMMARY_EXCERPT_CHARS,
                "evidence_refs": list(item.get("evidence_refs") or []),
                "target_refs": list(item.get("target_refs") or []),
            })
        proposed_summary = " ".join(
            str(item.get("summary") or "").strip() for item in selected_members
        ).strip()[:MEMORY_SUMMARY_EXCERPT_CHARS]
        proposals.append({
            "memory_ids": [item["memory_id"] for item in selected_members],
            "kind": kind, "targets": list(targets),
            "sources": source_views,
            "proposed_title": f"Consolidated {kind.replace('_', ' ')} playbook",
            "proposed_summary": proposed_summary,
            "total_members": len(members),
            "remaining_count": max(0, len(members) - len(selected_members)),
            "truncated": len(members) > len(selected_members),
            "requires_reviewed_apply": True,
        })
    groups_total = len(proposals)
    proposals = proposals[:group_limit]
    preview_data = {
        "mode": mode,
        "groups": proposals,
        "groups_total": groups_total,
        "groups_returned": len(proposals),
        "groups_omitted": max(0, groups_total - len(proposals)),
        "member_cap": MEMORY_CONSOLIDATE_MEMBER_CAP,
        "skipped_groups": skipped_groups,
        "skipped": "Only same-kind records with identical canonical targets are grouped.",
    }
    if mode == "dry_run":
        return server_impl._response("dry_run", preview_data,
            diagnostics=[], next_tools=["memory_consolidate"],
            usage="memory_consolidate(mode='create', memory_ids=[...], title=..., summary=..., reviewed=True)")
    selected = [str(item or "").strip() for item in (memory_ids or [])]
    match = next((item for item in proposals if item["memory_ids"] == sorted(selected)), None)
    if match is None or not reviewed or not title.strip() or not summary.strip():
        return server_impl._response("error", preview_data, diagnostics=[_diagnostic(
            "memory_consolidation_requires_review", "Select one previewed group and supply title, summary, and reviewed=true.",
            recovery_tools=["memory_consolidate"], recovery_usage="memory_consolidate(mode='dry_run')")],
            next_tools=["memory_consolidate"], usage="memory_consolidate(mode='dry_run')")
    action_delta, validation_rationale, refusal = _rationale_inputs_refusal(
        action_delta, validation_rationale, "memory_consolidate")
    if refusal is not None:
        return refusal
    source_snapshots: dict[str, bytes] = {}
    manifest_path = root / mem.MEMORY_ARCHIVE_MANIFEST
    manifest_before: Optional[bytes] = None
    replacement_path: Optional[Path] = None
    replacement_id = ""
    archived: list[dict[str, Any]] = []
    rollback_completed = False
    with server_impl.project_state_publication_lock(root):
        fence = _memory_fence(root)
        if fence is None:
            return server_impl._response("error", {"updated": False}, diagnostics=[_diagnostic(
                "memory_state_unwritable", "Cannot establish the memory-state fence." )],
                next_tools=["memory_consolidate"], usage="")
        try:
            # Re-check the previewed group under the mutation lock before the
            # replacement or any source status changes. In particular, a
            # protected-kind refusal must be byte-pure instead of leaving a
            # replacement plus a partially superseded group.
            for memory_id in match["memory_ids"]:
                source_path = root / mem.MEMORY_DIR / f"{memory_id}.md"
                source = mem.parse_memory_record(source_path)
                if source is None:
                    raise ValueError(f"{memory_id}: memory record is missing or malformed")
                if source.get("status") not in {"active", "candidate"}:
                    raise ValueError(f"{memory_id}: source status changed; preview again")
                if str(source.get("kind") or "") != match["kind"] or sorted(
                    set(source.get("target_refs") or [])
                ) != match["targets"]:
                    raise ValueError(f"{memory_id}: consolidation group changed; preview again")
                archive_path = root / mem.MEMORY_ARCHIVE_DIR / f"{memory_id}.md"
                if archive_path.exists():
                    raise ValueError(f"{memory_id}: archive body already exists")
                if source.get("kind") in mem.ARCHIVE_PROTECTED_KINDS and not eligibility_confirmed:
                    raise ValueError(
                        f"{memory_id}: {source['kind']} is protected; set "
                        "eligibility_confirmed=true only after current review"
                    )
                source_snapshots[memory_id] = source_path.read_bytes()
            manifest_before = manifest_path.read_bytes() if manifest_path.is_file() else None
            evidence = [f"consolidated from {item}" for item in match["memory_ids"]]
            added = _memory_add_response_locked(
                root,
                match["kind"],
                summary.strip(),
                evidence,
                match["targets"],
                title=title.strip(),
                status="active",
                supersedes=match["memory_ids"][0],
                _lock_held=True,
                _action_delta=action_delta,
                _validation_rationale=validation_rationale,
                _defer_index_refresh=True,
            )
            if added.get("status") != "ok":
                return server_impl._response(
                    "error",
                    {"updated": False},
                    diagnostics=list(added.get("diagnostics") or []),
                    next_tools=["memory_consolidate"],
                    usage="memory_consolidate(mode='dry_run')",
                )
            replacement_id = str(added["data"]["record"]["memory_id"])
            replacement_path = root / mem.MEMORY_DIR / f"{replacement_id}.md"
            for memory_id in match["memory_ids"]:
                mem.reconcile_memory_record(root, memory_id, "superseded", superseded_by=replacement_id)
                archived.append(mem.archive_memory_record(root, memory_id,
                    reason=f"consolidated into {replacement_id}",
                    eligibility_confirmed=eligibility_confirmed))
        except (ValueError, FileNotFoundError, FileExistsError, OSError, RuntimeError) as exc:
            rollback_error = ""
            try:
                if replacement_path is not None and _rollback_member_present(replacement_path):
                    replacement_path.unlink()
                for source_id, content in source_snapshots.items():
                    archive_path = root / mem.MEMORY_ARCHIVE_DIR / f"{source_id}.md"
                    if _rollback_member_present(archive_path):
                        archive_path.unlink()
                    active_path = root / mem.MEMORY_DIR / f"{source_id}.md"
                    active_path.parent.mkdir(parents=True, exist_ok=True)
                    active_path.write_bytes(content)
                if manifest_before is None:
                    if _rollback_member_present(manifest_path):
                        manifest_path.unlink()
                else:
                    manifest_path.parent.mkdir(parents=True, exist_ok=True)
                    manifest_path.write_bytes(manifest_before)
                rollback_completed = True
            except OSError as rollback_exc:
                # Wave 1zls7 (1zodv): path-free, like memory_purge_failed.
                rollback_error = (
                    "; rollback incomplete: "
                    + path_free_exception_text(rollback_exc, root, prefix_class=False)
                )
            return server_impl._response("error", {
                "updated": False,
                "rollback_completed": rollback_completed,
                "replacement_id": replacement_id or None,
            }, diagnostics=[_diagnostic(
                "memory_consolidation_failed",
                f"{path_free_exception_text(exc, root, prefix_class=False)}{rollback_error}", recovery_tools=["memory_consolidate"], recovery_usage="memory_consolidate(mode='dry_run')")],
                next_tools=["memory_consolidate"], usage="")
        finally:
            _memory_finalize(root, fence)
    changed = [replacement_path, *(item["archive_path"] for item in archived), manifest_path]
    server_impl._trigger_background_index_refresh_for_paths(root, changed)
    return server_impl._response("ok", {"updated": True, "replacement_id": replacement_id,
        "archived_ids": match["memory_ids"]}, diagnostics=[], next_tools=["memory_search"],
        usage="memory_search(include_history=True)")


def wf_memory_eval_response(root: Path, index: Optional[server_impl.WaveIndex] = None) -> dict[str, Any]:
    """Curated memory-retrieval measurement for the configured repository.

    Wave 1tgws: the curated pass is a cross-project capability, so it is
    reachable through the tool surface rather than only a checked-out script.
    It measures the CONFIGURED root — like every other tool, and per the
    allowed-roots safety rule, the caller does not name a target directory.
    Aggregate-only by construction: the engine's report carries metrics,
    kind/status counts, a fingerprint, and a non-qualification notice, never
    record bodies or ids. Self-summary probes cannot authorize adoption.

    Wave 245na: ``index`` is the shared handler index, the same object the
    ``memory_search`` handler passes, so the production arm measures the
    production path. ``None`` lets the engine construct ``WaveIndex(root)``.
    """
    import wf_server.server_impl as server_impl
    target = root
    evaluator = server_impl._load_script("memory_eval")
    report = evaluator.run_curated(target, index=index)
    available = bool(report.get("available"))
    diagnostics: list[dict[str, Any]] = []
    if not available:
        diagnostics.append({
            "code": "curated_pass_unavailable",
            "message": (
                "the curated corpus pass could not run: "
                f"{report.get('unavailable_reason') or 'semantic backend or corpus unavailable'}. "
                "Build the index (index_build) and ensure the repository has "
                "memory records, then retry."
            ),
            "recovery_tools": ["index_build", "index_health", "memory_search"],
            "recovery_usage": "index_health()",
        })
    return {
        "status": "ok",
        "data": {"root": str(target), **report},
        "diagnostics": diagnostics,
        "next_tools": ["memory_search", "memory_brief"],
        "usage": "memory_search(query='...')",
    }

