"""Review-policy normalization, selection, receipts, and carrier authority.

This module is deliberately stdlib-only.  Lifecycle handlers, docs lint,
upgrade, rendering, and tests consume the same vocabulary rather than keeping
parallel mode, trigger, or carrier lists.
"""

from __future__ import annotations

import hashlib
import json
import posixpath
import stat
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping
from urllib.parse import unquote

import change_doc_checklist
from gardener_metadata import _fenced_line_flags, canonical_review_policy_body
import gardener_metadata
import record_paths  # record roots (wave 1y0gz)
import vocabulary_profile  # lifecycle prompt names (wave 1zyb4)

# Captured with the imported normalizer, rather than re-reading mutable source
# when an old snapshot is opened later in this process.
# Read through the module's loader so a zipped framework imports too: under
# zipimport ``__file__`` lies inside the archive and has no filesystem bytes.
_NORMALIZER_SIGNATURE = hashlib.sha256(
    gardener_metadata.__loader__.get_data(gardener_metadata.__file__)
    + change_doc_checklist.__loader__.get_data(change_doc_checklist.__file__)
).hexdigest()
_REVIEW_CONTEXT_MAX_DOCUMENTS = 128
_REVIEW_CONTEXT_MAX_SECTIONS = 512


def normalizer_signature() -> str:
    return _NORMALIZER_SIGNATURE


def normalized_review_text(raw: bytes | str) -> str:
    body = raw.encode("utf-8") if isinstance(raw, str) else raw
    return canonical_review_policy_body(body).decode("utf-8")


def build_review_context(changes: Mapping[str, bytes | str]) -> dict[str, Any]:
    """Optional fingerprints only: never an input to receipt identity."""
    documents = []
    for change_id, body in sorted(changes.items()):
        raw = body.encode("utf-8") if isinstance(body, str) else body
        lines = normalized_review_text(raw).splitlines(keepends=True)
        visible = change_doc_checklist.comment_visible_lines(lines, tracking_fences=True)
        flags = _fenced_line_flags(visible)
        starts = [(0, "Preamble", "preamble")]
        seen = set()
        ambiguous = False
        fence = None
        for index, line in enumerate(visible):
            fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line.rstrip("\r\n"))
            if fence_match:
                marker = fence_match[1]
                if fence is None:
                    fence = marker
                elif marker[0] == fence[0] and len(marker) >= len(fence) and not fence_match[2].strip():
                    fence = None
            # Setext boundaries are retained in their containing section, but
            # cannot safely be presented as independently matched headings.
            if not flags[index] and re.fullmatch(r" {0,3}(?:=+|-+)[ \t]*[\r\n]*", line) and index and lines[index - 1].strip():
                ambiguous = True
            match = re.match(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$", line)
            if not match or flags[index]:
                continue
            heading = re.sub(r"[ \t]+#+[ \t]*$", "", match[2]).strip()
            key = f"h{len(match[1])}:{heading.casefold()}"
            if key in seen:
                ambiguous = True
            seen.add(key)
            starts.append((index, heading, key))
        ambiguous = ambiguous or fence is not None
        sections = []
        for position, (start, heading, key) in enumerate(starts):
            end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
            sections.append({"heading": heading, "key": key,
                             "sha256": hashlib.sha256("".join(lines[start:end]).encode("utf-8")).hexdigest()})
        documents.append({"change_id": change_id, "raw_sha256": hashlib.sha256(raw).hexdigest(),
                          "sections": sections, "ambiguous": ambiguous})
    return {"version": 1, "normalizer_sha256": normalizer_signature(), "documents": documents}


def _review_context_errors(context: object) -> tuple[str, ...]:
    bad = ("review_policy_receipt review_context is invalid or exceeds bounds",)
    sha = lambda value: isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None
    if (not isinstance(context, dict) or set(context) != {"version", "normalizer_sha256", "documents"}
            or type(context.get("version")) is not int or context["version"] != 1
            or not sha(context.get("normalizer_sha256"))):
        return bad
    documents = context["documents"]
    if not isinstance(documents, list) or len(documents) > _REVIEW_CONTEXT_MAX_DOCUMENTS:
        return bad
    seen = set()
    for document in documents:
        if (not isinstance(document, dict) or set(document) != {"change_id", "raw_sha256", "sections", "ambiguous"}
                or not isinstance(document.get("change_id"), str) or not 0 < len(document["change_id"]) <= 512
                or any(ord(char) < 32 for char in document["change_id"])
                or any(char in document["change_id"] for char in "/\\") or document["change_id"] in {".", ".."}
                or document["change_id"] in seen or not sha(document.get("raw_sha256"))
                or type(document.get("ambiguous")) is not bool):
            return bad
        seen.add(document["change_id"])
        sections = document["sections"]
        if not isinstance(sections, list) or not 1 <= len(sections) <= _REVIEW_CONTEXT_MAX_SECTIONS:
            return bad
        section_keys = set()
        for section in sections:
            if (not isinstance(section, dict) or set(section) != {"heading", "key", "sha256"}
                    or any(not isinstance(section.get(key), str) or not 0 < len(section[key]) <= 512
                           or any(ord(char) < 32 for char in section[key]) for key in ("heading", "key"))
                    or not sha(section.get("sha256"))):
                return bad
            if section["key"] in section_keys and not document["ambiguous"]:
                return bad
            section_keys.add(section["key"])
    return ()


def compare_receipt_sections(old: Mapping[str, Any], new: Mapping[str, Any]) -> dict[str, Any]:
    """Conservative, cumulative attribution; absent context never means no change."""
    contexts = [receipt.get("review_context") for receipt in (old, new)]
    if any(_review_context_errors(context) for context in contexts):
        return {"available": False, "limitations": ["Missing legacy or invalid section metadata; review full amended plans."], "documents": []}
    if contexts[0]["normalizer_sha256"] != contexts[1]["normalizer_sha256"] or contexts[1]["normalizer_sha256"] != normalizer_signature():
        return {"available": False, "limitations": ["Incompatible normalization; review full amended plans."], "documents": []}
    before, after = [{entry["change_id"]: entry for entry in context["documents"]} for context in contexts]
    documents = []
    limitations = []
    for change_id in sorted(before.keys() | after.keys()):
        left, right = before.get(change_id), after.get(change_id)
        status = "added" if left is None else "removed" if right is None else "changed"
        ambiguous = any(document and document["ambiguous"] for document in (left, right))
        if ambiguous:
            limitations.append(f"Ambiguous section boundaries in {change_id}; review full amended plan.")
            # Do not collapse duplicate keys into a map: every occurrence is
            # retained, with no claim that its counterpart can be identified.
            sections = [{"heading": section["heading"], "key": section["key"],
                         "status": "ambiguous", "side": side}
                        for side, document in (("before", left), ("after", right))
                        for section in (document or {}).get("sections", [])]
            documents.append({"change_id": change_id, "status": status,
                              "sections": sections, "ambiguous": True})
            continue
        a, b = [{section["key"]: section for section in (document or {}).get("sections", [])} for document in (left, right)]
        sections = []
        for key in sorted(a.keys() | b.keys()):
            if key not in a or key not in b or a[key]["sha256"] != b[key]["sha256"] or ambiguous:
                sections.append({"heading": (b.get(key) or a[key])["heading"], "key": key,
                                 "status": "added" if key not in a else "removed" if key not in b else "changed"})
        if sections or status != "changed" or ambiguous:
            documents.append({"change_id": change_id, "status": status, "sections": sections, "ambiguous": bool(ambiguous)})
    return {"available": not limitations, "limitations": limitations, "documents": documents}


DELIVERY_MODES = ("disabled", "targeted", "universal")
FRESH_INSTALL_DELIVERY_MODE = "targeted"
TARGETED_DEFAULT_COUNCIL_REDUCTION_MIN = 0.20
TARGETED_DEFAULT_LANE_REDUCTION_MIN = 0.15
REVIEW_POLICY_SCHEMA_VERSION = 1
# 6 -> 7: the canonicalizer gained carrier normalization (BOM, line endings,
# trailing newline, trailing whitespace outside a fence), a conditional
# `## Session Handoff` exclusion, an order-invariant `changes` payload, and
# whitespace-independent legacy lane matching. Bumped for the same reason 2 -> 3
# was: without it the permanent `events.jsonl` history cannot tell a plan edit
# apart from a canonicalization change. The re-digest happens either way -- every
# spec's canonical body moves -- so the only question the bump settles
# is whether the ledger can EXPLAIN why. One re-Prepare per readied-or-open wave;
# closed waves are untouched, because receipt-chain validation re-derives ids from
# the fields stored on each record.
# 7 -> 8: comment-aware heading boundaries change review scope.
# 8 -> 9 (wave 24jwg, change 24jwf): an explicit `cross_platform_changed: false`
# in one admitted text suppresses that text's bare OS-name tokens for the
# cross-platform trigger; the field is evaluated per text and unioned, so the
# same inputs can now yield a different receipt. One re-Prepare per readied-or-open wave.
REVIEW_POLICY_EVALUATOR_VERSION = 9
REVIEW_POLICY_RECEIPT_RECORD_TYPE = "review_policy_receipt"
REVIEW_POLICY_REPREPARE_MARKER = "review-policy-reprepare-required"
GENESIS_RECEIPT_PARENT = "genesis"

REVIEW_LANE_ORDER = (
    "code-reviewer",
    "qa-reviewer",
    "architecture-reviewer",
    "docs-contract-reviewer",
    "release-reviewer",
    "performance-reviewer",
    "security-reviewer",
)

RISK_TRIGGER_LANES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("code-reviewer", (".py", ".js", ".ts", ".go", ".rs", "src/", "framework/scripts/")),
    ("qa-reviewer", ("tests/",)),
    ("architecture-reviewer", ("docs/architecture", "docs/architecture.md")),
    ("docs-contract-reviewer", ("framework/seeds/", "docs/prompts/", "docs/specs/", "docs/architecture/contracts/")),
    ("release-reviewer", ("upgrade_wavefoundry.py", "build_pack.py")),
)

# Whole-document tokens used ONLY for a spec that declares no repo-relative
# targets in `## Serialization Points`. This is the migration bridge: an
# un-migrated plan keeps exactly the coverage it had, including the known false
# positives of prose scoring, until its author declares real targets and earns
# the precise roster above. It deliberately OMITS `security-reviewer` and
# `performance-reviewer`, whose retirement to request-only is a recorded decision
# that applies to declared and undeclared documents alike.
LEGACY_WHOLE_DOCUMENT_TRIGGER_LANES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("code-reviewer", ("-feat ", "-enh ", "-refactor ", ".py", ".js", ".ts", ".go", ".rs", "src/", "framework/scripts/")),
    ("qa-reviewer", ("-bug ", "tests/", "regression", "test harness", "fixture path")),
    ("architecture-reviewer", ("docs/architecture", "protocol boundary", "ownership change", "state machine", "public abi")),
    ("docs-contract-reviewer", ("framework/seeds/", "docs/prompts/", "docs/specs/", "docs/architecture/contracts/", "public contract")),
    ("release-reviewer", ("upgrade_wavefoundry.py", "build_pack.py", "release artifact", "distribution boundary")),
)

