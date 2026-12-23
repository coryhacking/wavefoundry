"""Record vocabulary: what the two lifecycle tiers are called in their records (wave 1z8mm).

A downstream fork edits the constants below at merge time, the same way it
edits the record roots in ``record_paths``. Nothing is read from
configuration. Every production reader and writer of a record marker takes the
marker from here, so a fork with a different vocabulary (for example a
container record ``set.md`` holding a ``## Waves`` member list) runs
unmodified.

A token is vocabulary when its text embeds a tier name or is the container
record filename; everything else in a record is fixed (``events.jsonl``,
``## Progress Log``, ``Status:``, the ``<!-- wave:* -->`` marker fences and so
on). The defaults are today's names, so an unedited profile changes nothing.

The profile also owns the change-kind token of a change id (wave 1zimf): the
fixed ``CORE_CHANGE_KINDS`` plus a distribution's ``EXTRA_CHANGE_KINDS``, so
lint, the server and the lifecycle-id CLI take their kinds from here. It also
names the kinds no creation path mints any more, ``RETIRED_CHANGE_KINDS``
(wave 1zli8), which stay in the grammar so existing ids keep linting.

The module exports strings and regex-escaped fragments, not whole patterns:
each consuming site keeps its own grammar (anchoring, backticks, case, legacy
aliases) around the fragment.

The profile also names the role-based council review protocol,
``COUNCIL_DISPLAY_NAME`` (wave 200ey, default "Wave Council"): the renderer's
own strings, role and prompt docs it creates fresh from a seed, and server and
lint messages follow it, while seed prose read raw by agents, docs already
rendered, the legacy ``Prepare-phase Wave Council [prepare-council]`` checkpoint
format, diagnostic codes and recorded history keep the default name. A
distribution's earlier council signoff key spellings are declared in
``EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS``.

Which labels and headings a profile may use, and how readers must match them,
is stated once in ``docs/architecture/layering-rules.md`` (vocabulary profile
paragraph); ``validation_errors`` enforces the profile half of it.

Stdlib-only and import-cheap; validated at import, failing closed.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import re

# ---------------------------------------------------------------------------
# Fork-editable constants
# ---------------------------------------------------------------------------

# Tier names, singular and plural.
CONTAINER_NAME = "Wave"
CONTAINER_NAME_PLURAL = "Waves"
ITEM_NAME = "Spec"
ITEM_NAME_PLURAL = "Specs"

# Optional outcome record, separate from the two delivery lifecycle tiers.
ARC_NAME = "Arc"
ARC_KIND = "arc"

# Container record.
RECORD_FILENAME = "wave.md"
ID_KEY = "wave-id"  # written as ``wave-id: `<id>` ``
RECORD_TITLE = "# Wave Record"
SUMMARY_HEADING = "## Wave Summary"

# Work items, as listed in the container record and headed in their own docs.
MEMBER_HEADING = "## Specs"
MEMBER_ID_LABEL = "Spec ID"
MEMBER_STATUS_LABEL = "Spec Status"

# The label a work-item document (and a plan overview) uses to name its container.
BACKREF_LABEL = "Wave"

# The vocabulary of records under ``record_paths.ARCHIVE_ROOT`` (wave 1z8ts):
# ``None`` reads the archive with the constants above; otherwise a mapping of
# exactly the twelve field names above (``FIELD_NAMES``) to the names the
# archived records were written with. Validated at import like the live ones.
ARCHIVE_PROFILE: "dict[str, str] | None" = None

# Change kinds a distribution adds to the core kinds below (wave 1zimf), each
# lowercase ASCII letters and digits, 2 to 16 characters, starting with a
# letter. They apply to live and archived records alike. Kinds are additive:
# removing one that existing records use makes those records fail lint by name.
EXTRA_CHANGE_KINDS: tuple[str, ...] = ()

# Keep retired kinds in EXTRA_CHANGE_KINDS for historical records. Map each
# retired extra to one line of guidance for new work (at most 200 characters).
EXTRA_RETIRED_CHANGE_KINDS: dict[str, str] = {}

# Names of the tier-named lifecycle prompts (wave 1zyb4, change 1zxnw): a
# mapping of a ``DEFAULT_PROMPT_NAMES`` key to ``{"slug": ..., "shortcut":
# ..., "aliases": [...]}`` (aliases optional, default none). A key left out
# keeps its default name. The renderer moves already-rendered prompts and
# records the names it applied in the prompt-surface manifest.
PROMPT_NAME_OVERRIDES: "dict[str, dict[str, object]]" = {}

# A distribution's own earlier council signoff key spellings (wave 200ey,
# change 200ew): a mapping of the earlier key to ``council-readiness`` or
# ``council-delivery``. Approvals recorded under the earlier key stay council
# approvals and new input naming it is recorded under the current key. The
# framework's own earlier spellings (``wave-council-readiness`` and
# ``wave-council-delivery``) are built in and need no entry.
EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS: "dict[str, str]" = {}

# A distribution's earlier council actor names. Read/replay compatibility only:
# new evidence always writes council-chair, historical ledgers stay unchanged,
# and aliases remain one identity for repair/reverification independence.
# Repeated aliases are harmless. This declaration is reloaded with the profile.
EXTRA_LEGACY_COUNCIL_ACTORS: tuple[str, ...] = ()

# The display name of the role-based council review protocol (wave 200ey,
# change 200ew). The renderer's own strings (the ``wf-council`` skill
# description), role and prompt docs it creates fresh from a seed, and server
# and lint messages follow it. Seed prose read raw by agents, docs already
# rendered, the legacy checkpoint line format, diagnostic codes and recorded
# history do not.
COUNCIL_DISPLAY_NAME: str = "Wave Council"

# The indefinite article before each tier name in renderer-owned prose (wave
# 2134s, change 2134r): "a" or "an", declared because it follows the sound,
# not the spelling ("an Item", "a Unit").
CONTAINER_NAME_ARTICLE: str = "a"
ITEM_NAME_ARTICLE: str = "a"

# ---------------------------------------------------------------------------
# Derived forms (not edited)
# ---------------------------------------------------------------------------

# The council display name the seeds and shipped docs are written with (fixed,
# not edited): ``localize_council_name`` rewrites it to ``COUNCIL_DISPLAY_NAME``.
SHIPPED_COUNCIL_DISPLAY_NAME = "Wave Council"


def localize_council_name(text: str) -> str:
    """``text`` with each exact ``SHIPPED_COUNCIL_DISPLAY_NAME`` replaced by
    ``COUNCIL_DISPLAY_NAME`` (wave 200ey, change 200ew). The identity under the
    default profile. Apply it to framework-owned text only: a seed body being
    materialized fresh, or a tool description."""
    if COUNCIL_DISPLAY_NAME == SHIPPED_COUNCIL_DISPLAY_NAME:
        return text
    return text.replace(SHIPPED_COUNCIL_DISPLAY_NAME, COUNCIL_DISPLAY_NAME)


def tier_noun(tier: str, *, plural: bool = False, title: bool = False, article: bool = False) -> str:
    """A tier name for renderer-owned prose (wave 2134s, change 2134r).

    ``tier`` is ``"container"`` (a wave by default) or ``"item"`` (a spec).
    Lower case unless ``title``, which keeps the declared capitalisation;
    ``article`` prefixes the declared indefinite article (singular only).
    Under the default profile ``tier_noun("container", article=True)`` is
    ``"a wave"``.
    """
    if tier == "container":
        name, plural_name, art = CONTAINER_NAME, CONTAINER_NAME_PLURAL, CONTAINER_NAME_ARTICLE
    elif tier == "item":
        name, plural_name, art = ITEM_NAME, ITEM_NAME_PLURAL, ITEM_NAME_ARTICLE
    else:
        raise ValueError(f"unknown tier: {tier!r}")
    noun = plural_name if plural else name
    if not title:
        noun = noun.lower()
    if article and not plural:
        noun = f"{art} {noun}"
    return noun


# Distributions retaining the previous stock tier keep the same planning
# shortcuts, filenames and document nouns as the current stock profile.
SHIPPED_ITEM_NAME = "Spec"
_STOCK_ITEM_NAMES = (SHIPPED_ITEM_NAME, "Change")

_PLANNING_NOUN_FORMS = ("doc", "docs", "article", "documents", "hyphen")


def planning_noun(form: str = "doc") -> str:
    """The noun for the planning document in renderer and message strings that
    compose it from the profile (wave 23lxd, change 23myn Requirement 10).

    Under either stock item name it is "spec" ("specs" for ``docs`` and
    ``documents``, "a spec" for ``article``). Under any other ITEM_NAME it is
    the item form those strings used before: "<item> doc", "<item> docs",
    "<article> <item> doc" (with ITEM_NAME_ARTICLE), "<item> documents" or the
    hyphenated "<item>-doc". Read at call time, so a patched profile applies.
    """
    if form not in _PLANNING_NOUN_FORMS:
        raise ValueError(f"unknown planning noun form: {form!r}")
    if ITEM_NAME in _STOCK_ITEM_NAMES:
        return {"doc": "spec", "docs": "specs", "article": "a spec",
                "documents": "specs", "hyphen": "spec"}[form]
    item = ITEM_NAME.lower()
    return {"doc": f"{item} doc", "docs": f"{item} docs", "article": f"{ITEM_NAME_ARTICLE} {item} doc",
            "documents": f"{item} documents", "hyphen": f"{item}-doc"}[form]


PREVIOUS_STATUS_LABEL = f"Previous {MEMBER_STATUS_LABEL}"

# The change-kind token of a change id (``<prefix>-<kind> <slug>``), wave
# 1zimf. The core kinds are fixed, not edited by a distribution; the one source
# of kinds for lint, the server and the lifecycle-id CLI is CHANGE_KINDS.
CORE_CHANGE_KINDS = ("bug", "feat", "enh", "change", "doc", "debt", "ref", "task", "maint", "ops")
# Tokens that already name other lifecycle ids, so never a change kind: the
# lifecycle-id CLI's wave kind, memory ids, scanner finding ids, decision records,
# and the migrated journal files the upgrade writes into wave folders.
# Fixed historical kinds remain reserved after an arc rename so old record
# IDs can never be minted as delivery items. The configured arc kind is also
# reserved. Arc validation uses the same fixed set minus its own legacy token.
_FIXED_ARTIFACT_KIND_TOKENS = frozenset({"wave", "mem", "sec", "adr", "contract", "jrnl", "arc"})
RESERVED_KIND_TOKENS = frozenset(_FIXED_ARTIFACT_KIND_TOKENS
                                 | ({ARC_KIND} if isinstance(ARC_KIND, str) else set()))
_EXTRA_CHANGE_KIND_RE = re.compile(r"[a-z][a-z0-9]{1,15}")
# Derived only from a valid tuple; an invalid declaration is reported by
# validate() below, at import, rather than raised here.
CHANGE_KINDS = CORE_CHANGE_KINDS + (
    tuple(EXTRA_CHANGE_KINDS) if isinstance(EXTRA_CHANGE_KINDS, tuple)
    and all(isinstance(kind, str) for kind in EXTRA_CHANGE_KINDS) else ()
)
CHANGE_KIND_RE = "(?:" + "|".join(re.escape(kind) for kind in CHANGE_KINDS) + ")"


# The tier-named lifecycle prompts (wave 1zyb4, change 1zxnw). Fixed, not
# edited: a distribution renames one through PROMPT_NAME_OVERRIDES above. A
# key is a stable identifier, not a file name: it stays when a default slug is
# renamed (see EARLIER_DEFAULT_PROMPT_SLUGS). The public prompt is
# ``docs/prompts/<slug>.prompt.md``, the agent body
# ``docs/prompts/agents/<slug>.prompt.md`` and the skill (where the framework
# registers one) ``wf-<slug>``.
DEFAULT_PROMPT_NAMES: "dict[str, dict[str, object]]" = {
    "plan-change": {"slug": "plan-spec", "shortcut": "Plan spec", "aliases": ("Plan change",)},
    "create-wave": {"slug": "create-wave", "shortcut": "Create wave", "aliases": ()},
    "add-change-to-wave": {
        "slug": "add-spec-to-wave", "shortcut": "Add spec to wave", "aliases": ("Add change to wave",),
    },
    "remove-change-from-wave": {
        "slug": "remove-spec-from-wave", "shortcut": "Remove spec from wave",
        "aliases": ("Remove change from wave",),
    },
    "prepare-wave": {"slug": "prepare-wave", "shortcut": "Prepare wave", "aliases": ("Ready wave",)},
    "implement-wave": {"slug": "implement-wave", "shortcut": "Implement wave", "aliases": ()},
    "implement-change": {
        "slug": "implement-spec", "shortcut": "Implement spec", "aliases": ("Implement change",),
    },
    "pause-wave": {"slug": "pause-wave", "shortcut": "Pause wave", "aliases": ()},
    "review-wave": {"slug": "review-wave", "shortcut": "Review wave", "aliases": ()},
    "close-wave": {"slug": "close-wave", "shortcut": "Close wave", "aliases": ()},
    "close-change": {"slug": "close-spec", "shortcut": "Close spec", "aliases": ("Close change",)},
    "plan-arc": {"slug": "plan-arc", "shortcut": "Plan arc", "aliases": ("Plan initiative",)},
}
# The default slug a key had before its default was renamed. A repository
# rendered under the earlier default has no ``prompt_names`` entry for the key,
# and its manifest still registers the earlier doc: that registration is the
# authority to move it (``applied_prompt_slugs``). These are not retired names;
# a distribution may use one for another key. Naming that earlier doc is this
# table's only job: no default name is derived from the words of these slugs
# (see PLANNING_PROMPT_ROLES).
EARLIER_DEFAULT_PROMPT_SLUGS: "dict[str, str]" = {
    "plan-change": "plan-change",
    "add-change-to-wave": "add-change-to-wave",
    "remove-change-from-wave": "remove-change-from-wave",
    "implement-change": "implement-change",
    "close-change": "close-change",
}
# The role of each planning prompt, for a custom planning vocabulary: the
# phrase its fresh default name is built from, with ``{item}`` standing for
# ``planning_noun()`` and ``{container}`` for ``tier_noun("container")``. The
# keys are the EARLIER_DEFAULT_PROMPT_SLUGS keys. A phrase holds a verb, a
# preposition and placeholders only, never a tier name, so a distribution's
# source rewrite of the tier words leaves every phrase as it is.
PLANNING_PROMPT_ROLES: "dict[str, str]" = {
    "plan-change": "plan {item}",
    "add-change-to-wave": "add {item} to {container}",
    "remove-change-from-wave": "remove {item} from {container}",
    "implement-change": "implement {item}",
    "close-change": "close {item}",
}
# Framework prompt slugs a renamed prompt may not take: the untiered and
# product-named prompts, the agent bodies without a public twin, the retired
# names and the prompt index.
FIXED_PROMPT_SLUGS: tuple[str, ...] = (
    "review-plan", "memory-review", "council-review", "archetype-council", "red-team-review",
    "evaluate-decision", "envision-project", "explain", "author-behavior-contract", "refresh-techdocs", "plan-initiative", "codebase-cleanup-review", "package-wavefoundry",
    "install-wavefoundry", "upgrade-wavefoundry", "framework-config-review",
    "agent-routing-concurrency", "start-dashboard", "stop-dashboard", "restart-dashboard",
    "init-wave-context", "upgrade-wave-context", "performance-reviewer", "security-reviewer",
    "interrogate-plan", "plan-feature", "implement-feature", "finalize-feature", "index",
)
# The renderer's skills that no mapped prompt names (a copy: this module cannot
# import the renderer; a test pins it to the registry), and the retired skill
# folder names the renderer removes on every render.
FIXED_SKILL_NAMES: tuple[str, ...] = (
    "wf-review-plan", "wf-evaluate-decision", "wf-memory-review", "wf-council", "wf-investigate",
    "wf-stats", "wf-upgrade", "wf-package", "wf-code-cleanup", "wf-techdocs", "wf-envision", "wf-explain", "wf-contract",
)
FIXED_STALE_SKILL_NAMES: tuple[str, ...] = ("auto-guru", "wf-interrogate-plan", "wf-plan-feature", "wf-plan-initiative")
# The Investigator role has lookup names but no prompt file in the manifest.
_INVESTIGATOR_LOOKUPS = ("investigate", "wf-investigate")
# The framework's untiered public shortcuts (a test pins them to the manifest).
FIXED_PROMPT_SHORTCUTS: tuple[str, ...] = (
    "Init Wavefoundry", "Start dashboard", "Stop dashboard", "Restart dashboard",
    "Upgrade Wavefoundry", "Package Wavefoundry", "Review memories", "Review plan",
    "Red-team review", "Refresh TechDocs", "Envision project", "Explain", "Author behavior contract",
)
_PROMPT_SLUG_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
_PROMPT_NAME_MAX = 64
_SHORTCUT_FORBIDDEN = ("`", "*", "|", "[", "]")
_PROMPT_SPEC_FIELDS = ("slug", "shortcut", "aliases")


def _prompt_spec(default: "dict[str, object]", spec: object) -> "dict[str, object]":
    """One derived entry: ``spec`` when it is usable, else ``default`` (an
    unusable override is reported by ``prompt_name_errors`` at import)."""
    if not isinstance(spec, dict):
        return dict(default)
    aliases = spec.get("aliases", ())
    if not isinstance(aliases, (list, tuple)):
        aliases = ()
    return {
        "slug": spec.get("slug", default["slug"]),
        "shortcut": spec.get("shortcut", default["shortcut"]),
        "aliases": tuple(aliases),
    }


def custom_planning_vocabulary() -> bool:
    return ITEM_NAME not in _STOCK_ITEM_NAMES or CONTAINER_NAME != "Wave"


def _custom_planning_defaults(manifest: dict) -> dict:
    """Names for the five renamed prompts in one distribution checkout.

    A key the manifest registers or records keeps that name. Any other key is
    named from its role (``PLANNING_PROMPT_ROLES``) and the profile's planning
    and container nouns; no slug is read to build it, so the names hold
    whatever a distribution's rename does to the earlier default slugs.
    """
    manifest = normalize_prompt_manifest(manifest)
    applied = applied_prompt_slugs(manifest.get("prompt_names"), registered_prompt_docs(manifest))
    entries = manifest.get("public_prompt_surface")
    if not isinstance(entries, list):
        entries = []
    registered = {
        entry["doc"]: entry for entry in entries
        if isinstance(entry, dict) and isinstance(entry.get("doc"), str)
    }
    recorded = manifest.get("prompt_names") or {}
    defaults = {}
    for key in EARLIER_DEFAULT_PROMPT_SLUGS:
        slug = applied[key]
        entry = registered.get(f"docs/prompts/{slug}.prompt.md")
        if entry is not None or key in recorded:
            # Only a manifest registration or recorded slug establishes ownership.
            shipped = DEFAULT_PROMPT_NAMES[key]
            shortcut = shipped["shortcut"] if slug == shipped["slug"] else slug.replace("-", " ").capitalize()
            aliases = shipped["aliases"] if slug == shipped["slug"] else ()
            row = dict(slug=slug, shortcut=shortcut, aliases=aliases)
            if entry is not None:
                for field in ("shortcut", "aliases"):
                    if field in entry:
                        row[field] = entry[field]
                if "aliases" not in entry and isinstance(row["shortcut"], str):
                    row["aliases"] = tuple(alias for alias in aliases if alias.casefold() != row["shortcut"].casefold())
        else:
            phrase = PLANNING_PROMPT_ROLES[key].format(item=planning_noun(), container=tier_noun("container"))
            row = dict(slug="-".join(phrase.split()), shortcut=phrase[:1].upper() + phrase[1:], aliases=())
        defaults[key] = row
    return defaults


def _planning_overrides(overrides: dict, manifest: dict) -> dict:
    """Compose partial explicit overrides with the known names for this checkout."""
    effective = _custom_planning_defaults(manifest)
    for key, value in overrides.items():
        if key in effective and isinstance(value, dict):
            effective[key] = {**effective[key], **value}
            if "slug" in value and "aliases" not in value:
                effective[key]["aliases"] = ()
        else:
            effective[key] = value
    return effective


def derive_prompt_names(overrides: object = None, *, manifest: dict | None = None) -> dict:
    overrides = PROMPT_NAME_OVERRIDES if overrides is None else overrides
    names = {key: dict(default) for key, default in DEFAULT_PROMPT_NAMES.items()}
    if isinstance(overrides, dict):
        if custom_planning_vocabulary():
            overrides = _planning_overrides(overrides, manifest or {})
        for key, spec in overrides.items():
            if key in names:
                names[key] = _prompt_spec(names[key], spec)
    return names


def _shortcut_problem(value: object) -> "str | None":
    if not isinstance(value, str):
        return "must be a string"
    if not value or value != value.strip() or "\n" in value or "\r" in value:
        return "must be a non-empty single line without surrounding spaces"
    if len(value) > _PROMPT_NAME_MAX:
        return f"must be at most {_PROMPT_NAME_MAX} characters"
    if any(char in value for char in _SHORTCUT_FORBIDDEN):
        return "must not contain `, *, |, [ or ]"
    return None


def prompt_name_errors(overrides: object = None, *, manifest: dict | None = None) -> list[str]:
    """Every problem with ``PROMPT_NAME_OVERRIDES`` (default: the live
    constant); empty when valid. Each message names the constant and the key."""
    overrides = PROMPT_NAME_OVERRIDES if overrides is None else overrides
    label = "PROMPT_NAME_OVERRIDES"
    if not isinstance(overrides, dict):
        return [f"{label} must be a dict of prompt key to name, not {type(overrides).__name__}"]
    if custom_planning_vocabulary():
        overrides = _planning_overrides(overrides, manifest or {})
    errors: list[str] = []
    for key, spec in overrides.items():
        if key not in DEFAULT_PROMPT_NAMES:
            errors.append(f"{label} key {key!r} is not a tier-named lifecycle prompt "
                          f"(known: {', '.join(DEFAULT_PROMPT_NAMES)})")
            continue
        if not isinstance(spec, dict):
            errors.append(f"{label}[{key!r}] must be a dict with 'slug', 'shortcut' and optional 'aliases'")
            continue
        unknown = sorted(str(name) for name in spec if name not in _PROMPT_SPEC_FIELDS)
        if unknown:
            errors.append(f"{label}[{key!r}] has unknown field(s): {', '.join(unknown)}")
        for name in ("slug", "shortcut"):
            if name not in spec:
                errors.append(f"{label}[{key!r}] is missing {name!r}")
        slug = spec.get("slug")
        if "slug" in spec and (not isinstance(slug, str) or not _PROMPT_SLUG_RE.fullmatch(slug)
                               or len(slug) > _PROMPT_NAME_MAX):
            errors.append(f"{label}[{key!r}] slug {slug!r} must match "
                          f"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$ and be at most {_PROMPT_NAME_MAX} characters")
        elif isinstance(slug, str):
            if slug in FIXED_PROMPT_SLUGS or slug in _INVESTIGATOR_LOOKUPS:
                errors.append(f"{label}[{key!r}] slug {slug!r} is a fixed framework prompt slug")
            skill = f"wf-{slug}"
            if skill in FIXED_SKILL_NAMES or skill in FIXED_STALE_SKILL_NAMES:
                errors.append(f"{label}[{key!r}] skill name {skill!r} is a fixed or retired framework skill")
        if "shortcut" in spec:
            problem = _shortcut_problem(spec["shortcut"])
            if problem:
                errors.append(f"{label}[{key!r}] shortcut {spec['shortcut']!r} {problem}")
        aliases = spec.get("aliases", ())
        if not isinstance(aliases, (list, tuple)):
            errors.append(f"{label}[{key!r}] aliases must be a list of strings")
        else:
            for alias in aliases:
                problem = _shortcut_problem(alias)
                if problem:
                    errors.append(f"{label}[{key!r}] alias {alias!r} {problem}")
    if errors:
        return errors
    names = derive_prompt_names(overrides)
    overridden = set(overrides)
    by_slug: "dict[str, list[str]]" = {}
    for key, entry in names.items():
        by_slug.setdefault(entry["slug"], []).append(key)
    for slug, keys in by_slug.items():
        if len(keys) > 1:
            named = sorted(set(keys) & overridden) or keys
            errors.append(f"{label} key(s) {', '.join(map(repr, named))}: slug {slug!r} is used by "
                          f"{' and '.join(map(repr, keys))}")
    phrases: "dict[str, list[tuple[str, str]]]" = {}
    for shortcut_text in FIXED_PROMPT_SHORTCUTS + _INVESTIGATOR_LOOKUPS:
        phrases.setdefault(shortcut_text.casefold(), []).append(("a fixed framework shortcut", shortcut_text))
    for key, entry in names.items():
        for phrase in (entry["shortcut"], *entry["aliases"]):
            phrases.setdefault(phrase.casefold(), []).append((repr(key), phrase))
    for folded, owners in phrases.items():
        if len(owners) > 1:
            keys = sorted({owner for owner, _ in owners if owner.strip("'") in overridden})
            if not keys:
                keys = sorted({owner for owner, _ in owners if owner.startswith("'")})
            errors.append(f"{label} key(s) {', '.join(keys)}: shortcut or alias {owners[0][1]!r} "
                          f"is used by {' and '.join(owner for owner, _ in owners)} (compared case-insensitively)")
    default_owner = {default["slug"]: key for key, default in DEFAULT_PROMPT_NAMES.items()}
    for start in sorted(overridden):
        seen = [start]
        current = start
        while True:
            nxt = default_owner.get(names[current]["slug"])
            if nxt is None or nxt == current:
                break
            if nxt == start:
                errors.append(f"{label} key {start!r}: rename cycle {' -> '.join(seen + [start])}")
                break
            if nxt in seen:
                break
            seen.append(nxt)
            current = nxt
    return errors


# Initialized after the applied-name reader below.
_repository_names = ContextVar("repository_prompt_names", default=None)


@contextmanager
def using_prompt_names(names):
    token = _repository_names.set(names)
    try:
        yield
    finally:
        _repository_names.reset(token)


def current_prompt_names() -> dict:
    return _repository_names.get() or PROMPT_NAMES


def prompt_slug(key: str) -> str:
    """The slug of a mapped lifecycle prompt in this profile."""
    return current_prompt_names()[key]["slug"]


def prompt_doc(key: str) -> str:
    """The public prompt path, ``docs/prompts/<slug>.prompt.md``."""
    return f"docs/prompts/{prompt_slug(key)}.prompt.md"


def agent_prompt_doc(key: str) -> str:
    """The agent body path, ``docs/prompts/agents/<slug>.prompt.md``."""
    return f"docs/prompts/agents/{prompt_slug(key)}.prompt.md"


def skill_name(key: str) -> str:
    """The skill name, ``wf-<slug>``."""
    return f"wf-{prompt_slug(key)}"


def shortcut(key: str) -> str:
    """The shortcut phrase, for example ``Prepare wave``."""
    return current_prompt_names()[key]["shortcut"]


def shortcut_aliases(key: str) -> "tuple[str, ...]":
    """The alias phrases, for example ``("Ready wave",)``."""
    return tuple(current_prompt_names()[key]["aliases"])


def title_case(phrase: str) -> str:
    """Each word's first letter upper-cased (``Prepare wave`` -> ``Prepare Wave``)."""
    return " ".join(word[:1].upper() + word[1:] for word in phrase.split(" "))


