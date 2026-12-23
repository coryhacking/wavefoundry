"""Reconcile the public prompt registry only at the pending seed-100 install step."""

from __future__ import annotations

import json
from pathlib import Path

import contained_files
import install_log_lib as log
import line_endings
import render_agent_surfaces as agents
import vocabulary_profile as vocabulary

MANIFEST = agents.PROMPT_SURFACE_MANIFEST
CONFIG = "docs/workflow-config.json"

# Seed 100's public commands that do not follow the distribution vocabulary.
_FIXED = {
    "install-wavefoundry": "Init Wavefoundry",
    "upgrade-wavefoundry": "Upgrade Wavefoundry",
    "start-dashboard": "Start dashboard",
    "stop-dashboard": "Stop dashboard",
    "restart-dashboard": "Restart dashboard",
    "memory-review": "Review memories",
    "review-plan": "Review plan",
    "evaluate-decision": "Evaluate decision",
    "refresh-techdocs": "Refresh TechDocs",
    "envision-project": "Envision project",
    "explain": "Explain",
    "author-behavior-contract": "Author behavior contract",
}


def _pending(root: Path) -> bool:
    try:
        text = log.read_install_log(root) or ""
    except OSError as exc:
        raise RuntimeError(f"Restore a readable {log.INSTALL_LOG_REL_PATH} and retry.") from exc
    rows = log.parse_log(text)
    pending = log.first_unchecked_row(rows)
    if not pending or pending.number != "2.9":
        return False
    # A quoted row, a truncated prefix or a second copy cannot authorize a write.
    template = Path(__file__).resolve().parents[1] / "install/install-log.template.md"
    try:
        expected = log.parse_log(template.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise RuntimeError("Restore the installed install-log.template.md and retry.") from exc
    prefix = rows[:rows.index(pending) + 1]
    identity = [(r.phase, r.number, r.source) for r in expected]
    if (len({r.number for r in rows}) != len(rows)
            or [(r.phase, r.number, r.source) for r in rows] != identity
            or pending.artifact_path != MANIFEST
            or any(r.is_not_applicable and r.number not in {"2.1.5", "2.2"} for r in prefix)
            or "\ufffd" in text or "\x00" in text):
        raise RuntimeError(f"Repair the ordered rows in {log.INSTALL_LOG_REL_PATH} from "
                           "install-log.template.md and rerun wf_audit_install before step 2.9.")
    missing = log.checked_rows_missing_artifact(prefix, root)
    if missing:
        raise RuntimeError(f"Restore {missing[0][0].artifact_path} and rerun wf_audit_install.")
    checks = log.install_prerequisites(root, text, rows, pending, None)
    if checks.get("status"):
        raise RuntimeError(f"{log.INSTALL_LOG_REL_PATH}: {checks['next_action']}")
    return True


def _read(root: Path, rel: str) -> str:
    try:
        return contained_files.read_contained_bytes(
            root, root / rel, max_bytes=contained_files.DEFAULT_MAX_BYTES, follow_links=False
        ).decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise RuntimeError(f"Restore {rel} as a readable regular UTF-8 file and retry.") from exc


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _object(text: str, rel: str) -> dict:
    try:
        value = json.loads(text, object_pairs_hook=_unique)
        if isinstance(value, dict):
            json.dumps(value, allow_nan=False, ensure_ascii=False).encode("utf-8")
            return value
    except (ValueError, RecursionError):
        pass
    raise RuntimeError(f"Repair {rel} as a JSON object with unique keys and retry.")


def _register(root: Path, data: dict, council: bool) -> None:
    rows = data.setdefault("public_prompt_surface", [])
    by_doc = {row["doc"]: row for row in rows}
    fixed = dict(_FIXED)
    if council:
        fixed["council-review"] = "Council review"
    if (root / "docs/prompts/package-wavefoundry.prompt.md").is_file():
        fixed["package-wavefoundry"] = "Package Wavefoundry"
    required = {f"docs/prompts/{slug}.prompt.md": phrase for slug, phrase in fixed.items()}
    applied = agents._applied_migration_names(data)
    for key, slug in applied.items():
        previous = f"docs/prompts/{slug}.prompt.md"
        target = vocabulary.prompt_doc(key)
        if previous != target and (previous in by_doc or key == "close-change"):
            # The existing repair supplies Close at the applied name, then
            # the move plan updates registered rows together with their files.
            continue
        required[target] = vocabulary.shortcut(key)
    for doc, shortcut in required.items():
        if doc not in by_doc:
            rows.append({"doc": doc, "shortcut": shortcut})
        elif by_doc[doc]["shortcut"] != shortcut:
            raise ValueError(f"conflicting shortcut for {doc}, expected {shortcut}")
    agents.preflight_prompt_manifest(root, data)
    for row in rows:
        doc = row["doc"]
        path = root / doc
        if agents._skill_path_has_symlink_component(root, path) or (path.exists() and not path.is_file()):
            raise ValueError(f"restore a regular prompt at {doc}")
        if path.is_file():
            _check_prompt(doc, _read(root, doc))


def _check_prompt(doc: str, text: str) -> None:
    """Use the renderers' own marker checks before replacing a partial registry."""
    from review_policy_reconcile import _reconcile_upgrade_policy_region

    try:
        if doc == agents.UPGRADE_POLICY_DESTINATION:
            _reconcile_upgrade_policy_region(text)
        block = agents.REVIEW_POLICY_SURFACE_BLOCKS.get(doc)
        if block and agents._upsert_review_policy_region(text, block) is None:
            raise ValueError("ambiguous review-policy markers")
    except ValueError as exc:
        raise RuntimeError(f"Repair the markers in {doc} and retry. {exc}") from exc


def reconcile_install_manifest(root: Path) -> bool:
    """Validate the complete merge before writing, ahead of profile moves and baselines."""
    if not _pending(root):
        return False
    import docs_gardener

    config = _object(_read(root, CONFIG), CONFIG)
    generation = config.get("prompt_generation")
    source = generation.get("seed_framework_source", ".wavefoundry/framework") if isinstance(generation, dict) else None
    review = config.get("wave_review", {})
    if (not isinstance(source, str) or not source or "\\" in source or ":" in source
            or any(part in {"", ".", ".."} for part in source.split("/"))
            or not isinstance(review, dict) or type(review.get("enabled", False)) is not bool):
        raise RuntimeError(f"Repair prompt_generation.seed_framework_source or wave_review.enabled in {CONFIG}.")
    revision = _read(root, f"{source}/VERSION").strip()
    if not revision or len(revision.splitlines()) != 1:
        raise RuntimeError(f"Restore the installed revision in {source}/VERSION and retry.")

    path = root / MANIFEST
    if agents._skill_path_has_symlink_component(root, path):
        raise RuntimeError(f"Replace the linked path {MANIFEST} and retry.")
    try:
        snapshot, info = contained_files.read_contained(
            root, path, max_bytes=contained_files.DEFAULT_MAX_BYTES, follow_links=False
        )
        identity = (info.st_dev, info.st_ino)
        original = snapshot.decode("utf-8")
    except FileNotFoundError:
        snapshot = identity = original = None
    except (OSError, UnicodeError) as exc:
        raise RuntimeError(f"Restore {MANIFEST} as a readable regular UTF-8 file and retry.") from exc
    data = _object(original, MANIFEST) if original is not None else {}
    defaults = docs_gardener.default_manifest_payload(root)
    try:
        schema = data.setdefault("schema_version", defaults["schema_version"])
        if type(schema) is not int or schema < 1:
            raise ValueError("schema_version must be a positive integer")
        if "prompt_names" in data and not isinstance(data["prompt_names"], dict):
            raise ValueError("prompt_names must be an object")
        for key in ("framework_revision", "seed_framework_source"):
            if key in data and not isinstance(data[key], str):
                raise ValueError(f"{key} must be a string")
        artifacts = data.get("generated_artifacts", [])
        if not isinstance(artifacts, list) or not all(isinstance(a, str) for a in artifacts):
            raise ValueError("generated_artifacts must be a list of paths")
        with agents.using_repository_prompt_names(root, data):
            data = agents.preflight_prompt_manifest(root, data)
            _register(root, data, review.get("enabled", False))
        docs_gardener.reconcile_manifest_payload(data, defaults)
        data.update(seed_framework_source=source, framework_revision=revision)
    except (ValueError, RuntimeError) as exc:
        raise RuntimeError(f"Repair {MANIFEST} and retry step 2.9. {exc}") from exc
    if original is not None and data == json.loads(original):
        return False
    # Keep the renderer's line endings, but require the exact input (including
    # absence) at the contained writer's final check before replacement.
    content = json.dumps(data, indent=2, ensure_ascii=False)
    if original is None or original.endswith(("\n", "\r")):
        content += "\n"
    payload = line_endings.encode(line_endings.merge(original or "", content))
    try:
        return contained_files.write_contained_bytes(
            root, path, payload, no_links=True, expected_identity=identity, expected_bytes=snapshot
        )
    except OSError as exc:
        raise RuntimeError(f"Could not safely update {MANIFEST}. Check for concurrent edits and retry step 2.9.") from exc
