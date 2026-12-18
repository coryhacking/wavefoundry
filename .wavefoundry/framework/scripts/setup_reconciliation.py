"""Setup-owned orchestration of the existing storage conversion protocol.

The installed checkout is the source. No archive selection, framework extraction
or authored-document upgrade is performed here.
"""
from __future__ import annotations

from contextlib import contextmanager
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from types import SimpleNamespace
import uuid

import lifecycle_lock
import sqlite_storage_migration as migration
import upgrade_lib
import storage_identity
from setup_commands import setup_command

MigrationRequired = migration.MigrationRequired
_TRANSIENT_DIRS = {"__pycache__", ".pytest_cache", "index"}
_TRANSIENT_FILES = {"MANIFEST", "test-cache.json", "test-run.lock", ".DS_Store"}
_PUBLISHER_ENV = "WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN"


def _receipt_fingerprint(receipt: dict) -> str:
    return hashlib.sha256(json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


_RECORDS = ".wavefoundry/upgrade-in-progress.json and .wavefoundry/index/sqlite-migration.json"
_ASSIST = "Contact a maintainer."
_WAIT = "Wait for the publisher."
_ARCHIVE = "Resume the recorded archive upgrade."


def _refusal(reason, action=_ASSIST):
    return MigrationRequired(f"{reason}. {action} Preserve {_RECORDS}.")


def _check_publishers(root, locked):
    import runtime_lock
    # The build lock uses a record at the indexer's sentinel, not flock.
    locks = [(Path(".wavefoundry/index/index-build.lock"), 1 << 20, "record")]
    if not locked:
        locks.extend([(lifecycle_lock.LIFECYCLE_MUTATION_LOCK_REL,
                       lifecycle_lock.LIFECYCLE_MUTATION_LOCK_SENTINEL, "record"),
                      (lifecycle_lock.PROJECT_STATE_PUBLICATION_LOCK_REL, 0, "flock")])
    for relative, offset, style in locks:
        path = migration._safe(root / relative)
        with runtime_lock.process_hold_guard():
            if (runtime_lock.process_hold(path) is not None or
                    runtime_lock.probe_runtime_lock(path, offset=offset, style=style).held is not False):
                raise _refusal(f"storage_setup_busy: {relative.name} busy or unavailable", _WAIT)


def _completed_parent_proof(root, checkpoint, receipt, *, locked=False):
    """Prove the failed setup left its observed completed store untouched."""
    from setup_readiness import _storage_probe

    index = root / ".wavefoundry/index"
    archive_fields = ("zip_path", "zip_sha256", "pack_path", "pack_sha256",
                      "pack_protocol", "consumed_pack_path", "index_guard_handoff")
    if any(checkpoint.get(k) is not None for k in archive_fields):
        raise _refusal("storage_setup_foreign_upgrade: archive binding", _ARCHIVE)
    failed = checkpoint.get("failed_at")
    if (checkpoint.get("failed_phase") != "setup_storage" or checkpoint.get("current_phase") != "setup_storage"
            or type(failed) not in (int, float) or not 0 < failed < math.inf
            or not isinstance(checkpoint.get("setup_failure"), str) or not checkpoint["setup_failure"].strip()
            or not isinstance(checkpoint.get("installed_framework_sha256"), str)
            or not re.fullmatch("[0-9a-f]{64}", checkpoint["installed_framework_sha256"])):
        raise _refusal("Failed setup evidence missing or inconsistent")
    if (not storage_identity.compare_identity(checkpoint.get("root_identity"), migration._identity(root))["matches"]
            or ("index_dir" in checkpoint and not storage_identity.same_path(checkpoint["index_dir"], index))):
        raise _refusal("Checkpoint repository or index mismatch")
    parent = checkpoint.get("setup_completed_parent")
    if (not isinstance(parent, dict)
            or not isinstance(receipt.get("migration_id"), str)
            or receipt["migration_id"] != checkpoint.get("storage_migration_id")
            or receipt["migration_id"] != parent.get("migration_id")):
        raise _refusal("Completed parent or migration ID mismatch")
    if parent.get("receipt_sha256") != _receipt_fingerprint(receipt):
        raise _refusal("Completed parent digest missing or changed")
    if (any(checkpoint.get(k) is not None for k in
            ("publisher_grant", "action_required", "pending_publication", "storage_migration_state",
             "work_dir", "candidate_sha256", "staging_receipt", "work_identity"))
            or receipt.get("pending_publication") is not None):
        raise _refusal("Staging or publication recorded")
    if any(k in receipt for k in ("work_dir", "work_identity", "candidate_sha256")) and not (
            receipt.get("work_dir") == migration._work_prefix(receipt) + receipt["migration_id"]
            and re.fullmatch("[0-9a-f]{64}", str(receipt.get("candidate_sha256", "")))
            and type(receipt.get("reclaimed_bytes")) is int and receipt["reclaimed_bytes"] >= 0
            and isinstance(receipt.get("verification"), dict) and receipt["verification"].get("generation")):
        raise _refusal("Unproven candidate cleanup")
    # Completed receipts can retain historical candidate hashes and work names
    # after cleanup. Never follow such paths. Inspect the live directory instead.
    try:
        migration._safe(upgrade_lib.upgrade_lock_path(root))
        if any(p.name.startswith((migration.KIND_WORK_PREFIX, migration.LEGACY_WORK_PREFIX))
               or p.name == "upgrade-index-staging-receipt.json" for p in index.iterdir()):
            raise _refusal("Staging artifacts present")
        _check_publishers(root, locked)
        database = migration._safe_sqlite(migration.index_paths.index_database_path(index))
        identity = migration._identity(database)
        if not storage_identity.compare_identity(receipt.get("published_sqlite_identity"), identity)["matches"]:
            raise _refusal("Published database identity mismatch")
        state = _storage_probe(database, 2)["state"]
    except MigrationRequired as exc:
        if str(exc).startswith("storage_path_unowned"):
            raise _refusal("Linked storage or ownership path") from exc
        raise
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        raise _refusal("Storage or publisher evidence unreadable") from exc
    if (not isinstance(state, list) or len(state) != 2 or state[0] != "complete"
            or type(state[1]) is not int or state[1] < 1):
        raise _refusal("Publication pending or unproven", _WAIT)
    return migration._identity(root), migration._identity(index), identity, state


def framework_fingerprint(root: Path) -> str:
    """Hash installed behavior bytes, including names and VERSION, without Git."""
    framework = migration._safe(Path(root) / ".wavefoundry/framework")
    if not framework.is_dir():
        raise MigrationRequired("storage_setup_source_missing: installed framework is missing")
    digest = hashlib.sha256()
    for directory, dirs, files in os.walk(framework, followlinks=False):
        dirs[:] = sorted(name for name in dirs if name not in _TRANSIENT_DIRS)
        for name in dirs:
            migration._safe(Path(directory) / name)
        for name in sorted(files):
            if name in _TRANSIENT_FILES or name.endswith((".pyc", ".pyo")):
                continue
            path = migration._safe(Path(directory) / name)
            relative = path.relative_to(framework).as_posix().encode()
            content = path.read_bytes()
            digest.update(len(relative).to_bytes(8, "big") + relative)
            digest.update(len(content).to_bytes(8, "big") + content)
    return digest.hexdigest()


def validate_source_binding(root: Path, receipt: dict) -> None:
    """Completed receipts are history; unfinished setup work binds exact bytes."""
    if receipt.get("entry_path") != "setup" or receipt.get("state") == "complete":
        return
    expected = receipt.get("installed_framework_sha256")
    if not expected or framework_fingerprint(root) != expected:
        raise MigrationRequired(
            "storage_setup_source_changed: restore the recorded installed framework "
            f"before rerunning {setup_command(root)}. Preserve {_RECORDS}.")


@contextmanager
def _environment(name: str, value: str | None):
    previous = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = previous


def _foreign_upgrade_guidance(root: Path, checkpoint: object, fallback: str) -> str:
    helper = getattr(migration, "resume_guidance", None)
    try:
        result = helper(root, checkpoint) if callable(helper) and isinstance(checkpoint, dict) else None
    except TypeError:
        result = None  # An older restart_command has no resume_flag parameter.
    return fallback + (". " + result["guidance"] if result else "")


def _publication_reason(state: dict, receipt, checkpoint, hosts) -> str:
    target = migration.index_paths.INDEX_DATABASE_FILENAME
    reasons = []
    if state.get("kind_required") and state.get("authority_path") is not None:
        source = Path(state["authority_path"]).name
        schema = state.get("sqlite_schema")
        version = schema if schema in migration.LEGACY_SCHEMA_VERSIONS | {migration.SCHEMA_VERSION} else "unknown"
        if state.get("fence_required"):
            reasons.append(f"publish the migration fence for {source} schema {version}")
        else:
            reasons.append(f"reconcile {source} (schema {version}) into {target} (schema {migration.SCHEMA_VERSION})")
    if state.get("legacy"):
        reasons.append(f"convert legacy storage {', '.join(state['legacy'])} (source version unknown) "
                       f"and publish {target} schema {migration.SCHEMA_VERSION}")
    if receipt and receipt["state"] != "complete":
        reasons.append(f"resume the storage receipt in state {receipt['state']} and complete publication")
    if checkpoint:
        reasons.append("finish the recorded setup checkpoint and publish the reconciled layers")
    if hosts:
        reasons.append("reconcile repository hosts observed before the index is available")
    return "; ".join(reasons) or "reconcile pending storage publication (source details unavailable)"


def inspect_setup(root, *, locked=False):
    """Read only. Return the records and a comparison snapshot for a fresh attempt."""
    index_dir = root / ".wavefoundry/index"
    checkpoint = upgrade_lib.read_upgrade_lock(root)
    try:
        receipt = migration.read_receipt(index_dir)
    except (MigrationRequired, TypeError, OSError) as exc:
        if checkpoint and checkpoint.get("entry_path") == "setup":
            raise _refusal(str(exc) if isinstance(exc, MigrationRequired) else "Unreadable receipt") from exc
        raise
    recovery = None
    # Change 1zrag: a pre-staging, source-current setup record changed
    # nothing on disk, so new framework bytes may inspect it. Read-only:
    # validate_source_binding stays strict for prepare_upgrade and
    # restore_checkpoint, and only the schema-8-proven retirement rebinds.
    prestaging_noop = bool(receipt and receipt["state"] != "complete"
                           and migration.prestaging_noop_shape(index_dir, receipt))
    if receipt and receipt["state"] != "complete":
        if receipt.get("entry_path") != "setup" or receipt.get("pack_path") or receipt.get("pack_sha256"):
            raise MigrationRequired(_foreign_upgrade_guidance(root, checkpoint, "storage_setup_foreign_upgrade: resume the recorded upgrade; its receipt and archive remain authoritative"))
        if not prestaging_noop:
            try:
                validate_source_binding(root, receipt)
            except MigrationRequired as exc:
                if checkpoint and str(exc).startswith("storage_setup_source_changed"):
                    raise _refusal("storage_setup_source_changed: unfinished migration",
                                   "Restore the recorded framework before retrying setup.") from exc
                raise
    if checkpoint == {}:
        # Wave 1zrak: an uninspectable lock is not evidence of a foreign
        # upgrade; refuse with its own path-free cause and recovery.
        # getattr: an older cached upgrade_lib may lack the helper (mixed
        # versions across an upgrade); it then keeps the older refusal.
        unreadable_cause = getattr(upgrade_lib, "upgrade_lock_unreadable_cause", None)
        unreadable = unreadable_cause(root) if unreadable_cause else None
        if unreadable is not None:
            raise MigrationRequired(
                "storage_setup_upgrade_lock_unreadable: "
                + upgrade_lib.upgrade_lock_unreadable_message(unreadable))
    if checkpoint is not None:
        if (checkpoint.get("entry_path") == "setup" and checkpoint.get("zip_path")
                or "setup_completed_parent" in checkpoint and checkpoint.get("entry_path") != "setup"):
            raise _refusal("storage_setup_foreign_upgrade: archive binding", _ARCHIVE)
        if (not isinstance(checkpoint, dict) or checkpoint.get("entry_path") != "setup"
                or checkpoint.get("zip_path")):
            raise MigrationRequired(_foreign_upgrade_guidance(root, checkpoint, "storage_setup_foreign_upgrade: finish the recorded upgrade before repository setup; checkpoint retained"))
        if not prestaging_noop:
            fingerprint = framework_fingerprint(root)
            if checkpoint.get("installed_framework_sha256") != fingerprint:
                if receipt is None and checkpoint.get("setup_completed_parent") is not None:
                    raise _refusal("Completed parent receipt missing")
                if not receipt or receipt["state"] != "complete":
                    raise _refusal("storage_setup_source_changed: unfinished setup",
                                   "Restore the recorded framework before retrying setup.")
                proof = _completed_parent_proof(root, checkpoint, receipt, locked=locked)
                recovery = fingerprint, checkpoint, receipt, proof
        if not storage_identity.compare_identity(checkpoint.get("root_identity"), migration._identity(root))["matches"]:
            raise MigrationRequired("storage_setup_checkpoint_mismatch: repository identity changed")
        if (receipt and checkpoint.get("storage_migration_id") != receipt["migration_id"]):
            # A crash can fall between writing the chained schema-8 fence
            # and checkpointing its new id. Only its embedded, completed
            # parent proves continuity; unrelated or missing ids refuse.
            parent = receipt.get("supersedes") or {}
            recorded_parent = checkpoint.get("setup_completed_parent") or {}
            observed_completed_parent = (
                isinstance(parent, dict) and isinstance(recorded_parent, dict)
                and recorded_parent.get("migration_id") == parent.get("migration_id")
                and recorded_parent.get("receipt_sha256") == _receipt_fingerprint(parent))
            if (not isinstance(parent, dict) or parent.get("state") != "complete"
                    or parent.get("migration_id") != checkpoint.get("storage_migration_id")
                    or not parent.get("migration_id")
                    or (not observed_completed_parent and any(parent.get(key) != receipt.get(key) for key in
                           ("entry_path", "root_identity", "installed_framework_sha256", "index_dir")))):
                raise MigrationRequired("storage_setup_checkpoint_mismatch: receipt and checkpoint retained")
    return receipt, checkpoint, recovery


class session:
    """Hold setup ownership across provisioning, conversion and publication."""

    def __init__(self, root: Path, args: list[str]):
        self.root = Path(root).resolve()
        self.confirmed = "--confirm-hosts-stopped" in args
        self.rebuild = "--rebuild-storage" in args
        self.args = [arg for arg in args if arg not in
                     {"--confirm-hosts-stopped", "--rebuild-storage"}]
        import setup_index
        setup_index.parse_args(self.args)
        self.requires_index = False
        self._transaction = None
        self._completed = False
        self._published = False
        self._fingerprint = None
        self._recovery = None

    def _inspect(self, *, locked=False):
        receipt, checkpoint, self._recovery = inspect_setup(self.root, locked=locked)
        return receipt, checkpoint

    def __enter__(self):
        # Read first: foreign ownership refuses even before setup defaults/render.
        self._inspect()
        observed = self._recovery
        # The durable checkpoint fences children. Do not hold the publication
        # OS lock across a child which must acquire it to finalize its epoch.
        self._transaction = lifecycle_lock.lifecycle_mutation_lock(self.root, strict=True)
        try:
            self._transaction.__enter__()
        except (lifecycle_lock.LifecycleLockBusy, lifecycle_lock.LifecycleLockUnavailable) as exc:
            self._transaction = None
            if observed:
                raise _refusal("storage_setup_busy: lifecycle lock unavailable", _WAIT) from exc
            if isinstance(exc, lifecycle_lock.LifecycleLockLinkRefused):
                # Wave 1zv8c: a link to the lock is not a busy setup.
                raise MigrationRequired(f"lifecycle_lock_link_refused: {exc}") from exc
            raise MigrationRequired(f"storage_setup_busy: {exc}") from exc
        publication = None
        try:
            import review_evidence
            pending_lock = review_evidence.project_state_publication_lock(self.root, wait=False)
            try:
                pending_lock.__enter__()
            except review_evidence.ProjectPublicationUnavailable as exc:
                if observed:
                    raise _refusal("storage_setup_busy: publication lock unavailable", _WAIT) from exc
                raise
            publication = pending_lock
            receipt, checkpoint = self._inspect(locked=True)
            if observed != self._recovery:
                raise _refusal("Recovery evidence changed while acquiring locks")
            state = migration.detect(self.root / ".wavefoundry/index")
            if state["authority_diagnostic"]:
                raise MigrationRequired(state["authority_diagnostic"] + ": preserve both databases")
            self._hosts = []
            if state["authority_role"] is None:
                self._hosts, _ = migration.discover_hosts(self.root)
            self.requires_index = bool(state["migration_required"] or self._hosts
                                       or (receipt and receipt["state"] != "complete") or checkpoint)
            if self.rebuild and not self.requires_index:
                raise MigrationRequired("storage_rebuild_not_applicable: no pending storage conversion")
            if self.requires_index:
                if any(arg in self.args for arg in {"--deps-only", "--prewarm-only"}):
                    reason = _publication_reason(state, receipt, checkpoint, self._hosts)
                    raise MigrationRequired(f"storage_setup_publication_required: {reason}. "
                                            f"Rerun {setup_command(self.root)} to reconcile all layers.")
                self._fingerprint = framework_fingerprint(self.root)
                version_file = self.root / ".wavefoundry/framework/VERSION"
                version = version_file.read_text().strip() if version_file.exists() else "installed"
                completed_parent = ({"setup_completed_parent": {
                    "migration_id": receipt["migration_id"], "receipt_sha256": _receipt_fingerprint(receipt)}}
                    if checkpoint is None and receipt and receipt["state"] == "complete" else {})
                if checkpoint is None:
                    upgrade_lib.write_upgrade_lock(self.root, version, version, runner_protocol=2)
                fresh = {}
                if observed:
                    if (self._fingerprint != observed[0] or state["receipt"] != receipt
                            or upgrade_lib.read_upgrade_lock(self.root) != checkpoint):
                        raise _refusal("Recovery evidence changed before replacement")
                    fresh = dict(started_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                 from_version=version, to_version=version, failed_at=None, setup_failure=None)
                self._update(**fresh, entry_path="setup", installed_framework_sha256=self._fingerprint,
                             root_identity=(checkpoint["root_identity"] if checkpoint is not None
                                            else receipt["root_identity"] if receipt else migration._identity(self.root)),
                             setup_args=self.args, pid=os.getpid(), current_phase="setup_storage",
                             failed_phase=None,
                             **completed_parent,
                             **({"storage_migration_id": receipt["migration_id"]} if receipt else {}))
                self._ctx = SimpleNamespace(root=self.root, zip_path=None, from_version=version,
                    to_version=version, dry_run=False, storage_migration_protocol=2,
                    storage_old_hosts=self._hosts, rebuild_storage=self.rebuild,
                    entry_path="setup", installed_framework_sha256=self._fingerprint,
                    setup_args=self.args)
            publication.__exit__(None, None, None)
            publication = None
            return self
        except BaseException:
            if publication is not None:
                publication.__exit__(*sys.exc_info())
            self._transaction.__exit__(*sys.exc_info())
            self._transaction = None
            raise

    def _update(self, **fields):
        if not upgrade_lib.update_upgrade_lock(self.root, **fields):
            raise MigrationRequired("storage_checkpoint_write_failed")

    def _bind_restored_parent(self, parent: dict) -> None:
        """Point the checkpoint at the parent the retirement is about to restore (change 1zrag).

        Written BEFORE the receipt, so either crash point stays resumable: with
        the stuck record still on disk, ``_inspect`` proves continuity through
        ``setup_completed_parent``; with the parent restored, the ids match.
        """
        self._update(storage_migration_id=parent["migration_id"], setup_completed_parent={
            "migration_id": parent["migration_id"], "receipt_sha256": _receipt_fingerprint(parent)})

    def _validate(self):
        if self.requires_index and framework_fingerprint(self.root) != self._fingerprint:
            raise MigrationRequired("storage_setup_source_changed: installed source changed during setup; restore recorded source and retry")

    def prepare(self):
        if not self.requires_index:
            return
        self._validate()
        # A bootstrap interpreter may have been unable to probe an already
        # current database. Reclassify after canonical dependency provisioning.
        state = migration.detect(self.root / ".wavefoundry/index")
        import venv_bootstrap
        if venv_bootstrap.activation_deferred() and state["sqlite_schema"] == "runtime_unavailable":
            # Change 1zrag: provisioning ended without activating the tool venv,
            # so the probe above never ran the native runtime. Classifying from
            # that would start a spurious kind; refuse before any receipt write.
            raise MigrationRequired(
                "storage_setup_runtime_unavailable: the tool venv was not activated after "
                f"dependency provisioning; rerun {setup_command(self.root)}. Index and receipt are unchanged")
        if (state["receipt"] and state["receipt"]["state"] != "complete"
                and migration.retire_prestaging_noop(self.root, self._fingerprint,
                                                     before_restore=self._bind_restored_parent)):
            # Change 1zrag: a spurious pre-staging record over an already-current
            # store was retired in one write; reclassify from the retired record.
            state = migration.detect(self.root / ".wavefoundry/index")
        pending = state["receipt"] and state["receipt"]["state"] != "complete"
        if not state["migration_required"] and not pending and not self._hosts:
            self._inspect()
            upgrade_lib.remove_upgrade_lock(self.root)
            self.requires_index = False
            return
        with _environment(migration.CONFIRM_ENV, "1" if self.confirmed else None):
            receipt = migration.prepare_upgrade(self._ctx)
        import setup_index
        state = migration.detect(self.root / ".wavefoundry/index")
        if not migration.rebuild_requested(receipt) and any(name in state["legacy"] for name in ("docs.lance", "code.lance")):
            setup_index.ensure_migration_deps(self.root)
        if migration.rebuild_requested(receipt):
            rc = setup_index.main([*self.args, "--prewarm-only"])
            if rc:
                raise MigrationRequired("storage_rebuild_models_unavailable: source and receipt retained")
        self._validate()
        migration.migrate_legacy(self.root)
        self._update(current_phase="setup_index")

    def index_args(self, args):
        if not self.requires_index:
            return list(args)
        result = [arg for arg in args if arg not in
                  {"--background-code", "--background-docs", "--docs-only", "--code-only", "--graph-only"}]
        receipt = migration.read_receipt(self.root / ".wavefoundry/index")
        if migration.rebuild_requested(receipt) and "--full" not in result:
            result.append("--full")
        return result

    @contextmanager
    def publication(self):
        # Setup owns a direct epoch CAS, never an inherited upgrade parent's
        # staged-finalization destination or publisher authorization.
        with _environment(_PUBLISHER_ENV, None):
            if not self.requires_index:
                yield
                return
            self._validate()
            migration.begin_upgrade_publication(self.root)
            token = uuid.uuid4().hex
            self._update(publisher_grant=token, current_phase="setup_index")
            with _environment(_PUBLISHER_ENV, token):
                yield
            self._published = True

    def complete(self):
        if not self.requires_index:
            self._completed = True
            return
        self._validate()
        if not self._published:
            raise MigrationRequired(f"storage_all_layer_publication_unverified: rerun {setup_command(self.root)}")
        migration.record_upgrade_publication(self.root)
        import subprocess_util
        import venv_bootstrap
        venv_python = venv_bootstrap.tool_venv_python()
        python = str(venv_python) if venv_python.exists() else sys.executable
        result = subprocess_util.isolated_run(
            [python, str(self.root / ".wavefoundry/framework/scripts/sqlite_storage_migration.py"),
             "--verify", str(self.root)], cwd=str(self.root), check=False,
            capture_output=True, text=True)
        if result.returncode:
            raise MigrationRequired(f"storage_new_process_verification_failed: rerun {setup_command(self.root)}; cleanup remains blocked. "
                                    + str(getattr(result, "stderr", "") or "").strip())
        self._validate()
        cleaned = migration.cleanup_legacy(self.root)
        if cleaned.get("state") != "complete":
            raise MigrationRequired(f"storage_cleanup_incomplete: rerun {setup_command(self.root)}; checkpoint retained")
        self._inspect()
        upgrade_lib.remove_upgrade_lock(self.root)
        self._completed = True

    def __exit__(self, exc_type, exc, tb):
        try:
            if self.requires_index and not self._completed:
                checkpoint = upgrade_lib.read_upgrade_lock(self.root) or {}
                if checkpoint.get("entry_path") == "setup" and checkpoint.get("current_phase") != "storage_restart_required":
                    cause = "setup did not complete"
                    if exc is not None:
                        try:
                            cause = lifecycle_lock.path_free_exception_text(exc, self.root)
                        except Exception:
                            pass  # Retain the phase even if cause rendering fails.
                    self._update(failed_phase=checkpoint.get("current_phase", "setup_storage"),
                                 failed_at=time.time(), setup_failure=cause)
        finally:
            if self._transaction is not None:
                self._transaction.__exit__(exc_type, exc, tb)
        return False