def shortcut_title(key: str) -> str:
    """The shortcut in title case, as prompt headings write it."""
    return title_case(shortcut(key))


_PROMPT_HEADING_RE = re.compile(r"\A# [^\r\n]*")
_PROMPT_SHORTCUT_LINE_RE = re.compile(r"(?m)^Shortcut: [^\r\n]*")


def shortcut_line(key: str) -> str:
    """The ``Shortcut:`` line of a lifecycle prompt in this profile, with the
    singular ``| Alias:`` form for one alias and ``| Aliases:`` for several."""
    line = f"Shortcut: **`{shortcut(key)}`**"
    aliases = shortcut_aliases(key)
    if aliases:
        label = "Alias" if len(aliases) == 1 else "Aliases"
        line += f" | {label}: " + ", ".join(f"**`{alias}`**" for alias in aliases)
    return line


def localize_prompt_template(key: str, text: str) -> str:
    """A shipped lifecycle prompt template in this profile's names: only its
    line-1 ``# `` heading (the shortcut in title case) and its first
    ``Shortcut:`` line are rewritten; other text is kept. The identity under the
    default names. Apply it to a shipped template only."""
    text = _PROMPT_HEADING_RE.sub(lambda _m: f"# {shortcut_title(key)}", text, count=1)
    return _PROMPT_SHORTCUT_LINE_RE.sub(lambda _m: shortcut_line(key), text, count=1)