FULL_COUNCIL_TRIGGER_FIELDS = (
    "contract_or_required_ac_semantics_changed",
    "release_or_upgrade_changed",
    "trust_boundary_changed",
    "permission_boundary_changed",
    "architecture_or_ownership_changed",
    "cross_component_protocol_or_state_changed",
    "failure_or_readiness_semantics_changed",
    "cross_platform_changed",
)
FULL_COUNCIL_TRIGGER_TOKENS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("contract_or_required_ac_semantics_changed", ("required ac semantics", "public contract", "contract semantics")),
    ("release_or_upgrade_changed", ("upgrade boundary", "release boundary", "release artifact", "distribution boundary")),
    ("trust_boundary_changed", ("trust boundary", "security boundary", "privilege boundary")),
    ("permission_boundary_changed", ("permission boundary", "permission model", "access control boundary")),
    ("architecture_or_ownership_changed", ("architecture ownership", "ownership change", "architecture boundary")),
    ("cross_component_protocol_or_state_changed", ("cross-component protocol", "cross component protocol", "shared state protocol")),
    ("failure_or_readiness_semantics_changed", ("failure semantics", "readiness semantics", "fail-open", "fail-closed")),
    ("cross_platform_changed", ("cross-platform", "cross platform", "windows", "macos", "linux")),
)

RETIRED_LIFECYCLE_TOKENS = (
    "pre-implementation-review",
    "pre-implementation review gate",
    "pre-implementation gate reconciliation",
    "## pre-implementation gate",
    "continues with implementation-time and final review passes",
    "collect required review outputs for all admitted changes",
    "all review gates satisfied?",
    "reviewer and persona lanes with no shared dependencies run concurrently",
    "runs parallel reviewer lanes (those with no shared dependencies) concurrently",
    "reviewer loop",
    "fix and re-run reviewer",
    "blocking findings return the wave to implementation (level 2 loop)",
    "reviewers participate during implementation",
    "implement and review in one pass",
    "requires a structured `prepare-council` verdict line",
    "not sufficient for the lifecycle gate",
    "lifecycle gate only accepts that structured verdict",
    "`wf_prepare_wave` signals this step with `status: \"ready_for_council_review\"`",
    "verify that the prior prepare-council verdict was structured and machine-readable",
    "the recorded verdict must be a structured `prepare-council` line",
    "recorded verdict must be written back into `## review checkpoints` as a structured `prepare-council` line",
)

UPGRADE_POLICY_MARKER_BEGIN = "<!-- wavefoundry:review-policy-upgrade:begin -->"
UPGRADE_POLICY_MARKER_END = "<!-- wavefoundry:review-policy-upgrade:end -->"
UPGRADE_POLICY_BLOCK = f"""{UPGRADE_POLICY_MARKER_BEGIN}
## Versioned review-policy and bridge recovery

Upgrade maps legacy review enablement to the current default: enabled projects become
`enabled=true, delivery_mode=targeted`; disabled projects become
`enabled=false, delivery_mode=disabled`. The structured upgrade result reports the
selected delivery mode. Every non-closed declared wave is marked for re-Prepare when
the migration changes the policy (a no-op migration marks nothing); closed wave
Markdown and ledgers remain immutable. After the upgrade reload—or a
restart when `runner_stale` or cutover requires one—check from a fresh turn. If the
catalog remains stale, reconnect MCP, then restart as the final fallback. Once current,
use `wf_list_waves` for compact wave metrics and `memory_brief` for the active-memory
budget, any consolidation candidates and the `revalidation` counts. Recommend the
public **Review memories** shortcut (alias **Memory review**) when `memory_brief`
reports `curation_required=true`, returns consolidation candidates, reports
`revalidation.target_unresolved` or `revalidation.target_churn` above zero, or
reports `revalidation.churn_available=false`; state those counts in the
recommendation. Upgrade never auto-curates or
purges memory.

Every upgrade also reconciles shortcut discovery merge-safely: ensure the canonical
**Review memories** entry exists in `AGENTS.md` and `docs/prompts/index.md`, and ensure
`docs/prompts/prompt-surface-manifest.json` contains exactly the canonical shortcut
`Review memories` for `docs/prompts/memory-review.prompt.md` (the alias stays in the
human-readable surfaces). Preserve project-authored additions and prose outside the
framework-owned regions; never replace an entire discovery surface to add this entry. While
`.wavefoundry/upgrade-in-progress.json` exists, lifecycle, review-evidence,
context-efficiency, memory, docs, and index publication is blocked until the owning
upgrade continuation completes; memory curation has no checkpoint exemption.

Feature packs carry integer `upgrade_protocol_version` and
`minimum_runner_protocol`. `upgrade_protocol_invalid` means the pack is missing,
malformed, import-incomplete, or incompatible and is refused before extraction.
`bridge_release_required` means the installed protocol-1 runner must not extract the
feature. Use the same single matching `wavefoundry-<version>.zip` release package.
The agent stops the dashboard, disconnects/stops every Wavefoundry MCP server for
the repository, and leaves the current host session idle; it then runs the exact
`command_argv` through its ordinary non-MCP shell. No operator-entered terminal
command is required. The package records that confirmation, verifies both embedded
archives, swaps only
`.wavefoundry/framework/`, and immediately executes the hash-bound feature hop.
Fully restart every attached host and follow the package's structured recovery result;
retry or resume any retained failed phase until the checkpoint reaches terminal cleanup.
An already-loaded protocol-1 MCP wrapper predates the current response cap and cannot
be changed by the incoming pack. Its compact bridge JSON is emitted last; if the host
rejects or truncates that one legacy response, the agent uses its ordinary shell to
detect and execute the single installed package after Wavefoundry services stop. The
operator still does not copy or type a terminal command.
{UPGRADE_POLICY_MARKER_END}"""

REVIEW_POLICY_SURFACE_MARKER_BEGIN = "<!-- wavefoundry:review-policy:begin -->"
REVIEW_POLICY_SURFACE_MARKER_END = "<!-- wavefoundry:review-policy:end -->"
# Wave 1zyb4 (1zxnw): the lifecycle prompt paths and the title-case names in
# these blocks follow the vocabulary profile; the defaults are unchanged.
_prepare_doc = vocabulary_profile.prompt_doc("prepare-wave")
_review_doc = vocabulary_profile.prompt_doc("review-wave")
_close_doc = vocabulary_profile.prompt_doc("close-wave")
_implement_doc = vocabulary_profile.prompt_doc("implement-wave")
_create_doc = vocabulary_profile.prompt_doc("create-wave")
_agent_review_doc = vocabulary_profile.agent_prompt_doc("review-wave")
_PREPARE_TITLE = vocabulary_profile.shortcut_title("prepare-wave")

TOOL_CONTRACT = "docs/architecture/contracts/mcp-tool-surface.md"
LEGACY_TOOL_CONTRACT = "docs/specs/mcp-tool-surface.md"
TOOL_CONTRACT_PATHS = (TOOL_CONTRACT, LEGACY_TOOL_CONTRACT)


_CONTRACT_TARGET = re.compile(
    r"docs/(?:architecture/contracts/|specs/(?!changes/))(?:[^/]+/)*"
    r"[a-z0-9]{5,6}-contract [a-z0-9]+(?:-[a-z0-9]+)*\.md"
)


def tool_contract_candidates(root: Path) -> tuple[str, ...]:
    """Find the exact MCP boundary in either collection, including ID filenames."""
    candidates = []
    from path_containment import contained_path

    for default in TOOL_CONTRACT_PATHS:
        collection = root / Path(default).parent
        if contained_path(root, Path(default).parent, refuse_symlink_components=True) is None:
            raise RuntimeError(f"{default}: unsafe or unreadable contract collection")
        pending = [collection]
        while pending:
            directory = pending.pop()
            try:
                children = list(directory.iterdir())
            except (FileNotFoundError, NotADirectoryError):
                if directory == collection:
                    continue
                raise
            for path in children:
                rel = path.relative_to(root).as_posix()
                if rel == "docs/specs/changes":
                    continue
                mode = path.lstat().st_mode
                if stat.S_ISDIR(mode):
                    pending.append(path)
                elif path.name == "mcp-tool-surface.md" or (
                    path.name.endswith(" mcp-tool-surface.md") and _CONTRACT_TARGET.fullmatch(rel)
                ):
                    if not stat.S_ISREG(mode):
                        raise RuntimeError(f"{rel}: expected a regular MCP tool contract")
                    candidates.append(rel)
    return tuple(sorted(candidates))


def active_tool_contract(root: Path) -> str | None:
    """The old two-page deferred migration has a known owner. Never guess otherwise."""
    paths = tool_contract_candidates(root)
    if set(paths) == set(TOOL_CONTRACT_PATHS):
        return LEGACY_TOOL_CONTRACT
    if len(paths) > 1:
        raise ValueError(f"ambiguous MCP tool contract: {', '.join(paths)}")
    return paths[0] if paths else None


def _assessment_handoff(phase: str, when: str) -> str:
    return f"""At {when}, read the current `docs/workflow-config.json`.
Run **{phase}** and **Report** under **Honest assessment pilot** in
seed 180 (`.wavefoundry/framework/seeds/180-*.prompt.md`) only if
`honest_account_check` is the JSON boolean `true`.
Otherwise skip the pilot without a note or question."""


_COMPLETION_GUIDANCE = """Record test observations, repair progress, evidence locations, retries and
completion notes in the canonical `## Progress Log`. For session continuity,
use the standalone `docs/agents/session-handoff.md`. Leave the spec's `## Session Handoff` unchanged
during routine updates. Editing that section can invalidate readiness approval.
Keep weighed plan choices and material decisions in `## Decision Log`."""