def prompt_names_record_problems(record: object) -> list[str]:
    """Problems with a manifest ``prompt_names`` object (key to applied slug)."""
    if not isinstance(record, dict):
        return ["prompt_names must be an object of prompt key to applied slug"]
    problems: list[str] = []
    for key, slug in record.items():
        if key not in DEFAULT_PROMPT_NAMES:
            problems.append(f"prompt_names key {key!r} is not a tier-named lifecycle prompt")
        elif not isinstance(slug, str) or not _PROMPT_SLUG_RE.fullmatch(slug) or len(slug) > _PROMPT_NAME_MAX:
            problems.append(f"prompt_names[{key!r}] slug {slug!r} is not a valid prompt slug")
    return problems


def normalize_prompt_manifest(manifest: dict) -> dict:
    """Return one registration per doc, merging only compatible cross-list copies."""
    rows = {}
    for collection, field in (("public_prompt_surface", "doc"), ("public_prompts", "path")):
        entries = manifest.get(collection, [])
        if not isinstance(entries, list):
            raise ValueError(f"{collection} must be a list")
        seen = set()
        for index, entry in enumerate(entries):
            label = f"{collection}[{index}]"
            doc = entry.get(field) if isinstance(entry, dict) else None
            if (not isinstance(doc, str) or not doc.strip() or doc != doc.strip()
                    or "\\" in doc or ":" in doc or any(p in ("", ".", "..") for p in doc.split("/"))):
                raise ValueError(f"{label} requires a repository-relative {field} ({doc!r})")
            row = dict(entry)
            if field == "path":
                del row["path"]
                row["doc"] = doc
                if "command" in row:
                    if row.setdefault("shortcut", row["command"]) != row["command"]:
                        raise ValueError(f"{label}: conflicting command and shortcut for {doc}")
            if entry.get("doc", doc) != doc or entry.get("path", doc) != doc:
                raise ValueError(f"{label}: conflicting paths {entry.get('doc')!r} and {entry.get('path')!r}")
            aliases = row.get("aliases", [])
            if not isinstance(aliases, list) or any(
                not isinstance(value, str) or not value.strip()
                for value in [row.get("shortcut"), *aliases]
            ):
                raise ValueError(f"{label}: invalid shortcut or aliases for {doc}")
            if doc in seen:
                raise ValueError(f"{label}: duplicate registration for {doc}")
            seen.add(doc)
            merged = rows.setdefault(doc, {})
            for key, value in row.items():
                if key in merged and merged[key] != value:
                    raise ValueError(f"{label}: conflicting {key} for {doc}")
                merged[key] = value
    phrases = {}
    for doc, row in rows.items():
        for phrase in (row["shortcut"], *row.get("aliases", [])):
            owner = phrases.setdefault(phrase.strip().casefold(), doc)
            if owner != doc:
                raise ValueError(f"conflicting phrase {phrase!r} for {owner} and {doc}")
    if "public_prompts" not in manifest:
        return manifest
    result = dict(manifest, public_prompt_surface=list(rows.values()))
    del result["public_prompts"]
    return result


def registered_prompt_docs(manifest: object) -> "frozenset[str]":
    """The ``doc`` paths a prompt-surface manifest registers in
    ``public_prompt_surface``; empty when the manifest has no such list."""
    if isinstance(manifest, dict) and "public_prompts" in manifest:
        manifest = normalize_prompt_manifest(manifest)
    entries = manifest.get("public_prompt_surface") if isinstance(manifest, dict) else None
    if not isinstance(entries, list):
        return frozenset()
    return frozenset(
        entry["doc"] for entry in entries
        if isinstance(entry, dict) and isinstance(entry.get("doc"), str)
    )


def applied_prompt_slugs(record: object, registered_docs: "Iterable[str]" = ()) -> "dict[str, str]":
    """Every key's applied slug from a manifest ``prompt_names`` object
    (``None`` when absent: every key at its default). Raises ``ValueError``
    naming the problems when the object is invalid.

    A key whose default was renamed (``EARLIER_DEFAULT_PROMPT_SLUGS``) is
    applied at its earlier default when all of these hold: the record has no
    entry for the key, ``registered_docs`` (the manifest's public prompt docs)
    registers the earlier doc, and the earlier slug is not another key's
    applied slug. Every reader of applied names passes the manifest's docs, so
    the renderer, the server and lint agree on where a prompt is.
    """
    applied = {key: default["slug"] for key, default in DEFAULT_PROMPT_NAMES.items()}
    recorded: "dict[str, str]" = {}
    if record is not None:
        problems = prompt_names_record_problems(record)
        if problems:
            raise ValueError("; ".join(problems))
        recorded = dict(record)
        applied.update(recorded)
    registered = frozenset(registered_docs)
    for key, earlier in EARLIER_DEFAULT_PROMPT_SLUGS.items():
        if key in recorded or applied[key] == earlier:
            continue
        if f"docs/prompts/{earlier}.prompt.md" not in registered:
            continue
        if any(slug == earlier for other, slug in applied.items() if other != key):
            continue
        applied[key] = earlier
    return applied