REVIEW_POLICY_SURFACE_BLOCKS = {
    _prepare_doc: f"""## Review-policy readiness

{_PREPARE_TITLE} is the single readiness authority. It evaluates the configured
`wave_review.delivery_mode`, records the review-policy receipt, and requires a
re-Prepare whenever policy inputs change before implementation.
Prepare reports the original approval and receipts for each covered readiness key.
Request another independent review for each key that still requires action.

Editing the digest canonicalizer is itself a policy-input change, and it moves
every spec at once. `canonical_review_policy_body` and its
normalizers decide what the digest sees, so changing them re-digests the whole
repository and lapses every readiness approval in every open wave without a
single document being edited. Expect one re-Prepare per open wave, disclose it
in the spec, and avoid making the edit while waves are readied but
unclosed without saying so.""",
    _review_doc: f"""## Review-policy delivery

{_assessment_handoff("Delivery review", "each delivery verdict, including clean or withheld reviews")}

{vocabulary_profile.shortcut_title("review-wave")} consumes the shared delivery evaluator selected by the current
review-policy receipt. After a repair, search the same root cause and adjacent
repair class before focused reverification; broaden review only when a
load-bearing boundary changed.

When the roster requires `docs-contract-reviewer`, follow seed 007. Brief an
independent reviewer with the project’s designated instructions and existing
role first. If neither exists, use the complete installed
`.wavefoundry/framework/seeds/241-docs-contract-reviewer.prompt.md` without
writing to the reviewed tree. Report conflicting mappings or unusable sources
and leave the lane outstanding. Only the coordinator records results under
seed 209. A TechDocs page check cannot satisfy this lane.

{_COMPLETION_GUIDANCE} A change to scope, requirements, acceptance, task meaning,
priority, review targets or authority must amend its owning digested section
before or with narration. The log may link or summarize that edit, never
substitute for it; material edits require the existing re-Prepare and affected
readiness approval steps. Legitimate material decision receipt rotation is
intentional.

For example, "Reran tests on Windows; repair passed" is Progress Log narration.
Changing who may approve a release artifact amends Requirements and any owning
review targets or authority section, with a weighed design choice in Decision
Log when needed. Review the owning amendment and its affected approvals.
Guidance and existing review enforce this discipline; they do not automatically
discover semantic amendments hidden only in narration. Use the canonical heading;
unsupported or ambiguous Progress Log headings may remain digested.""",
    _close_doc: f"""## Review-policy closure

{_assessment_handoff("Whole-wave close", "operator-authorized whole-wave close before the mutation")}

{vocabulary_profile.shortcut_title("close-wave")} consumes the same shared delivery evaluator and current
`wave_review.delivery_mode`; it performs closure-only delta checks and does not
recompute a parallel review policy.""",
    _implement_doc: f"""## Review-policy implementation

{_assessment_handoff("Implementation", "implementation completion before review")}

{_PREPARE_TITLE} is the single readiness authority. Implementation consumes the
current shared delivery evaluator and never recreates a separate readiness
review gate.

{_COMPLETION_GUIDANCE} Before or with
narration, amend the owning digested section for a change to scope, requirements,
acceptance, task meaning, priority, review targets or authority; the log may link
or summarize that edit, never substitute for it. Follow the existing re-Prepare
and affected readiness approval rules. Legitimate material decision receipt
rotation is intentional.

For example, "Reran tests on Windows; repair passed" belongs in Progress Log.
Changing who may approve a release artifact amends Requirements and any owning
review targets or authority section, with a weighed design choice in Decision
Log when needed. Guidance and existing review enforce authoring discipline;
they do not automatically discover semantic amendments hidden only in narration.
Use the canonical heading; unsupported or ambiguous Progress Log headings may
remain digested.

### Codex patch-write instructions

Treat `apply_patch` as a write regardless of wrapper spelling, including
`tools.apply_patch` inside `functions.exec`. Before invoking a patch, establish
all intended write paths from `*** Add File:`, `*** Update File:`,
`*** Delete File:` and `*** Move to:` headers. A move writes both the Update
source and Move-to destination; inspect and authorize both paths. For example,
`*** Update File: src/old.py` followed by `*** Move to: src/new.py` requires
both `src/old.py` and `src/new.py` to pass the existing stage gate and applicable
approval policy. Add and Delete destinations require the same checks.

Honor the repository stage gate and existing seed/framework approval policy
before invocation, including `seed_edit_allowed` and `framework_edit_allowed`
where applicable. Stop when intended write paths cannot be established. A patch
executed through a shell remains a write under these instructions.

This guidance reaches the profile-resolved Implement wave prompt through its
existing managed policy region and the `wf-implement-wave` skill pointer. It is
workflow-scoped instruction delivery, without native Codex enforcement or proof
of agent adherence. It does not automatically refresh existing root AGENTS,
universal startup instructions or single-change workflows.""",
    _agent_review_doc: """## Review-policy repair guidance

Use the shared delivery evaluator. After a repair, check the same root cause
and adjacent repair class before focused reverification; broaden review only
when a load-bearing boundary changed.""",
    "docs/prompts/council-review.prompt.md": """## Review-policy council phases

Council approval is phase-scoped: the readiness council and delivery council
record independent current approval_phase evidence.""",
    "docs/references/project-overview.md": """## Review-policy baseline

Wave delivery follows the configured review policy and its current
`delivery_mode`.""",
    "docs/contributing/build-and-verification.md": """## Review-policy release baseline

Release verification consumes the current review policy and preserves the
documented protocol bridge boundary.""",
    "docs/contributing/review-and-evals.md": """## Review-policy evidence baseline

The review policy requires phase-scoped integrity evidence. After repair,
check the same root cause and adjacent repair class before focused repair
reverification.""",
    "docs/contributing/lifecycle-overview.md": """## Review-policy lifecycle baseline

The review policy records phase-scoped approval_phase evidence separately for
readiness and delivery.""",
    **dict.fromkeys(TOOL_CONTRACT_PATHS, """## Review-policy tool baseline

Typed review tools preserve the current policy receipt, phase-scoped
approval_phase evidence, and evidence-integrity checks."""),
    "docs/references/dashboard-adapter-model.md": """## Review-policy dashboard baseline

Dashboard review state projects the current review-policy receipt rather than
deriving a parallel policy.""",
}

# Production docs lint consumes these anchors for every registered carrier.
# Each obligation is a semantic one-of set, not a byte-exact copy of prose.
REVIEW_POLICY_OBLIGATION_ANCHORS: dict[str, tuple[str, ...]] = {
    "policy": ("delivery_mode", "review policy", "review-policy"),
    "receipt": ("policy receipt", "review-policy receipt"),
    "reprepare": ("re-prepare", "reprepare"),
    "shared_evaluator": ("shared delivery evaluator", "review wave"),
    "repair_census": ("same root cause", "repair class", "focused repair"),
    "closure_only": ("closure-only", "closure only"),
    "policy_migration": ("delivery_mode", "review-policy"),
    # Wave 1zyb4 (1zxnw): tier-neutral, so no profile is needed to check it.
    "single_prepare": ("is the single readiness authority", "prepare is the single"),
    "phase_currency": ("approval_phase", "readiness council", "delivery council"),
    "bridge": ("bridge",),
    "integrity": ("integrity",),
    "phase": ("approval_phase", "phase-scoped", "readiness council"),
    "dashboard_policy": ("policy receipt", "review-policy"),
    "executable_review": ("wave:executable-review-evidence",),
}

@dataclass(frozen=True)
class ReviewPolicyCarrier:
    source: str
    destination: str
    owner: str
    obligations: tuple[str, ...]
    conditional_existing: bool = False
    create_if_missing: bool = True


DOCS_CONTRACT_ROLE = "docs/agents/docs-contract-reviewer.md"
DOCS_CONTRACT_SEED = "241-docs-contract-reviewer.prompt.md"
_DOCS_CONTRACT_SEED_PATH = f".wavefoundry/framework/seeds/{DOCS_CONTRACT_SEED}"