def repository_prompt_names(manifest: dict) -> dict:
    names = PROMPT_NAMES
    if custom_planning_vocabulary():
        problems = prompt_name_errors(manifest=manifest)
        if problems:
            raise ValueError("; ".join(problems))
        names = derive_prompt_names(manifest=manifest)
    # Lookup uses this table, not the JSON directly. Keep project phrases
    # reachable after migration without displacing any profile command.
    rows = normalize_prompt_manifest(manifest).get("public_prompt_surface", [])
    if not rows:
        return names
    by_doc = {row["doc"]: row for row in rows}
    applied = applied_prompt_slugs(manifest.get("prompt_names"), by_doc)
    taken = {phrase.casefold() for spec in names.values()
             for phrase in (spec["shortcut"], *spec["aliases"])}
    result = dict(names)
    for key in EARLIER_DEFAULT_PROMPT_SLUGS:
        row = by_doc.get(f"docs/prompts/{applied[key]}.prompt.md")
        if row is None:
            continue
        aliases = list(names[key]["aliases"])
        for phrase in (row["shortcut"], *row.get("aliases", [])):
            if phrase.casefold() not in taken:
                aliases.append(phrase)
                taken.add(phrase.casefold())
        result[key] = dict(names[key], aliases=tuple(aliases))
    return result


PROMPT_NAMES = derive_prompt_names()


def pending_prompt_name_keys(record: object, registered_docs: "Iterable[str]" = ()) -> "list[str]":
    """The keys whose applied slug (see ``applied_prompt_slugs``) differs from
    the slug in this profile."""
    applied = applied_prompt_slugs(record, registered_docs)
    return [key for key in DEFAULT_PROMPT_NAMES if applied[key] != prompt_slug(key)]


# Stock records written before the spec vocabulary remain readable in place.
# A custom field name belongs exclusively to its own profile.
_LEGACY_RECORD_LABELS = {
    "Spec ID": "Change ID",
    "Spec Status": "Change Status",
    "Previous Spec Status": "Previous Change Status",
}


def record_label_spellings(label: str, *, occupied: tuple[str, ...] | None = None) -> tuple[str, ...]:
    legacy = _LEGACY_RECORD_LABELS.get(label)
    if occupied is None:
        occupied = (ID_KEY, MEMBER_ID_LABEL, MEMBER_STATUS_LABEL, PREVIOUS_STATUS_LABEL, BACKREF_LABEL)
    return (label, legacy) if legacy and legacy not in occupied else (label,)


def _spellings_re(variants: tuple[str, ...]) -> str:
    if len(variants) == 1:
        return re.escape(variants[0])
    return "(?:" + "|".join(map(re.escape, variants)) + ")"


def _record_label_re(label: str, *, occupied: tuple[str, ...] | None = None) -> str:
    return _spellings_re(record_label_spellings(label, occupied=occupied))


_WAVE_H2 = re.compile(r"^ {0,3}##(?=[ \t]|$)(.*)$")
_ATX_CLOSING_HASHES = re.compile(r"[ \t]+#+[ \t]*$")


def normalized_h2(line: str) -> str | None:
    """Return the level-two ATX heading without indentation or optional closing hashes."""
    match = _WAVE_H2.fullmatch(line.rstrip("\r\n"))
    if match is None:
        return None
    title = _ATX_CLOSING_HASHES.sub("", match[1]).strip(" \t")
    return f"## {title}"


def _member_headings(item: str, heading: str, summary: str) -> tuple[str, ...]:
    title = normalized_h2(heading)
    if item in _STOCK_ITEM_NAMES and title in {"## Specs", "## Changes"}:
        alternate = "## Changes" if title == "## Specs" else "## Specs"
        if alternate != normalized_h2(summary):
            return heading, alternate
    return (heading,)


def member_headings() -> tuple[str, ...]:
    """The configured roster heading followed by any compatible stock spelling."""
    return _member_headings(ITEM_NAME, MEMBER_HEADING, SUMMARY_HEADING)


RECORD_FILENAME_RE = re.escape(RECORD_FILENAME)
ID_KEY_RE = re.escape(ID_KEY)
RECORD_TITLE_RE = re.escape(RECORD_TITLE)
SUMMARY_HEADING_RE = re.escape(SUMMARY_HEADING)
MEMBER_HEADING_RE = _spellings_re(member_headings())
MEMBER_ID_LABEL_RE = _record_label_re(MEMBER_ID_LABEL)
MEMBER_STATUS_LABEL_RE = _record_label_re(MEMBER_STATUS_LABEL)
PREVIOUS_STATUS_LABEL_RE = _record_label_re(PREVIOUS_STATUS_LABEL)
BACKREF_LABEL_RE = re.escape(BACKREF_LABEL)

# Tokens that are fixed in every profile; a vocabulary token may not reuse one.
FIXED_HEADINGS = frozenset({
    "## Participants", "## Objective", "## Dependencies", "## Watchpoints",
    "## Journal Watchpoints", "## Finding Synthesis", "## Review Evidence",
    "## Review Checkpoints", "## Context Efficiency", "## Progress Log",
    "## Items",
})
FIXED_LABELS = frozenset({
    "Depends On", "Title", "Status", "Completed At", "Closed At", "Owner",
    "Last verified", "Item ID", "Item Status", "Previous Item Status",
    "review-evidence-source",
})
RESERVED_RECORD_FILENAMES = frozenset({"readme.md", "plan-template.md", "events.jsonl"})

# The editable fields, in declaration order.
FIELD_NAMES = (
    "CONTAINER_NAME", "CONTAINER_NAME_PLURAL", "ITEM_NAME", "ITEM_NAME_PLURAL",
    "RECORD_FILENAME", "ID_KEY", "RECORD_TITLE", "SUMMARY_HEADING",
    "MEMBER_HEADING", "MEMBER_ID_LABEL", "MEMBER_STATUS_LABEL", "BACKREF_LABEL",
)
_RE_FIELD_NAMES = (
    "RECORD_FILENAME", "ID_KEY", "RECORD_TITLE", "SUMMARY_HEADING", "MEMBER_HEADING",
    "MEMBER_ID_LABEL", "MEMBER_STATUS_LABEL", "PREVIOUS_STATUS_LABEL", "BACKREF_LABEL",
)


class VocabularyProfileInvalid(ValueError):
    """The vocabulary constants are unusable; the message names the field."""


def change_kind_errors(extra: object = None) -> list[str]:
    """Every problem with ``EXTRA_CHANGE_KINDS`` (default: the live constant);
    empty when valid. Each message names the constant."""
    extra = EXTRA_CHANGE_KINDS if extra is None else extra
    if not isinstance(extra, tuple):
        return [f"EXTRA_CHANGE_KINDS must be a tuple of strings, not {type(extra).__name__}"]
    errors: list[str] = []
    seen: set[str] = set()
    for kind in extra:
        if not isinstance(kind, str):
            errors.append(f"EXTRA_CHANGE_KINDS entry {kind!r} must be a string")
            continue
        # fullmatch, not match: '$' also matches before a trailing newline.
        if not _EXTRA_CHANGE_KIND_RE.fullmatch(kind):
            errors.append(
                f"EXTRA_CHANGE_KINDS entry {kind!r} must match ^[a-z][a-z0-9]{{1,15}}$ "
                "(lowercase ASCII letters and digits, 2 to 16 characters, no '-' or space)"
            )
        if kind in CORE_CHANGE_KINDS:
            errors.append(f"EXTRA_CHANGE_KINDS entry {kind!r} is a core change kind")
        if kind in RESERVED_KIND_TOKENS:
            errors.append(
                f"EXTRA_CHANGE_KINDS entry {kind!r} is reserved (it names another lifecycle id: "
                f"{', '.join(sorted(RESERVED_KIND_TOKENS))}). Choose a distinct delivery token "
                "and review historical IDs before changing the profile."
            )
        if kind in seen:
            errors.append(f"EXTRA_CHANGE_KINDS entry {kind!r} is declared twice")
        seen.add(kind)
    return errors


def _retired_change_kind_errors() -> list[str]:
    """Keep invalid profile text out of the diagnostic."""
    label = "EXTRA_RETIRED_CHANGE_KINDS"
    if not isinstance(EXTRA_RETIRED_CHANGE_KINDS, dict):
        return [f"{label} must be a dict from extra change kinds to guidance"]
    for index, (kind, remedy) in enumerate(EXTRA_RETIRED_CHANGE_KINDS.items(), 1):
        if (not isinstance(kind, str) or not isinstance(EXTRA_CHANGE_KINDS, tuple)
                or kind not in EXTRA_CHANGE_KINDS or kind in CORE_CHANGE_KINDS or kind in RESERVED_KIND_TOKENS):
            return [f"{label} key {index} must name a non-reserved extra declared in EXTRA_CHANGE_KINDS"]
        if (not isinstance(remedy, str) or len(remedy) > 200
                or not remedy.isprintable() or not remedy.strip()):
            return [f"{label} entry {index} needs a nonblank line of at most 200 printable characters"]
    return []


# The current council signoff keys (``review_evidence`` owns them; this module
# cannot import it, and a test pins the copies together) and the framework's
# built-in earlier spellings.
_CURRENT_COUNCIL_SIGNOFF_KEYS = ("council-readiness", "council-delivery")
_BUILTIN_LEGACY_COUNCIL_SIGNOFF_KEYS = ("wave-council-readiness", "wave-council-delivery")


def legacy_council_key_errors(extra: object = None) -> list[str]:
    """Every problem with ``EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS`` (default: the
    live constant); empty when valid. Earlier spellings are historical data,
    with no new key grammar. Each message names the constant."""
    extra = EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS if extra is None else extra
    label = "EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS"
    if not isinstance(extra, dict):
        return [f"{label} must be a dict of earlier key to current key, not {type(extra).__name__}"]
    builtin = dict(zip(_BUILTIN_LEGACY_COUNCIL_SIGNOFF_KEYS, _CURRENT_COUNCIL_SIGNOFF_KEYS))
    errors: list[str] = []
    for key, value in extra.items():
        if not isinstance(key, str):
            errors.append(f"{label} key {key!r} must be a string")
            continue
        if key in _CURRENT_COUNCIL_SIGNOFF_KEYS:
            errors.append(f"{label} key {key!r} is a current council signoff key")
        elif key in builtin and value != builtin[key]:
            errors.append(f"{label} key {key!r} cannot remap a built-in earlier spelling")
        if not isinstance(value, str):
            errors.append(f"{label}[{key!r}] value {value!r} must be a string")
        elif value not in _CURRENT_COUNCIL_SIGNOFF_KEYS:
            errors.append(f"{label}[{key!r}] value {value!r} must be one of "
                          f"{', '.join(_CURRENT_COUNCIL_SIGNOFF_KEYS)}")
    return errors