REVIEW_POLICY_CARRIER_REGISTRY = (
    ReviewPolicyCarrier("lifecycle:prepare-wave.prompt.md", _prepare_doc, "renderer", ("policy", "receipt", "reprepare")),
    ReviewPolicyCarrier("lifecycle:review-wave.prompt.md", _review_doc, "renderer", ("policy", "shared_evaluator", "repair_census")),
    ReviewPolicyCarrier("lifecycle:close-wave.prompt.md", _close_doc, "renderer", ("policy", "shared_evaluator", "closure_only")),
    ReviewPolicyCarrier("seed:160", "docs/prompts/upgrade-wavefoundry.prompt.md", "lifecycle_reconciler", ("policy_migration", "reprepare", "bridge")),
    ReviewPolicyCarrier("baseline:implement", _implement_doc, "lifecycle_reconciler", ("single_prepare", "shared_evaluator")),
    ReviewPolicyCarrier("baseline:review", _review_doc, "lifecycle_reconciler", ("shared_evaluator", "repair_census")),
    ReviewPolicyCarrier("baseline:agent-review", _agent_review_doc, "lifecycle_reconciler", ("shared_evaluator", "repair_census")),
    ReviewPolicyCarrier("baseline:council", "docs/prompts/council-review.prompt.md", "lifecycle_reconciler", ("phase_currency",)),
    ReviewPolicyCarrier("baseline:prepare", _prepare_doc, "lifecycle_reconciler", ("single_prepare", "receipt")),
    # Portable policy prose is framework-owned only inside marker-bounded
    # regions. The companion direct_docs rows below remain the file-wide
    # validation authority for project-authored content.
    ReviewPolicyCarrier("policy-baseline:implement", _implement_doc, "renderer", ()),
    ReviewPolicyCarrier("policy-baseline:agent-review", _agent_review_doc, "renderer", ()),
    ReviewPolicyCarrier("policy-baseline:council", "docs/prompts/council-review.prompt.md", "renderer", ()),
    ReviewPolicyCarrier("docs/references/project-overview.md", "docs/references/project-overview.md", "direct_docs", ("policy",), True, False),
    ReviewPolicyCarrier("policy-baseline:project-overview", "docs/references/project-overview.md", "renderer", (), True, False),
    ReviewPolicyCarrier("docs/contributing/build-and-verification.md", "docs/contributing/build-and-verification.md", "direct_docs", ("policy", "bridge"), True, False),
    ReviewPolicyCarrier("policy-baseline:build-and-verification", "docs/contributing/build-and-verification.md", "renderer", (), True, False),
    ReviewPolicyCarrier("docs/contributing/review-and-evals.md", "docs/contributing/review-and-evals.md", "direct_docs", ("policy", "integrity", "phase", "repair_census"), True, False),
    ReviewPolicyCarrier("policy-baseline:review-and-evals", "docs/contributing/review-and-evals.md", "renderer", (), True, False),
    ReviewPolicyCarrier("docs/contributing/lifecycle-overview.md", "docs/contributing/lifecycle-overview.md", "direct_docs", ("policy", "phase"), True, False),
    ReviewPolicyCarrier("policy-baseline:lifecycle", "docs/contributing/lifecycle-overview.md", "renderer", (), True, False),
    *(carrier for path in TOOL_CONTRACT_PATHS for carrier in (
        ReviewPolicyCarrier(path, path, "direct_docs", ("receipt", "integrity", "phase"), True, False),
        ReviewPolicyCarrier("policy-baseline:mcp-tool-surface", path, "renderer", (), True, False),
    )),
    ReviewPolicyCarrier("docs/agents", "docs/agents", "direct_docs", ("policy", "repair_census"), True, False),
    ReviewPolicyCarrier("docs/references/dashboard-adapter-model.md", "docs/references/dashboard-adapter-model.md", "direct_docs", ("dashboard_policy",), True, False),
    ReviewPolicyCarrier("policy-baseline:dashboard-adapter", "docs/references/dashboard-adapter-model.md", "renderer", (), True, False),
    ReviewPolicyCarrier("211-investigator.prompt.md", "docs/agents/investigator.md", "renderer", ("executable_review",), False, False),
    ReviewPolicyCarrier("239-qa-reviewer.prompt.md", "docs/agents/qa-reviewer.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("214-architecture-reviewer.prompt.md", "docs/agents/architecture-reviewer.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("212-performance-reviewer.prompt.md", "docs/agents/performance-reviewer.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("221-code-reviewer.prompt.md", "docs/agents/code-reviewer.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("213-security-reviewer.prompt.md", "docs/agents/security-reviewer.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier(DOCS_CONTRACT_SEED, DOCS_CONTRACT_ROLE, "renderer", ("executable_review",), True, False),
    ReviewPolicyCarrier("050-agent-entry-surface-bootstrap.prompt.md", "docs/agents/release-reviewer.md", "renderer", ("executable_review",), True, False),
    ReviewPolicyCarrier("225-red-team.prompt.md", "docs/agents/specialists/red-team.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("216-reality-checker.prompt.md", "docs/agents/specialists/reality-checker.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("215-council-chair.prompt.md", "docs/agents/specialists/council-chair.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("236-archetype-council.prompt.md", "docs/agents/specialists/archetype-council.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("217-senior-engineering-challenger.prompt.md", "docs/agents/specialists/senior-engineering-challenger.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("236-archetype-council.prompt.md", "docs/prompts/archetype-council.prompt.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("237-council-review.prompt.md", "docs/prompts/council-review.prompt.md", "renderer", ("executable_review",)),
    ReviewPolicyCarrier("100-project-prompt-surface-bootstrap.prompt.md", _review_doc, "renderer", ("executable_review",)),
    ReviewPolicyCarrier("100-project-prompt-surface-bootstrap.prompt.md", _agent_review_doc, "renderer", ("executable_review",)),
    ReviewPolicyCarrier("100-project-prompt-surface-bootstrap.prompt.md", _create_doc, "renderer", ("executable_review",)),
    ReviewPolicyCarrier("209-agent-harness-core.prompt.md", "docs/contributing/review-and-evals.md", "renderer", ("executable_review",)),
)

# Compatibility exports are derived views, never parallel authorities.
LIFECYCLE_RECONCILER_CARRIERS = tuple(
    dict.fromkeys(
        carrier.destination
        for carrier in REVIEW_POLICY_CARRIER_REGISTRY
        if carrier.owner == "lifecycle_reconciler"
    )
)


def review_policy_carriers(owner: str | None = None) -> tuple[ReviewPolicyCarrier, ...]:
    if owner is None:
        return REVIEW_POLICY_CARRIER_REGISTRY
    return tuple(
        carrier for carrier in REVIEW_POLICY_CARRIER_REGISTRY
        if carrier.owner == owner
    )


def normalize_wave_review_policy(
    value: object,
    *,
    allow_legacy_missing_mode: bool = False,
) -> tuple[dict[str, Any] | None, tuple[str, ...]]:
    """Validate the exact enablement/mode truth table."""

    if not isinstance(value, dict):
        return None, ("wave_review must be an object",)
    enabled = value.get("enabled")
    if not isinstance(enabled, bool):
        return None, ("wave_review.enabled must be boolean",)
    mode = value.get("delivery_mode")
    if mode is None and allow_legacy_missing_mode:
        mode = FRESH_INSTALL_DELIVERY_MODE if enabled else "disabled"
    errors: list[str] = []
    if "record_local_account" in value and not isinstance(value["record_local_account"], bool):
        errors.append("wave_review.record_local_account must be boolean")
    if mode not in DELIVERY_MODES:
        errors.append(
            "wave_review.delivery_mode must be disabled, targeted, or universal"
        )
    elif (not enabled and mode != "disabled") or (enabled and mode == "disabled"):
        errors.append(
            "wave_review.enabled and delivery_mode violate the policy truth table"
        )
    if errors:
        return None, tuple(errors)
    normalized = dict(value)
    normalized["enabled"] = enabled
    normalized["delivery_mode"] = mode
    return normalized, ()


def normalize_phase_gates(config: Mapping[str, Any]) -> tuple[dict[str, Any], tuple[str, ...]]:
    """Validate only the opt-in phase policy, leaving unrelated config tolerant."""
    if "phase_gates" not in config:
        return {}, ()
    raw = config["phase_gates"]
    if not isinstance(raw, dict):
        return {}, ("phase_gates must be an object",)
    errors: list[str] = []
    normalized: dict[str, Any] = {}
    sensors = config.get("sensors", [])
    for phase, block in raw.items():
        path = f"phase_gates.{phase}"
        if phase not in ("prepare", "close"):
            errors.append(f"{path}: unknown phase")
            continue
        if not isinstance(block, dict):
            errors.append(f"{path} must be an object")
            continue
        for key in block:
            if key not in ("required_sensors", "required_lanes"):
                errors.append(f"{path}.{key}: unknown field")
        # Wave 1zlu1 (1zlu4): lanes required at this phase only, validated as
        # strictly as the sensor names.  An older framework refuses the key.
        lanes = block.get("required_lanes", [])
        phase_lanes: list[str] = []
        if not isinstance(lanes, list):
            errors.append(f"{path}.required_lanes must be a list")
        else:
            for index, lane in enumerate(lanes):
                entry_path = f"{path}.required_lanes[{index}]"
                if not isinstance(lane, str) or not lane.strip():
                    errors.append(f"{entry_path} must be a non-empty lane name")
                    continue
                # Strip before the duplicate check: readers strip lane names,
                # so " x" and "x" are the same lane.
                lane = lane.strip()
                if lane in phase_lanes:
                    errors.append(f"{entry_path}: duplicate lane {lane!r}")
                    continue
                phase_lanes.append(lane)
        names = block.get("required_sensors", [])
        if not isinstance(names, list):
            errors.append(f"{path}.required_sensors must be a list")
            continue
        normalized[phase] = {"required_sensors": []}
        if "required_lanes" in block:
            normalized[phase]["required_lanes"] = phase_lanes
        seen: set[str] = set()
        for index, name in enumerate(names):
            entry_path = f"{path}.required_sensors[{index}]"
            if not isinstance(name, str) or not name.strip():
                errors.append(f"{entry_path} must be a non-empty sensor name")
                continue
            if name in seen:
                errors.append(f"{entry_path}: duplicate sensor {name!r}")
                continue
            seen.add(name)
            normalized[phase]["required_sensors"].append(name)
            if not isinstance(sensors, list):
                errors.append(f"{entry_path}: sensors must be a list to declare required sensors")
                continue
            matches = [(i, item) for i, item in enumerate(sensors)
                       if isinstance(item, dict) and str(item.get("name", "")).strip() == name]
            if len(matches) != 1:
                errors.append(f"{entry_path}: sensor {name!r} must name exactly one sensors entry")
                continue
            sensor_index, sensor = matches[0]
            command = sensor.get("command")
            if not isinstance(command, list) or not command or any(
                not isinstance(arg, str) or "\x00" in arg for arg in command
            ) or not command[0]:
                errors.append(f"sensors[{sensor_index}].command ({entry_path}): required sensor must use a non-empty list of string arguments")
    return normalized, tuple(errors)


#: The docs-lint and Prepare message for a present, non-list
#: ``required_review_lanes`` (wave 1zlu1, change 1zlu4).
REQUIRED_REVIEW_LANES_NOT_LIST = "docs/workflow-config.json: required_review_lanes must be a list"


class ProjectLanesConfigError(ValueError):
    """A present ``required_review_lanes`` that is not a list (wave 1zlu1,
    change 1zlu4).  Raised, never mapped to an empty roster: silently dropping
    every project-required lane on a typo is a fail-open."""


def project_required_review_lanes(config: Mapping[str, Any]) -> list[str]:
    """The base ``required_review_lanes`` (required at both phases) from an
    already-loaded config.  An absent key is no lanes; an entry that is not a
    non-empty string is dropped; a present non-list value raises
    :class:`ProjectLanesConfigError`."""
    raw = config.get("required_review_lanes", [])
    if not isinstance(raw, list):
        raise ProjectLanesConfigError(REQUIRED_REVIEW_LANES_NOT_LIST)
    return [lane.strip() for lane in raw if isinstance(lane, str) and lane.strip()]


def project_lanes_for_phase(config: Mapping[str, Any], phase: str) -> list[str]:
    """Project lanes required at ``phase`` (``prepare`` or ``close``): the base
    ``required_review_lanes`` followed by ``phase_gates.<phase>.required_lanes``,
    order-preserving and de-duplicated (wave 1zlu1, change 1zlu4).  Pure: it
    reads no file.  Malformed phase entries are left to
    :func:`normalize_phase_gates`, which reports them."""
    if phase not in ("prepare", "close"):
        raise ValueError(f"unknown review phase {phase!r}")
    lanes = project_required_review_lanes(config)
    gates = config.get("phase_gates")
    block = gates.get(phase) if isinstance(gates, dict) else None
    extra = block.get("required_lanes", []) if isinstance(block, dict) else []
    if isinstance(extra, list):
        lanes.extend(lane.strip() for lane in extra if isinstance(lane, str) and lane.strip())
    return list(dict.fromkeys(lanes))


def _review_source(root: Path, rel: str) -> str:
    import contained_files

    try:
        return contained_files.read_contained_bytes(
            root, rel, max_bytes=contained_files.DEFAULT_MAX_BYTES,
            follow_links=(root / rel) != (root / _DOCS_CONTRACT_SEED_PATH),
        ).decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"docs-contract-reviewer: cannot read {rel} ({exc})") from exc


def _docs_contract_catalog_roles(lines: list[str]) -> Iterable[str]:
    """Read the agent catalog's Role and Doc columns, resolving links from the catalog."""
    role_col, doc_col = 0, 1
    for line in lines:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            role_col, doc_col = 0, 1
            continue
        labels = [cell.strip(" *`").casefold() for cell in cells]
        if "role" in labels and "doc" in labels:
            role_col, doc_col = labels.index("role"), labels.index("doc")
            continue
        if max(role_col, doc_col) >= len(cells) or labels[role_col] != "docs-contract-reviewer":
            continue
        doc = cells[doc_col]
        link = re.fullmatch(r"\[[^\]]*\]\(([^)]+)\)", doc)
        if link:
            target = unquote(link[1].split("#", 1)[0].strip("<>"))
            rel = posixpath.normpath(posixpath.join("docs/agents", target))
        else:
            rel = doc.strip("`")
        if not rel.endswith(".md") or rel.startswith(("/", "../")) or "\\" in rel:
            raise ValueError("docs-contract-reviewer: invalid Doc in docs/agents/README.md")
        yield rel


def docs_contract_brief(root: Path, *, designated: str | None = None) -> tuple[str, str]:
    """Resolve instructions after selection. Never create a role during dispatch."""
    roles: set[str] = {designated} if designated else set()
    catalog_roles: set[str] = set()
    for folder in ("docs/agents", "docs/reviews"):
        for path in (root / folder).glob("*.md"):
            rel = path.relative_to(root).as_posix()
            if rel == DOCS_CONTRACT_ROLE:
                roles.add(rel)
                continue
            lines = _review_source(root, rel).splitlines()
            catalog = rel == "docs/agents/README.md"
            visible = change_doc_checklist.comment_visible_lines(
                lines if catalog else lines[:20], mask_literals_to_eof=True
            )
            if catalog:
                catalog_roles.update(_docs_contract_catalog_roles(visible))
            if any(line.strip() == "Role: docs-contract-reviewer" for line in visible[:20]):
                roles.add(rel)
    # A stock catalog may already name the role that installation must create.
    if roles or catalog_roles != {DOCS_CONTRACT_ROLE}:
        roles.update(catalog_roles)
    # A dispatch-only choice cannot be discovered at install time. A generated
    # default is a fallback, while any local edits still require reconciliation.
    if (designated and designated != DOCS_CONTRACT_ROLE
            and roles == {designated, DOCS_CONTRACT_ROLE}
            and DOCS_CONTRACT_ROLE not in catalog_roles):
        from render_agent_surfaces import _upsert_review_protocol_region

        def outside_protocol(rel: str) -> str | None:
            return _upsert_review_protocol_region(_review_source(root, rel).replace("\r\n", "\n"), "")

        baseline = outside_protocol(_DOCS_CONTRACT_SEED_PATH)
        if baseline is not None and outside_protocol(DOCS_CONTRACT_ROLE) == baseline:
            roles.remove(DOCS_CONTRACT_ROLE)
    if len(roles) > 1:
        raise ValueError(f"docs-contract-reviewer: conflicting mappings {sorted(roles)}")
    source = next(iter(roles), _DOCS_CONTRACT_SEED_PATH)
    text = _review_source(root, source)
    if source == _DOCS_CONTRACT_SEED_PATH:
        required = ("Role: docs-contract-reviewer", "Category: review", "## Tool posture",
                    "## Scope and independence", "## Check the promise", "## Verdict")
        if not set(required).issubset(text.splitlines()) or not text.partition("## Verdict")[2].strip():
            raise ValueError(f"docs-contract-reviewer: incomplete seed {source}")
    body = text
    if ":executable-review-evidence " in text:
        # Share the renderer’s disposition, including legacy marker spellings.
        from render_agent_surfaces import (
            REVIEW_PROTOCOL_MARKER_BEGIN, REVIEW_PROTOCOL_MARKER_END,
            _canonicalize_owned_markers, _upsert_review_protocol_region,
        )
        body = _canonicalize_owned_markers(text)
        if (_upsert_review_protocol_region(body, "") is None
                or REVIEW_PROTOCOL_MARKER_BEGIN not in body):
            raise ValueError(f"docs-contract-reviewer: malformed protocol markers in {source}")
        body = body.partition(REVIEW_PROTOCOL_MARKER_BEGIN)[0] + body.partition(REVIEW_PROTOCOL_MARKER_END)[2]
    metadata = ("#", "Role:", "Category:", "Owner:", "Status:", "Last verified:",
                "Canonical framework source:", "<!--")
    if "This minimum carrier was materialized" in body or not any(
        line.strip() and not line.strip().startswith(metadata)
        for line in change_doc_checklist.comment_visible_lines(body.splitlines(), mask_literals_to_eof=True)
    ):
        raise ValueError(f"docs-contract-reviewer: unusable instructions in {source}")
    return source, text


def configured_docs_contract_text(root: Path, *, designated: str | None = None) -> str | None:
    """Only explicit phase requirements can provision the missing canonical role."""
    rel = "docs/workflow-config.json"
    if not (root / rel).is_file():
        return None
    try:
        config = json.loads(_review_source(root, rel))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{rel}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError(f"{rel}: expected an object")
    if not any("docs-contract-reviewer" in project_lanes_for_phase(config, phase)
               for phase in ("prepare", "close")):
        return None
    source, text = docs_contract_brief(root, designated=designated)
    return text if source == _DOCS_CONTRACT_SEED_PATH else None


def migrate_wave_review_policy(value: object) -> dict[str, Any]:
    """Map a legacy boolean policy to its enforcement-preserving explicit mode."""

    # An empty mapping carries no policy, which is exactly what an absent key
    # carries. Treating only `None` as unset stranded any repository holding
    # `"wave_review": {}`: the preflight hard-failed before mutation and the
    # upgrade could not proceed at all. Widening covers the unset case only;
    # every malformed shape still falls through to the validator below.
    if value is None or value == {}:
        return {"enabled": True, "delivery_mode": FRESH_INSTALL_DELIVERY_MODE}

    normalized, errors = normalize_wave_review_policy(
        value, allow_legacy_missing_mode=True
    )
    if errors or normalized is None:
        raise ValueError("; ".join(errors))
    return normalized


def targeted_default_adoption_allowed(
    *,
    council_reduction: float,
    specialist_lane_reduction: float,
    omitted_required_lanes: int,
    explicit_operator_decision: bool = False,
) -> bool:
    """Return whether measured evidence permits a targeted install default.

    This is intentionally separate from per-wave policy evaluation.  It is a
    release/adoption gate: safety (zero omissions) is mandatory unless the
    operator explicitly records a product-policy decision, and both measured
    materiality thresholds must otherwise pass.
    """

    if explicit_operator_decision:
        return True
    return (
        omitted_required_lanes == 0
        and council_reduction >= TARGETED_DEFAULT_COUNCIL_REDUCTION_MIN
        and specialist_lane_reduction >= TARGETED_DEFAULT_LANE_REDUCTION_MIN
    )


def extract_requested_review_lanes(wave_text: str) -> tuple[str, ...]:
    match = re.search(
        r"(?mi)^-\s*Requested review lanes\s*:\s*(?P<value>[^\n]*)$",
        change_doc_checklist.comment_visible_text(wave_text),
    )
    if match is None:
        return ()
    value = match.group("value").strip()
    if not value or value.lower() in {"none", "—", "-"}:
        return ()
    return tuple(
        dict.fromkeys(
            item.strip().strip("`")
            for item in value.split(",")
            if item.strip().strip("`")
        )
    )


# The scaffold set: documents meant to be COPIED rather than admitted, which
# must therefore declare no review targets of their own. It lives here, beside
# the parser, because two independent consumers must agree on it exactly: the
# docs-lint rule that BLOCKS a declaring scaffold, and the upgrade repair that
# FIXES one. If those sets ever diverge, the blocking set can grow past the
# repairable set and strand a repository at the docs gate with nothing the
# upgrade can do — the precise failure the rule exists to prevent.
# Wave 1y0gz: the scaffolds live under the PLANS root. ``SCAFFOLD_DOCS`` is the
# default-layout set (the one shared constant both consumers agree on);
# ``scaffold_docs(root)`` is the same set under the configured layout.
SCAFFOLD_DOC_NAMES: tuple[str, ...] = ("plan-template.md",)
SCAFFOLD_DOCS: tuple[str, ...] = tuple(
    f"{record_paths.PLANS_ROOT}/{name}" for name in SCAFFOLD_DOC_NAMES
)


def scaffold_docs(root: Path) -> tuple[str, ...]:
    """Repo-relative scaffold docs under the resolved plans root."""
    plans_rel = record_paths.load_record_roots(root).plans_rel
    return tuple(f"{plans_rel}/{name}" for name in SCAFFOLD_DOC_NAMES)


_SERIALIZATION_POINTS_HEADING_RE = re.compile(
    r"(?mi)^##[ \t]+Serialization Points\s*$"
)
# Any repo-relative path, not a fixed prefix allowlist. An earlier form accepted
# only `.wavefoundry/`, `docs/`, `src/` and `tests/`, which silently returned NO
# paths — and therefore no automatic lanes and no diagnostic — for any target
# repository laid out as `lib/`, `pkg/`, `cmd/`, `internal/` or `app/`. Wavefoundry
# must work against any configured target repo, so the shape is the contract: one
# or more `segment/` parts followed by a final segment. Bare root-level files stay
# out deliberately; requiring a separator is what keeps ordinary Serialization
# Points prose from being read as a declared target.
# The final segment may be empty so an explicit directory declaration keeps its
# trailing separator; `_is_declared_target` relies on that separator to accept
# `docs/architecture/` while still rejecting slashed prose like `runner/test`.
_REPO_PATH_RE = re.compile(
    r"(?<![\w./-])(?P<path>(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]*)"
)


# The strict opt-in marker. Its block is the only place a target containing a
# SPACE can be declared, because extraction there is span-bounded rather than
# regex-scanned. Kept byte-exact so a near-miss degrades to the tier-1 floor
# instead of silently declaring nothing.
# `\s*$` rather than `[ \t]*$` so a CRLF checkout's trailing `\r` still matches,
# exactly as `_SERIALIZATION_POINTS_HEADING_RE` above already tolerates it. The
# splitter below splits on "\n", so the "\r" reaches this pattern. Without it a
# Windows checkout silently loses every tier-2 declaration and degrades to the
# floor, which is the silent-loss failure this change exists to remove.
_REVIEW_TARGETS_MARKER_RE = re.compile(
    r"(?mi)^\*\*Review targets \(repo-relative paths\):\*\*\s*$"
)
_BULLET_RE = re.compile(r"^[ \t]*[-*][ \t]+(?P<content>.*)$")
_BACKTICK_SPAN_RE = re.compile(r"`(?P<span>[^`]+)`")
# Separators an author writes BETWEEN targets on one bullet. Stripped before the
# all-tokens test so `- \`a.py\`; \`b.py\`` stays a declaration.
_TARGET_SEPARATOR_RE = re.compile(r"[`;,]")
# An extension followed by anything else is a path with a note glued on, or two
# paths crammed into one span. Both are phantoms: they name no real file.
_EXTENSION_THEN_MORE_RE = re.compile(r"\.[A-Za-z0-9]+\s")
_WHITESPACE_RE = re.compile(r"\s")


_SECTION_HEADING_RE = re.compile(r"^##[ \t]+")


def _serialization_lines(text: str) -> list[str]:
    return change_doc_checklist.comment_visible_lines(text.split("\n"), tracking_fences=True)


def _serialization_points_body(change_text: str) -> str | None:
    """Return the one real `## Serialization Points` body, ignoring fences.

    Both scans skip fenced lines. A plain text search picks up a fenced
    EXAMPLE of the section and reads it in place of the real one, so a document
    illustrating the declaration form declares the example's paths and drops
    the real ones. The same blindness on the closing scan lets a fenced `## `
    line inside the section truncate it and silently discard every declaration
    below.

    This is not hypothetical: the shipped spec scaffold now teaches the
    declaration forms with fenced examples inside this very section, so the
    illustrate-the-form case is the common one rather than the exotic one.
    """

    lines = _serialization_lines(change_text)
    fenced = _fenced_line_flags(lines)
    start = None
    for index, line in enumerate(lines):
        if not fenced[index] and _SERIALIZATION_POINTS_HEADING_RE.fullmatch(line):
            start = index + 1
            break
    if start is None:
        return None
    end = len(lines)
    for index in range(start, len(lines)):
        if not fenced[index] and _SECTION_HEADING_RE.match(lines[index]):
            end = index
            break
    return "\n".join(lines[start:end])


def _span_bullet_targets(line: str) -> tuple[str, ...]:
    """Tier 2: backtick spans are atomic targets, and prose still declares nothing.

    A span may contain spaces, which is the only reason this tier exists. The
    all-or-nothing rule from the floor still applies: once the spans are
    removed, anything left over other than separators makes the bullet prose.
    Without that, `- Shared with the wave that also touches the ``docs/``
    folder` declares `docs/` and empties the roster INSIDE the block that the
    docs present as the stricter opt-in, which is the reported defect wearing
    a different hat.
    """

    bullet = _BULLET_RE.match(line)
    if bullet is None:
        return ()
    content = bullet.group("content")
    spans = [m.group("span").strip() for m in _BACKTICK_SPAN_RE.finditer(content)]
    if not spans:
        return _pure_path_bullet_targets(line)
    residue = _TARGET_SEPARATOR_RE.sub(
        " ", _BACKTICK_SPAN_RE.sub(" ", content)
    ).strip()
    if residue:
        # Residue is either prose or an unbackticked path. Fall back to the
        # floor rather than rejecting outright: the floor decides correctly
        # (prose fails its all-tokens test, a mixed-notation bullet passes),
        # and rejecting here would break the union invariant this module
        # promises, silently dropping a bullet the floor would have accepted
        # purely because a marker line sits above it.
        return _pure_path_bullet_targets(line)
    found: list[str] = []
    for span in spans:
        candidate = span.lower()
        # A span must still look like a PATH, not merely like a declared
        # target. `_is_declared_target` accepts any dotted final segment, so
        # without these rules a version string such as `1.15.4` declares
        # itself, and a path carrying a trailing note declares the whole
        # sentence. Either phantom matches no trigger, SUPPRESSES the
        # fallback, and yields a smaller roster than the same bullet with no
        # marker above it. The floor gets this from `_REPO_PATH_RE`, which
        # cannot be reused here because it has no space in its character
        # class, so the space tolerance is spent deliberately: a DIRECTORY
        # segment may contain spaces (this project's `<id> <slug>` artifacts),
        # a basename may only use the contract ID separator in a maintained
        # contract collection. An extension is never followed by more text.
        basename = candidate.rsplit("/", 1)[-1]
        if (
            "/" not in candidate
            or not _is_declared_target(candidate)
            or _EXTENSION_THEN_MORE_RE.search(candidate) is not None
            or (_WHITESPACE_RE.search(basename) and not _CONTRACT_TARGET.fullmatch(candidate))
        ):
            return ()
        found.append(candidate)
    return tuple(found)


def _pure_path_bullet_targets(line: str) -> tuple[str, ...]:
    """Tier 1: a bullet declares only if EVERY token in it is a target.

    One residual English word makes the whole bullet prose. That all-or-nothing
    rule is what keeps narrative out of the declaration set: real Serialization
    Points prose is usually written as bullets, so a floor that merely scanned
    bullets for path-shaped tokens reproduced the reported defect exactly.

    It also rejects shredded phantoms for free. An unbackticked spaced path
    splits into fragments, and the leading fragment (`docs/waves/1uo1x`) is not
    a declared target, so the bullet is prose and the document keeps its
    fallback rather than being suppressed by a target that names no real file.
    """

    bullet = _BULLET_RE.match(line)
    if bullet is None:
        return ()
    tokens = _TARGET_SEPARATOR_RE.sub(" ", bullet.group("content")).split()
    if not tokens:
        return ()
    found: list[str] = []
    for token in tokens:
        if _REPO_PATH_RE.fullmatch(token) is None:
            return ()
        candidate = token.lower()
        if not _is_declared_target(candidate):
            return ()
        found.append(candidate)
    return tuple(found)


def serialization_point_paths(change_text: str) -> tuple[str, ...]:
    """Return explicit repo-relative targets from the one declared section.

    Two tiers, unioned. The tier-1 floor accepts pure-path bullets and needs no
    migration; the tier-2 `**Review targets (repo-relative paths):**` block is
    the strict opt-in that additionally tolerates spaces. They union so that
    adding a block can never silently drop a declaration the floor accepted.

    Extraction is NOT proof of adoption on its own: a document declaring
    nothing here keeps whole-document prose scoring, decided per document by
    `select_required_review_lanes`.
    """

    body = _serialization_points_body(change_text)
    if body is None:
        return ()
    lines = body.split("\n")
    fenced = _fenced_line_flags(lines)
    marker_line = None
    for index, line in enumerate(lines):
        if not fenced[index] and _REVIEW_TARGETS_MARKER_RE.fullmatch(line):
            marker_line = index
            break

    def wraps(index: int) -> bool:
        """A bullet whose text continues on the next line is not single-line.

        Such a bullet is prose in its entirety, in BOTH tiers. Taking its first
        line and discarding the rest would silently drop the continuation
        targets of a real declaration, and would equally let a sentence that
        merely opens with a path declare one.
        """

        following = lines[index + 1] if index + 1 < len(lines) else ""
        if not following.strip() or _BULLET_RE.match(following) is not None:
            return False
        # A fence marker OPENS a block; it is a boundary, not a continuation.
        # Treating it as one drops a real declaration that happens to sit
        # directly above a fenced example, which the shipped scaffold now
        # teaches authors to write in this section.
        stripped = following.lstrip()
        return not (stripped.startswith("```") or stripped.startswith("~~~"))

    found: list[str] = []
    block: set[int] = set()
    if marker_line is not None:
        # The block runs to the first line that is neither a bullet nor blank.
        for index in range(marker_line + 1, len(lines)):
            line = lines[index]
            if fenced[index]:
                break
            if not line.strip():
                continue
            if _BULLET_RE.match(line) is None:
                break
            block.add(index)
            if wraps(index):
                continue
            # A backtick span is ONE target, spaces included, so this project's
            # own `<id> <slug>` artifacts are declarable. Lowercased like every
            # other target: the footprint consumer folds case on the git side
            # only, deliberately, after a delivery bug that silently dropped
            # every PascalCase declaration.
            found.extend(_span_bullet_targets(line))

    for index, line in enumerate(lines):
        if fenced[index] or index in block or wraps(index):
            continue
        found.extend(_pure_path_bullet_targets(line))
    return tuple(dict.fromkeys(found))


def _is_declared_target(candidate: str) -> bool:
    """Reject slashed English prose that is not a file or directory reference.

    Serialization Points is written for humans as well as the evaluator, and
    real plans say things like "the runner/test corpus" or "stop
    dashboard/index activity". Accepting those as declared targets is not just
    noise: a document misclassified as DECLARED loses the undeclared-document
    fallback and can end up with no required lanes at all. A declared target
    therefore has to look like one — an extension on its final segment, or an
    explicit trailing separator.
    """

    if candidate.endswith("/"):
        return True
    return "." in candidate.rsplit("/", 1)[-1]


def _path_token_matches(token: str, path: str) -> bool:
    """Match extensions and path fragments at path boundaries, never substrings.

    A directory-shaped token matches at a segment boundary, and a bare token
    matches the path itself, its trailing segment, OR any directory prefix it
    names. That last case is load-bearing: without it a token like
    ``docs/architecture`` could only ever match the literal bare string, so
    `docs/architecture/current-state.md` selected NOTHING and the
    architecture lane became unreachable from any real declared target.
    """

    if token.startswith("."):
        return path.endswith(token)
    if token.endswith("/"):
        return path.startswith(token) or ("/" + token) in path
    return (
        path == token
        or path.endswith("/" + token)
        or path.startswith(token + "/")
        or ("/" + token + "/") in path
    )


def _legacy_token_match(token: str, corpus: str) -> tuple[int, str] | None:
    """Find a legacy fallback token without treating prose suffixes as paths."""

    if token.startswith("."):
        # A bare extension in prose (or ``events.jsonl`` containing ``.js``)
        # is not a JavaScript target.  Require a path-like basename ending in
        # the extension, bounded from surrounding word/dot characters.  A dot
        # that begins another filename segment means the extension is only an
        # intermediate suffix (for example ``README.js.md``); terminal prose
        # punctuation after a real path remains valid.
        pattern = re.compile(
            rf"(?<![\w.])(?P<match>[A-Za-z0-9_./-]+{re.escape(token)})(?!(?:\w|\.[A-Za-z0-9_-]))"
        )
        found = pattern.search(corpus)
        return (found.start(), found.group("match")) if found else None
    # Boundary match on the token with its trailing space stripped. Four kind
    # tokens ship WITH a trailing space (`-bug `, `-enh `, `-feat `,
    # `-refactor `), and a bare `corpus.find` made lane selection depend on
    # invisible whitespace in both directions: a line ending `-bug ` recruited
    # a lane and a line ending `-bug` did not. The trigger is the token, not
    # the space. This deliberately WIDENS matching, so a bare token at end of
    # line now recruits its lane; that is the correct direction and it is
    # pinned positively rather than tolerated. The trailing `(?!\w)` keeps
    # `-bug` inside `debugger` from matching, which substring search never did
    # either once the space was required.
    if token.endswith(" "):
        stripped = token.rstrip()
        found = re.search(rf"{re.escape(stripped)}(?!\w)", corpus)
        return (found.start(), stripped) if found else None
    # Every other token is a PATH PREFIX (`docs/prompts/`, `framework/seeds/`)
    # and is meant to match as one, so it keeps substring search. Applying the
    # boundary guard here broke 20 documents: `docs/prompts/index.md` has a word
    # character immediately after the token, so `(?!\w)` rejected the very match
    # the trigger exists to make.
    found = corpus.find(token)
    return (found, token) if found >= 0 else None


def _legacy_match_reason(token: str, corpus: str) -> str:
    """Describe a fallback token match without inventing a source location.

    The corpus is every undeclared spec joined together and then
    canonicalized, which collapses each Progress Log body to a single sentinel
    line. An offset into it therefore names no line in any real document: a
    token on line 22 of one doc reported as "line 15", and with two documents
    the number became a cross-document offset. The excerpt is also lowercased,
    so it is not a byte-accurate quote either. Report what is true (the token
    and a normalized excerpt) rather than a precise-looking line reference the
    reader cannot act on. A document that declares targets in
    `## Serialization Points` replaces this fallback with exact per-path
    reasons FOR THAT DOCUMENT; adoption is per document, so an un-migrated
    sibling in the same wave still contributes its own fallback reasons.
    """

    match = _legacy_token_match(token, corpus)
    if match is None:
        # Callers pre-filter on the same predicate, so this is unreachable in
        # practice. It is a plain branch rather than an `assert` because
        # `python -O` strips asserts, and the next line would then fail on an
        # unpack of None instead of degrading to a still-useful reason.
        return f"{token} (matched in undeclared spec prose)"
    _offset, excerpt = match
    return (
        f"{token} (matched in undeclared spec prose, "
        f"normalized excerpt: {excerpt[:80]!r})"
    )


def select_required_review_lanes(
    *,
    requested_lanes: Iterable[str],
    project_lanes: Iterable[str],
    change_texts: Iterable[str],
) -> tuple[tuple[str, ...], dict[str, tuple[str, ...]]]:
    """Derive an ordered risk-selected delivery roster and its reasons."""

    # Per-document, because the declared-target contract is per-document: a doc
    # that declares paths is scored on them, and a doc that declares none FAILS
    # OPEN to whole-text scoring rather than to an empty roster.
    #
    # Without this, path-only scoring is retroactive. Measured over the corpus at
    # delivery: 775 specs lost lanes and NONE gained any, and five of the
    # six non-closed specs collapsed to zero required lanes, because every
    # plan authored before this contract describes its targets in prose. A change
    # that removes all required review from every existing readied wave is a far
    # worse failure than the over-recruitment it set out to fix, so an undeclared
    # document keeps exactly the coverage it had.
    undeclared: list[str] = []
    paths: list[str] = []
    for text in change_texts:
        text_s = str(text)
        found = serialization_point_paths(text_s)
        if found:
            paths.extend(found)
        else:
            # Policy selection and receipt hashing must consume the same
            # canonical carrier.  Otherwise a Progress Log update can change
            # the fallback roster while leaving the receipt digest unchanged.
            normalized = normalized_review_text(text_s)
            visible = change_doc_checklist.comment_visible_lines(normalized.split("\n"), tracking_fences=True)
            undeclared.append("\n".join(visible).lower())
    # Adoption is a property of each DOCUMENT, never of the wave. Suppressing
    # prose scoring wave-wide as soon as any sibling declared targets was the
    # reported defect at wave scope: measured on a mixed wave it turned
    # [code, qa, docs-contract] into [docs-contract], silently removing the
    # un-migrated sibling's entire coverage because a DIFFERENT document had
    # migrated. Each document is scored in its own mode and the results union,
    # so migrating one plan can never reduce another's review.
    reasons: dict[str, list[str]] = {}
    selected: list[str] = []

    def add(lane: str, reason: str) -> None:
        if lane not in selected:
            selected.append(lane)
        reasons.setdefault(lane, []).append(reason)

    for lane in requested_lanes:
        add(str(lane), "requested by operator/project wave input")
    for lane in project_lanes:
        add(str(lane), "required by project policy")
    undeclared_corpus = "\n".join(undeclared)
    legacy_tokens = dict(LEGACY_WHOLE_DOCUMENT_TRIGGER_LANES)
    for lane, tokens in RISK_TRIGGER_LANES:
        matched = tuple(
            token for token in tokens
            if any(_path_token_matches(token, path) for path in paths)
        )
        if matched:
            add(lane, "risk trigger: " + ", ".join(matched[:4]))
        if not undeclared_corpus:
            continue
        legacy = tuple(
            token for token in legacy_tokens.get(lane, ())
            if _legacy_token_match(token, undeclared_corpus) is not None
        )
        if legacy and not matched:
            # Named distinctly so the fallback is visible in the receipt rather
            # than passing as a declared-target match.
            add(
                lane,
                "risk trigger (undeclared targets, whole-document fallback): "
                + ", ".join(_legacy_match_reason(token, undeclared_corpus) for token in legacy[:4]),
            )
    ordered = tuple(
        [lane for lane in REVIEW_LANE_ORDER if lane in selected]
        + [lane for lane in selected if lane not in REVIEW_LANE_ORDER]
    )
    return ordered, {lane: tuple(reasons[lane]) for lane in ordered}


# Wave 1zyb4 (1zxnx): the digest input names council signoff keys in their
# earlier spelling, so a config naming the current keys hashes exactly like one
# naming the earlier keys and every existing receipt digest is unchanged. This
# is the reverse of ``review_evidence.BUILTIN_LEGACY_COUNCIL_SIGNOFF_KEYS`` (a
# test pins the two together); ``review_evidence`` imports this module, not the
# reverse. Only the built-in spellings are mapped (wave 200ey, change 200ew): a
# config naming a distribution's own earlier key hashes that literal key, so
# declaring ``EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS`` never changes a digest.
_DIGEST_COUNCIL_SIGNOFF_SPELLING = {
    "council-readiness": "wave-council-readiness",
    "council-delivery": "wave-council-delivery",
}
# Wave 200ey (change 200ew): the council moderator role is ``council-chair``;
# the digest copy names it ``wave-council`` so the config rename rotates no
# receipt.
_DIGEST_COUNCIL_MODERATOR_SPELLING = {"council-chair": "wave-council"}


def _digest_wave_review(wave_review: Mapping[str, Any]) -> dict[str, Any]:
    """Copy of ``wave_review`` whose council keys and moderator role use the digest spelling.

    The nested ``phases`` mapping and each phase mapping are copied before a
    key is rewritten, so the caller's policy object is never mutated.
    """

    copied = dict(wave_review)
    phases = copied.get("phases")
    if not isinstance(phases, Mapping):
        return copied
    digest_phases: dict[Any, Any] = {}
    for phase, block in phases.items():
        if isinstance(block, Mapping):
            block = dict(block)
            key = block.get("signoff_key")
            if isinstance(key, str) and key in _DIGEST_COUNCIL_SIGNOFF_SPELLING:
                block["signoff_key"] = _DIGEST_COUNCIL_SIGNOFF_SPELLING[key]
            role = block.get("moderator_role")
            if isinstance(role, str) and role in _DIGEST_COUNCIL_MODERATOR_SPELLING:
                block["moderator_role"] = _DIGEST_COUNCIL_MODERATOR_SPELLING[role]
        digest_phases[phase] = block
    copied["phases"] = digest_phases
    return copied


def _sha256_json(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _readiness_basis(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Partition the actual digest input. Anything outside known removals stays fixed."""
    fixed = dict(payload)
    wave_review = dict(fixed["wave_review"])
    del wave_review["delivery_mode"]  # Compared explicitly on the receipt.
    fixed["wave_review"] = wave_review
    removable = {"project_lanes": fixed.pop("project_required_review_lanes")}
    gates = fixed.pop("phase_gates", {})
    for phase, block in gates.items():
        # Prepare validates the phase and fields before collecting this proof.
        # Keep unknown future policy fixed even if that validator expands.
        if phase not in ("prepare", "close"):
            fixed.setdefault("phase_gates", {})[phase] = block
            continue
        removable[phase] = []
        for field, values in block.items():
            if field in ("required_lanes", "required_sensors"):
                removable[f"{phase}.{field}"] = values
            else:
                fixed.setdefault("phase_gates", {}).setdefault(phase, {})[field] = values
    # A retained sensor must have the same name, command and dimension. Commands
    # can contain private arguments, so only their commitments leave Prepare.
    if "phase_gate_sensors" in fixed:
        removable["sensor_definitions"] = [
            _sha256_json(sensor) for sensor in fixed.pop("phase_gate_sensors")
        ]
    return {"fixed_sha256": _sha256_json(fixed), "removable": removable}


def policy_input_snapshot(
    *,
    wave_review: Mapping[str, Any],
    project_lanes: Iterable[str],
    review_policies: object,
    changes: Iterable[tuple[str, str, bytes]],
    requested_lanes: Iterable[str],
    phase_gates: object = None,
    sensors: object = (),
    readiness_basis: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Compute the unchanged identity digest and non-semantic attribution once."""
    payload = {
        "schema_version": REVIEW_POLICY_SCHEMA_VERSION,
        "evaluator_version": REVIEW_POLICY_EVALUATOR_VERSION,
        "wave_review": _digest_wave_review(wave_review),
        "project_required_review_lanes": list(project_lanes),
        "review_policies": review_policies,
        # Sorted by change_id. The caller collects change ids from `wave.md` in
        # DOCUMENT order, so reordering the `## Changes` entries -- pure
        # bookkeeping, with no content change at all -- moved the digest and
        # lapsed every recorded approval. Order carries no meaning here and
        # nothing can be hidden in a sort, so this is a canonicalization defect
        # rather than an exclusion, and needs none of the exclusion risk
        # analysis. Admitting or removing a change still moves the digest.
        "changes": sorted(
            (
                {
                    "change_id": change_id,
                    "kind": kind,
                    "sha256": hashlib.sha256(
                        canonical_review_policy_body(body)
                    ).hexdigest(),
                }
                for change_id, kind, body in changes
            ),
            key=lambda entry: entry["change_id"],
        ),
        "requested_lanes": list(requested_lanes),
    }
    if phase_gates:
        payload["phase_gates"] = phase_gates
        referenced = {
            name for block in phase_gates.values()
            if isinstance(block, dict) and isinstance(block.get("required_sensors", []), list)
            for name in block.get("required_sensors", []) if isinstance(name, str)
        } if isinstance(phase_gates, dict) else set()
        payload["phase_gate_sensors"] = [
            {key: sensor.get(key) for key in ("name", "command", "dimension")}
            for sensor in sensors if isinstance(sensor, dict) and str(sensor.get("name", "")).strip() in referenced
        ] if isinstance(sensors, (list, tuple)) else []
    if readiness_basis is not None:
        readiness_basis.update(_readiness_basis(payload))
    project_payload = {key: value for key, value in payload.items() if key != "changes"}
    return _sha256_json(payload), {
        "changes": payload["changes"],
        "project_policy_sha256": _sha256_json(project_payload),
    }


def policy_input_digest(
    *,
    wave_review: Mapping[str, Any],
    project_lanes: Iterable[str],
    review_policies: object,
    changes: Iterable[tuple[str, str, bytes]],
    requested_lanes: Iterable[str],
    phase_gates: object = None,
    sensors: object = (),
) -> str:
    return policy_input_snapshot(
        wave_review=wave_review, project_lanes=project_lanes,
        review_policies=review_policies, changes=changes,
        requested_lanes=requested_lanes, phase_gates=phase_gates, sensors=sensors,
    )[0]


def delivery_council_required(
    delivery_mode: str,
    *,
    delivered_boundary_triggers: Iterable[str] = (),
    current_heads: Iterable[Mapping[str, Any]] = (),
) -> bool:
    if delivery_mode == "universal":
        return True
    if delivery_mode == "disabled":
        return False
    if delivery_mode != "targeted":
        raise ValueError("unknown delivery mode")
    if any(str(trigger) in FULL_COUNCIL_TRIGGER_FIELDS for trigger in delivered_boundary_triggers):
        return True
    return any(
        any(head.get(field) is True for field in FULL_COUNCIL_TRIGGER_FIELDS)
        for head in current_heads
    )


_CROSS_PLATFORM_OS_TOKENS = ("windows", "macos", "linux")


def _explicit_field_value(field: str, text: str, value: str) -> bool:
    return bool(re.search(rf"(?mi)\b{re.escape(field)}\b\s*[:=]\s*{value}\b", text))


def _declares_field_false(field: str, text: str) -> bool:
    """A ``false`` declaration counts only on a line of its own (optionally a
    bullet and/or backticks), so prose that merely mentions it, such as "do not
    declare ... false", never switches a trigger off. ``true`` stays unanchored:
    a stray mention of it can only add review, never remove it."""
    return bool(re.search(
        rf"(?mi)^[ \t]*(?:[-*+][ \t]+)?`?{re.escape(field)}[ \t]*[:=][ \t]*false`?[ \t]*\.?[ \t]*$", text))


def extract_full_council_triggers(texts: Iterable[str]) -> tuple[str, ...]:
    """Map admitted/delivered prose to the canonical full-Council fields.

    Wave 24jwg (24jwf): ``cross_platform_changed`` is evaluated per text and
    unioned. Within one text an explicit ``cross_platform_changed: false`` on a
    line of its own suppresses only the bare OS-name tokens; the "cross-platform" phrases and
    an explicit ``true`` still select it. One text's declaration never
    suppresses another text's trigger. Every other field matches the joined
    corpus exactly as before."""

    visible = [change_doc_checklist.comment_visible_text(str(text)).lower() for text in texts]
    corpus = "\n".join(visible)
    selected: list[str] = []
    for field, tokens in FULL_COUNCIL_TRIGGER_TOKENS:
        if field == "cross_platform_changed":
            hit = False
            for text in visible:
                ruled_out = _declares_field_false(field, text)
                active = [t for t in tokens if not (ruled_out and t in _CROSS_PLATFORM_OS_TOKENS)]
                if _explicit_field_value(field, text, "true") or any(t in text for t in active):
                    hit = True
                    break
            if hit:
                selected.append(field)
            continue
        if _explicit_field_value(field, corpus, "true") or any(token in corpus for token in tokens):
            selected.append(field)
    return tuple(selected)


def receipt_semantic_fields(receipt: Mapping[str, Any]) -> dict[str, Any]:
    keys = [
        "schema_version",
        "evaluator_version",
        "policy_input_digest",
        "delivery_mode",
        "primer_depth",
    ]
    # Preserve earlier receipt identities. Reuse also needs the exact seats
    # covered by the original approval, so enriched receipts bind that roster.
    if int(receipt.get("evaluator_version", 0)) < 5 or "readiness_basis" in receipt:
        keys.append("council_seats")
    keys.extend(("requested_lanes", "required_lanes", "delivery_council_required"))
    if "small_change" in receipt:
        keys.append("small_change")
    if "readiness_basis" in receipt:
        keys.append("readiness_basis")
    return {key: receipt[key] for key in keys}


def derive_receipt_id(
    semantic_fields: Mapping[str, Any], parent_receipt_id: str
) -> str:
    payload = {
        "parent_receipt_id": parent_receipt_id,
        "semantic": dict(semantic_fields),
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:20]
    return f"review-policy-{digest}"


def current_policy_receipt(
    records: Iterable[Mapping[str, Any]],
) -> Mapping[str, Any] | None:
    current: Mapping[str, Any] | None = None
    for record in records:
        if record.get("record_type") == REVIEW_POLICY_RECEIPT_RECORD_TYPE:
            current = record
    return current


def build_policy_receipt(
    semantic_fields: Mapping[str, Any],
    current: Mapping[str, Any] | None,
) -> tuple[dict[str, Any] | None, bool]:
    """Return (new receipt or current receipt, append_required)."""

    semantic = receipt_semantic_fields(semantic_fields)
    if current is not None:
        prior = receipt_semantic_fields(current)
        candidate = dict(semantic)
        # Keep a published rotating seat until a policy input changes. The
        # seat *as published* is identity-bound on receipts that permit reuse.
        if prior.get("evaluator_version", 0) >= 5:
            prior.pop("council_seats", None)
            candidate.pop("council_seats", None)
        if "readiness_basis" not in prior:
            candidate.pop("readiness_basis", None)
        if prior == candidate:
            return dict(current), False
    parent = (
        str(current["receipt_id"])
        if current is not None
        else GENESIS_RECEIPT_PARENT
    )
    receipt: dict[str, Any] = {
        "record_type": REVIEW_POLICY_RECEIPT_RECORD_TYPE,
        "receipt_id": derive_receipt_id(semantic, parent),
        **dict(semantic_fields),
    }
    if current is not None:
        receipt["supersedes_receipt_id"] = parent
    return receipt, True


def _valid_readiness_basis(basis: object) -> bool:
    if not isinstance(basis, dict) or set(basis) != {"fixed_sha256", "removable", "council_key"}:
        return False
    fixed, groups = basis["fixed_sha256"], basis["removable"]
    if (not isinstance(fixed, str) or not re.fullmatch(r"[0-9a-f]{64}", fixed)
            or not isinstance(basis["council_key"], str) or not isinstance(groups, dict)
            or "project_lanes" not in groups):
        return False
    allowed = {"project_lanes", "sensor_definitions", "prepare", "close",
               "prepare.required_lanes", "prepare.required_sensors",
               "close.required_lanes", "close.required_sensors"}
    return groups.keys() <= allowed and all(
        isinstance(items, list) and all(isinstance(item, str) for item in items)
        for items in groups.values()
    )


def readiness_narrowing_covers(
    previous: Mapping[str, Any], current: Mapping[str, Any], key: str,
) -> bool:
    """Whether a canonical readiness key retains its remit on this single ledger edge."""
    if (not previous.get("receipt_id")
            or current.get("supersedes_receipt_id") != previous["receipt_id"]
            or any("small_change" in row for row in (previous, current))
            or key in ("operator-signoff", "council-delivery")):
        return False
    for row in (previous, current):
        if (row.get("record_type") != REVIEW_POLICY_RECEIPT_RECORD_TYPE
                or "readiness_basis" not in row or validate_policy_receipt(row)
                or row["receipt_id"] != derive_receipt_id(receipt_semantic_fields(row),
                    row.get("supersedes_receipt_id", GENESIS_RECEIPT_PARENT))):
            return False
    old, new = previous["readiness_basis"], current["readiness_basis"]
    if (old["fixed_sha256"] != new["fixed_sha256"] or old["council_key"] != new["council_key"]
            or any(previous[field] != current[field] for field in (
                "schema_version", "evaluator_version", "primer_depth", "requested_lanes"))
            or not set(current["required_lanes"]) <= set(previous["required_lanes"])
            or (current["delivery_council_required"] and not previous["delivery_council_required"])):
        return False
    mode_change = (previous["delivery_mode"], current["delivery_mode"])
    if mode_change[0] != mode_change[1] and mode_change != ("universal", "targeted"):
        return False
    before, after = old["removable"], new["removable"]
    if not after.keys() <= before.keys() or (before == after and mode_change[0] == mode_change[1]):
        return False
    # Subsequence (including multiplicity/order) proves a removal-only edit.
    for group, entries in after.items():
        earlier = iter(before[group])
        if any(entry not in earlier for entry in entries):
            return False
    if key and key == new["council_key"]:
        return current["council_seats"] == previous["council_seats"]
    return key in current["required_lanes"]


def validate_policy_receipt(record: Mapping[str, Any]) -> tuple[str, ...]:
    required = {
        "record_type", "receipt_id", "schema_version", "evaluator_version",
        "policy_input_digest", "delivery_mode", "primer_depth", "council_seats",
        "requested_lanes", "required_lanes", "delivery_council_required",
    }
    optional = {"supersedes_receipt_id", "policy_inputs", "review_context", "small_change", "readiness_basis"}
    errors: list[str] = []
    keys = set(record)
    if required - keys:
        errors.append("review_policy_receipt missing fields: " + ", ".join(sorted(required - keys)))
    if keys - required - optional:
        errors.append("review_policy_receipt has unsupported fields: " + ", ".join(sorted(keys - required - optional)))
    if record.get("delivery_mode") not in DELIVERY_MODES:
        errors.append("review_policy_receipt delivery_mode is invalid")
    for field in ("council_seats", "requested_lanes", "required_lanes"):
        value = record.get(field)
        if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
            errors.append(f"review_policy_receipt {field} must be a string list")
    if not isinstance(record.get("delivery_council_required"), bool):
        errors.append("review_policy_receipt delivery_council_required must be boolean")
    for field in ("receipt_id", "policy_input_digest", "primer_depth"):
        if not isinstance(record.get(field), str) or not str(record.get(field)).strip():
            errors.append(f"review_policy_receipt {field} must be a non-empty string")
    for field in ("schema_version", "evaluator_version"):
        if not isinstance(record.get(field), int) or isinstance(record.get(field), bool):
            errors.append(f"review_policy_receipt {field} must be an integer")
    if "small_change" in record:
        lane = record["small_change"]
        if (not isinstance(lane, dict) or set(lane) != {"selection", "effective_lane", "reasons"}
                or not isinstance(lane["selection"], dict)
                or lane["effective_lane"] not in ("small", "ordinary")
                or not isinstance(lane["reasons"], list)
                or any(not isinstance(reason, str) or not reason for reason in lane["reasons"])
                or bool(lane["reasons"]) != (lane["effective_lane"] == "ordinary")):
            errors.append("review_policy_receipt small_change requires the admission selection, lane and escalation reasons")
        elif lane["effective_lane"] == "small" and (
            record.get("required_lanes") != ["code-reviewer"] or record.get("council_seats") != []
            or record.get("delivery_council_required") is not False
        ):
            errors.append("a small review receipt requires the code reviewer and no council")
    if "policy_inputs" in record:
        inputs = record["policy_inputs"]
        if not isinstance(inputs, dict) or set(inputs) != {"changes", "project_policy_sha256"}:
            errors.append("review_policy_receipt policy_inputs must contain changes and project_policy_sha256")
        else:
            sha256_pattern = r"[0-9a-f]{64}"
            if not isinstance(inputs["project_policy_sha256"], str) or not re.fullmatch(sha256_pattern, inputs["project_policy_sha256"]):
                errors.append("review_policy_receipt policy_inputs project_policy_sha256 is invalid")
            changes = inputs["changes"]
            if not isinstance(changes, list):
                errors.append("review_policy_receipt policy_inputs changes must be a list")
            else:
                seen = set()
                for entry in changes:
                    if (not isinstance(entry, dict) or set(entry) != {"change_id", "kind", "sha256"}
                            or any(not isinstance(entry.get(key), str) or not entry[key] for key in ("change_id", "kind", "sha256"))
                            or not re.fullmatch(sha256_pattern, entry["sha256"])):
                        errors.append("review_policy_receipt policy_inputs change entry is invalid")
                        continue
                    if entry["change_id"] in seen:
                        errors.append("review_policy_receipt policy_inputs change_id is duplicated")
                    seen.add(entry["change_id"])
    if "review_context" in record:
        errors.extend(_review_context_errors(record["review_context"]))
    if "readiness_basis" in record and not _valid_readiness_basis(record["readiness_basis"]):
        errors.append("review_policy_receipt readiness_basis is invalid")
    return tuple(errors)


def has_reprepare_marker(wave_text: str) -> bool:
    return bool(
        re.search(
            rf"(?mi)^review-policy-reprepare-required:\s*true\s*$",
            wave_text,
        )
    )


def set_reprepare_marker(wave_text: str, required: bool) -> str:
    line = f"{REVIEW_POLICY_REPREPARE_MARKER}: {'true' if required else 'false'}"
    pattern = re.compile(
        rf"(?mi)^{re.escape(REVIEW_POLICY_REPREPARE_MARKER)}:\s*(?:true|false)\s*$"
    )
    if pattern.search(wave_text):
        return pattern.sub(line, wave_text, count=1)
    header_end = wave_text.find("\n## ")
    if header_end < 0:
        return wave_text.rstrip() + "\n" + line + "\n"
    return wave_text[:header_end].rstrip() + "\n" + line + wave_text[header_end:]


def contained_relative_path(root: Path, relative: str) -> Path:
    """Resolve a registry destination without permitting symlink escape."""
    from path_containment import contained_resolved_path


    root_real = root.resolve(strict=True)
    target = root / relative
    cursor = root
    for part in Path(relative).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError(f"review-policy carrier may not traverse symlink: {relative}")
    resolved = target.resolve(strict=False)
    if contained_resolved_path(root_real, resolved) is None:
        raise ValueError(f"review-policy carrier escapes root: {relative}")
    return target


__all__ = [
    "DELIVERY_MODES", "FRESH_INSTALL_DELIVERY_MODE",
    "FULL_COUNCIL_TRIGGER_FIELDS", "FULL_COUNCIL_TRIGGER_TOKENS",
    "GENESIS_RECEIPT_PARENT",
    "LIFECYCLE_RECONCILER_CARRIERS", "RETIRED_LIFECYCLE_TOKENS", "SCAFFOLD_DOCS",
    "SCAFFOLD_DOC_NAMES", "scaffold_docs",
    "REVIEW_LANE_ORDER", "REVIEW_POLICY_CARRIER_REGISTRY",
    "REVIEW_POLICY_EVALUATOR_VERSION", "REVIEW_POLICY_RECEIPT_RECORD_TYPE",
    "REVIEW_POLICY_REPREPARE_MARKER", "REVIEW_POLICY_SCHEMA_VERSION",
    "UPGRADE_POLICY_BLOCK", "UPGRADE_POLICY_MARKER_BEGIN",
    "UPGRADE_POLICY_MARKER_END",
    "TARGETED_DEFAULT_COUNCIL_REDUCTION_MIN",
    "TARGETED_DEFAULT_LANE_REDUCTION_MIN",
    "ReviewPolicyCarrier", "build_policy_receipt", "contained_relative_path",
    "current_policy_receipt", "delivery_council_required", "derive_receipt_id",
    "extract_full_council_triggers",
    "review_policy_carriers",
    "extract_requested_review_lanes", "has_reprepare_marker",
    "migrate_wave_review_policy", "normalize_wave_review_policy",
    "policy_input_digest", "readiness_narrowing_covers", "receipt_semantic_fields", "select_required_review_lanes",
    "set_reprepare_marker", "targeted_default_adoption_allowed",
    "validate_policy_receipt",
]