# Import-time reserved identities; project and wave roles are checked again at
# the lifecycle policy boundary, where their current configuration is available.
_NON_COUNCIL_REVIEW_ACTORS = (
    "operator", "operator-signoff", "code-reviewer", "qa-reviewer",
    "architecture-reviewer", "docs-contract-reviewer", "release-reviewer",
    "performance-reviewer", "security-reviewer",
)
_LEGACY_ACTOR_TOKEN_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def legacy_council_actor_errors(extra: object = None, *, reviewer_roles=()) -> list[str]:
    """Validate aliases against token grammar and current non-council roles.

    The stdlib-only profile validates shipped role collisions at import. The
    lifecycle caller supplies configured and wave-requested roles on every call.
    Duplicate aliases are intentionally idempotent, not new review identities.
    """
    extra = EXTRA_LEGACY_COUNCIL_ACTORS if extra is None else extra
    label = "EXTRA_LEGACY_COUNCIL_ACTORS"
    if not isinstance(extra, tuple):
        return [f"{label} must be a tuple of strings, not {type(extra).__name__}"]
    reserved = set(_NON_COUNCIL_REVIEW_ACTORS) | set(reviewer_roles)
    errors: list[str] = []
    for actor in extra:
        if not isinstance(actor, str) or not _LEGACY_ACTOR_TOKEN_RE.fullmatch(actor):
            errors.append(f"{label} entry {actor!r} must be a lowercase ASCII actor token "
                          "(letters/digits separated by single hyphens)")
        elif actor in reserved:
            errors.append(f"{label} entry {actor!r} collides with an active non-council "
                          "reviewer/operator identity; remove the alias or rename the role")
    return errors


def council_display_name_errors(value: object = None) -> list[str]:
    """Every problem with ``COUNCIL_DISPLAY_NAME`` (default: the live
    constant); empty when valid. Each message names the constant."""
    value = COUNCIL_DISPLAY_NAME if value is None else value
    label = "COUNCIL_DISPLAY_NAME"
    problem = _shortcut_problem(value)
    if problem:
        return [f"{label} {value!r} {problem}"]
    errors: list[str] = []
    if value.casefold() == "Archetype Council".casefold():
        errors.append(f"{label} {value!r} is the name of the stance-based Archetype Council")
    phrase = f"{value} review"
    taken = list(FIXED_PROMPT_SHORTCUTS)
    for entry in derive_prompt_names().values():
        taken.extend([entry["shortcut"], *entry["aliases"]])
    for other in taken:
        if isinstance(other, str) and phrase.casefold() == other.casefold():
            errors.append(f"{label} {value!r}: its phrase {phrase!r} is the shortcut "
                          f"{other!r} (compared case-insensitively)")
    return errors


def validation_errors(fields: "dict[str, str] | None" = None) -> list[str]:
    """Every problem with a profile; empty when valid.

    With no argument, the live constants above (including the derived
    ``PREVIOUS_STATUS_LABEL``) and the change kind declarations. With a
    mapping (``ARCHIVE_PROFILE``), exactly the ``FIELD_NAMES`` keys, and the
    previous-status label derived from it; change kinds are not part of it."""
    if fields is None:
        live = {name: globals()[name] for name in FIELD_NAMES}
        return change_kind_errors() + _retired_change_kind_errors() + _field_errors(live, PREVIOUS_STATUS_LABEL)
    if not isinstance(fields, dict):
        return ["the profile must be a dict of the field names"]
    errors: list[str] = []
    missing = sorted(set(FIELD_NAMES) - set(fields))
    extra = sorted(set(fields) - set(FIELD_NAMES), key=str)
    if missing:
        errors.append("missing field(s): " + ", ".join(missing))
    if extra:
        errors.append("unknown field(s): " + ", ".join(map(str, extra)))
    if errors:
        return errors
    status = fields["MEMBER_STATUS_LABEL"]
    previous = f"Previous {status}" if isinstance(status, str) else status
    return _field_errors(dict(fields), previous)


def _field_errors(fields: "dict[str, str]", previous: object) -> list[str]:
    """The field rules shared by the live profile and ``ARCHIVE_PROFILE``."""
    errors: list[str] = []
    for name, value in fields.items():
        if not isinstance(value, str) or not value.strip() or value != value.strip() or "\n" in value:
            errors.append(f"{name} must be a non-empty single-line string without surrounding spaces")
    if errors:
        return errors
    for name in ("RECORD_TITLE",):
        if not fields[name].startswith("# ") or fields[name].startswith("## "):
            errors.append(f"{name} must be a level-1 heading (`# ...`)")
    for name in ("SUMMARY_HEADING", "MEMBER_HEADING"):
        if not fields[name].startswith("## ") or fields[name].startswith("### "):
            errors.append(f"{name} must be a level-2 heading (`## ...`)")
    for name in ("ID_KEY", "MEMBER_ID_LABEL", "MEMBER_STATUS_LABEL", "BACKREF_LABEL"):
        if ":" in fields[name] or "`" in fields[name]:
            errors.append(f"{name} must not contain ':' or '`' (the colon is added where it is written)")
    record = fields["RECORD_FILENAME"]
    if "/" in record or "\\" in record or not record.lower().endswith(".md"):
        errors.append("RECORD_FILENAME must be a bare .md file name")
    if record.lower() in RESERVED_RECORD_FILENAMES:
        errors.append(f"RECORD_FILENAME must not be {record!r} (a reserved file name)")
    headings = {name: normalized_h2(fields[name]) or fields[name]
                for name in ("RECORD_TITLE", "SUMMARY_HEADING", "MEMBER_HEADING")}
    if len({v for v in headings.values()}) != len(headings):
        errors.append("RECORD_TITLE, SUMMARY_HEADING and MEMBER_HEADING must all differ")
    for name, value in headings.items():
        if value in FIXED_HEADINGS:
            errors.append(f"{name} {value!r} collides with a fixed heading")
    labels = {name: fields[name] for name in ("ID_KEY", "MEMBER_ID_LABEL", "MEMBER_STATUS_LABEL", "BACKREF_LABEL")}
    labels["PREVIOUS_STATUS_LABEL"] = previous
    for name, value in labels.items():
        if value in FIXED_LABELS:
            errors.append(f"{name} {value!r} collides with a fixed label")
    # The rule for labels and headings is stated once, in
    # docs/architecture/layering-rules.md (vocabulary profile paragraph).
    items = sorted(labels.items())
    for i, (name_a, a) in enumerate(items):
        for name_b, b in items[i + 1:]:
            if a.casefold() == b.casefold():
                errors.append(f"{name_a} and {name_b} must differ ({a!r}, {b!r})")
    for name, value in sorted(headings.items()):
        for other in sorted(FIXED_HEADINGS):
            if value != other and (value.startswith(other) or other.startswith(value)):
                errors.append(f"{name} {value!r} must not be a prefix of the fixed {other!r}, or it of {name}")
    for name, value in sorted(labels.items()):
        folded = value.casefold()
        for other in sorted(FIXED_LABELS):
            other_folded = other.casefold()
            if value != other and (folded.startswith(other_folded) or other_folded.startswith(folded)):
                errors.append(f"{name} {value!r} must not be a prefix of the fixed {other!r}, or it of {name}")
    heading_items = sorted(headings.items())
    for i, (name_a, a) in enumerate(heading_items):
        for name_b, b in heading_items[i + 1:]:
            if a != b and (a.startswith(b) or b.startswith(a)):
                errors.append(f"{name_a} and {name_b} must not be a prefix of one another ({a!r}, {b!r})")
    return errors


# The vocabulary the shipped ``install/plan-template.md`` is written with.
# Fixed text describing that file, not profile values: a fork edits the
# constants above, and ``localize_template`` rewrites these to them.
_SHIPPED_TEMPLATE_LABELS = ("Spec ID", "Spec Status", "Wave")
_SHIPPED_TEMPLATE_LABEL_RE = re.compile(
    r"(?m)^(" + "|".join(re.escape(label) for label in (*_SHIPPED_TEMPLATE_LABELS, "Change ID", "Change Status")) + r"):"
)
# The record filename as the last segment of the template's example path.
_SHIPPED_TEMPLATE_RECORD_RE = re.compile(r"(?<=/)wave\.md(?=`)")


def localize_template(text: str) -> str:
    """The shipped change template in this profile's vocabulary: its
    line-leading header labels (``Change ID:``, ``Change Status:``, ``Wave:``)
    rewritten in one pass, and the record filename in its example path. The
    identity under the default profile. Apply it to the shipped template only,
    never to a project copy it already produced."""
    current = dict(zip(_SHIPPED_TEMPLATE_LABELS, (MEMBER_ID_LABEL, MEMBER_STATUS_LABEL, BACKREF_LABEL)))
    current.update({"Change ID": MEMBER_ID_LABEL, "Change Status": MEMBER_STATUS_LABEL})
    text = _SHIPPED_TEMPLATE_LABEL_RE.sub(lambda m: current[m.group(1)] + ":", text)
    return _SHIPPED_TEMPLATE_RECORD_RE.sub(lambda _m: RECORD_FILENAME, text)


class _Profile:
    """A profile's field values, derived previous-status label and escaped
    fragments, under the same attribute names as this module's constants."""

    def __init__(self, fields: "dict[str, str]") -> None:
        for name in FIELD_NAMES:
            setattr(self, name, fields[name])
        self.PREVIOUS_STATUS_LABEL = f"Previous {self.MEMBER_STATUS_LABEL}"
        occupied = (self.ID_KEY, self.MEMBER_ID_LABEL, self.MEMBER_STATUS_LABEL, self.PREVIOUS_STATUS_LABEL, self.BACKREF_LABEL)
        for name in _RE_FIELD_NAMES:
            label = getattr(self, name)
            pattern = re.escape(label)
            if name in {"MEMBER_ID_LABEL", "MEMBER_STATUS_LABEL", "PREVIOUS_STATUS_LABEL"}:
                pattern = _record_label_re(label, occupied=occupied)
            elif name == "MEMBER_HEADING":
                pattern = _spellings_re(self.member_headings())
            setattr(self, name + "_RE", pattern)

    def member_headings(self) -> tuple[str, ...]:
        return _member_headings(self.ITEM_NAME, self.MEMBER_HEADING, self.SUMMARY_HEADING)

    def id_line(self, wave_id: str) -> str:
        return f"{self.ID_KEY}: `{wave_id}`"


def archive_profile() -> _Profile:
    """The vocabulary archived records are read with (wave 1z8ts): the
    ``ARCHIVE_PROFILE`` mapping when set, else the live constants, read at
    call time."""
    if ARCHIVE_PROFILE is None:
        return _Profile({name: globals()[name] for name in FIELD_NAMES})
    return _Profile(dict(ARCHIVE_PROFILE))


def tier_article_errors() -> list[str]:
    """Problems with ``CONTAINER_NAME_ARTICLE`` / ``ITEM_NAME_ARTICLE``."""
    errors = []
    for name, value in (("CONTAINER_NAME_ARTICLE", CONTAINER_NAME_ARTICLE),
                        ("ITEM_NAME_ARTICLE", ITEM_NAME_ARTICLE)):
        if value not in ("a", "an"):
            errors.append(f"{name}: must be 'a' or 'an', got {value!r}")
    return errors


def validate() -> None:
    """Raise :class:`VocabularyProfileInvalid` when the constants are unusable."""
    errors = (validation_errors() + prompt_name_errors() + legacy_council_key_errors()
              + legacy_council_actor_errors() + council_display_name_errors()
              + tier_article_errors() + arc_vocabulary_errors())
    if ARCHIVE_PROFILE is not None:
        errors += [f"ARCHIVE_PROFILE: {e}" for e in validation_errors(ARCHIVE_PROFILE)]
    if errors:
        raise VocabularyProfileInvalid("vocabulary_profile_invalid: " + "; ".join(errors))


def arc_vocabulary_errors() -> list[str]:
    """Validate the optional planning record without making it a change kind."""
    errors: list[str] = []
    if not isinstance(ARC_KIND, str) or not _EXTRA_CHANGE_KIND_RE.fullmatch(ARC_KIND):
        errors.append("ARC_KIND must be 2 to 16 lowercase ASCII letters/digits, starting with a letter")
    elif ARC_KIND in CHANGE_KINDS or ARC_KIND in (_FIXED_ARTIFACT_KIND_TOKENS - {"arc"}):
        errors.append(f"ARC_KIND collides with an existing lifecycle artifact kind {ARC_KIND!r}. "
                      "Choose a distinct arc token and review historical IDs before changing the profile.")
    problem = _shortcut_problem(ARC_NAME)
    if problem:
        errors.append(f"ARC_NAME {problem}")
    elif ARC_NAME.casefold() in {CONTAINER_NAME.casefold(), ITEM_NAME.casefold()}:
        errors.append("ARC_NAME must differ from the delivery lifecycle tier names")
    return errors


def record_file(directory):
    """The container record path inside ``directory`` (a ``pathlib.Path``)."""
    return directory / RECORD_FILENAME


def id_line(wave_id: str) -> str:
    """The container id line as written into a record."""
    return f"{ID_KEY}: `{wave_id}`"


validate()

# Only validated extras can extend the fixed retirement policy. Historical
# readers use CHANGE_KINDS, which still includes every retired kind.
_EXTRA_REMEDIES = EXTRA_RETIRED_CHANGE_KINDS.copy()
RETIRED_CHANGE_KINDS: tuple[str, ...] = ("feat", *_EXTRA_REMEDIES)
MINTABLE_CHANGE_KINDS = tuple(kind for kind in CHANGE_KINDS if kind not in RETIRED_CHANGE_KINDS)


def retired_kind_message(kind: str) -> str:
    """The shared refusal and recovery guidance for a retired change kind."""
    remedy = _EXTRA_REMEDIES.get(
        kind, "Plan the work as one or more enhancement changes with kind 'enh' (wf_new_enhancement)."
    )
    return (
        f"Change kind {kind!r} is retired for new changes; existing {kind!r} ids stay valid. "
        f"{remedy}"
    )
