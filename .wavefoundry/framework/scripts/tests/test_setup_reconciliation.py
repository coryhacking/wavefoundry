"""Installed-tree storage ownership, real cutover, and recovery boundaries."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import setup_reconciliation as setup
import sqlite_storage_migration as migration
import upgrade_lib


class SetupReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.framework = self.root / ".wavefoundry/framework"
        self.framework.mkdir(parents=True)
        (self.framework / "VERSION").write_text("1.24.0")
        (self.framework / "behavior.py").write_text("VALUE = 1\n")
        self.index = self.root / ".wavefoundry/index"
        self.index.mkdir()
        self.addCleanup(patch.stopall)
        patch.object(migration, "discover_hosts", return_value=([], [])).start()

    def legacy(self):
        (self.index / "docs.lance").mkdir()
        (self.index / "docs.lance/data").write_bytes(b"preserve")

    def pause(self):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            with setup.session(self.root, ["--root", str(self.root)]) as run:
                run.prepare()
        self.assertEqual(stopped.exception.code, 3)
        return migration.read_receipt(self.index)

    def test_return_code_failure_reports_original_output_and_host_stop_continuation(self):
        import setup_readiness as readiness
        import setup_wavefoundry

        self.legacy()
        with patch.object(setup_wavefoundry, "_run_render_platform_surfaces", return_value=1), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(setup_wavefoundry.main(["--root", str(self.root)]), 1)
        before = upgrade_lib.read_upgrade_lock(self.root)
        self.assertEqual(before["failed_phase"], "setup_storage")
        self.assertEqual(before["setup_failure"], "setup did not complete")
        ordinary = readiness.setup_recovery_guidance(self.root)
        self.assertIn("original setup output", ordinary.description())
        self.assertIn("original setup output", migration.setup_resume_refusal(self.root, "preserve its checkpoint"))
        self.assertEqual(ordinary.argv[1:], ["setup", "--root", str(self.root)])
        with patch.object(setup_wavefoundry, "_run_render_platform_surfaces", return_value=0), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as pause:
                setup_wavefoundry.main(ordinary.argv[2:])
            self.assertEqual(pause.exception.code, 3)
        following = readiness.setup_recovery_guidance(self.root)
        self.assertIn("--confirm-hosts-stopped", following.argv)
        self.assertEqual(following.argv, upgrade_lib.read_upgrade_lock(self.root)["action_required"]["command_argv"])

    def test_pending_ordinary_failure_resumes_and_honors_recorded_continuation(self):
        import setup_readiness as readiness
        import setup_wavefoundry

        self.legacy()
        self.pause()
        # The confirmed retry begins conversion. Inject an ordinary transient
        # failure after the pending receipt exists, before a new action is set.
        with self.assertRaisesRegex(RuntimeError, 'transient failure'):
            with setup.session(self.root, ['--confirm-hosts-stopped']) as run:
                run._update(action_required=None, current_phase='setup_storage')
                raise RuntimeError('transient failure')
        receipt = migration.read_receipt(self.index)
        receipt.pop('restart_action', None)
        (self.index / 'sqlite-migration.json').write_text(json.dumps(receipt))
        ordinary = readiness.setup_recovery_guidance(self.root)
        self.assertEqual(ordinary.argv, readiness.repository_launcher_argv(self.root, 'setup', '--root', str(self.root)))
        with patch.object(setup_wavefoundry, '_run_render_platform_surfaces', return_value=0), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit) as pause:
            setup_wavefoundry.main(ordinary.argv[2:])
        self.assertEqual(pause.exception.code, 3)
        with self.assertRaisesRegex(RuntimeError, 'recorded continuation failure'):
            with setup.session(self.root, ['--confirm-hosts-stopped']) as run:
                run._update(current_phase='setup_storage')
                raise RuntimeError('recorded continuation failure')
        next_step = readiness.setup_recovery_guidance(self.root)
        self.assertIn('--confirm-hosts-stopped', next_step.argv)
        self.assertIn('setup_storage', next_step.description())
        refusal = migration.setup_resume_refusal(self.root, 'preserve its checkpoint')
        self.assertTrue(refusal.endswith(readiness.format_command(next_step.argv)), refusal)

    def test_failed_session_preserves_safe_cause_even_when_rendering_fails(self):
        import errno
        import setup_readiness as readiness

        self.legacy()
        for broken in (False, True):
            fn = setup.lifecycle_lock.path_free_exception_text
            with patch.object(setup.lifecycle_lock, 'path_free_exception_text',
                              side_effect=RuntimeError("render failed") if broken else fn), \
                    self.assertRaises(OSError):
                with setup.session(self.root, []):
                    raise OSError(errno.ENOENT, 'opaque message', str(self.root / 'private.txt'))
            lock = upgrade_lib.read_upgrade_lock(self.root)
            self.assertEqual(lock['failed_phase'], 'setup_storage')
            self.assertTrue(lock['failed_at'])
            self.assertNotIn(str(self.root), lock['setup_failure'])
            if broken:
                self.assertIn("original setup output", readiness.setup_recovery_guidance(self.root).description())
            else:
                self.assertIn('private.txt', lock['setup_failure'])
                self.assertIn('FileNotFoundError', lock['setup_failure'])

    def test_fixing_release_handoff_preserves_pending_conversion_owner(self):
        import upgrade_wavefoundry as upgrade

        self.legacy()
        with self.assertRaises(RuntimeError):
            with setup.session(self.root, []):
                raise RuntimeError('ordinary failure')
        self.framework.joinpath('behavior.py').write_text('VALUE = 2')
        with self.assertRaisesRegex(migration.MigrationRequired, 'storage_setup_source_changed'):
            with setup.session(self.root, []):
                pass
        with self.assertRaisesRegex(ValueError, 'storage_setup_resume_required'):
            upgrade._pending_upgrade(self.root)
        checkpoint = upgrade_lib.upgrade_lock_path(self.root)
        checkpoint.rename(self.root / 'saved-checkpoint.json')
        self.assertIsNone(upgrade._pending_upgrade(self.root))
        self.pause()  # The fixing framework enters and records the conversion.
        self.framework.joinpath('behavior.py').write_text('VALUE = 3')
        checkpoint.rename(self.root / 'saved-pending-checkpoint.json')
        with self.assertRaisesRegex(ValueError, 'storage_setup_resume_required'):
            upgrade._pending_upgrade(self.root)
        with self.assertRaisesRegex(migration.MigrationRequired, 'storage_setup_source_changed'):
            with setup.session(self.root, []):
                pass

    def test_upgrade_prompt_describes_both_recovery_boundaries(self):
        from upstream_fixture_support import source_carriers

        root = SCRIPTS.parents[2]
        carriers = ['.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md',
                    'docs/prompts/upgrade-wavefoundry.prompt.md']
        for relative in source_carriers(self, carriers, root=root):
            doc = root / relative
            with self.subTest(doc=doc):
                section = doc.read_text().split('## Setup after a clone or pull', 1)[1].split('\n## ', 1)[0]
                words = ' '.join(section.split())
                for instruction in ('no setup or upgrade is running', 'Stop every Wavefoundry host',
                                    'entry_path: setup', 'failed_phase', 'state: complete',
                                    'move the checkpoint outside the repository', 'after setup completes',
                                    'Leave setup paused', 'compatible older framework/runtime',
                                    'leave both files in place', 'original index', 'receipt'):
                    self.assertIn(instruction, words)

    def test_fresh_setup_has_no_receipt_and_no_archive_discovery(self):
        (self.root / "unrelated.zip").write_bytes(b"not an archive")
        import upgrade_wavefoundry
        with patch.object(upgrade_wavefoundry, "_find_zip", side_effect=AssertionError("archive discovery")):
            for _ in range(2):
                with setup.session(self.root, []) as run:
                    self.assertFalse(run.requires_index)
                    run.prepare()
                    run.complete()
        self.assertIsNone(migration.read_receipt(self.index))
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_preflight_precedes_setup_work_and_names_known_or_unavailable_observations(self):
        import setup_index
        import setup_wavefoundry
        import venv_bootstrap
        from contextlib import ExitStack

        for observed in (True, False):
            with self.subTest(observed=observed), ExitStack() as stack:
                stderr = stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
                stack.enter_context(patch.object(venv_bootstrap, "ensure_python_resolves"))
                stack.enter_context(patch.object(venv_bootstrap, "activate_tool_venv"))
                stack.enter_context(patch.object(venv_bootstrap, "_venv_python_version",
                                                 return_value=(3, 12) if observed else None))
                stack.enter_context(patch.object(setup_index, "_uv_bin",
                                                 return_value=Path(sys.executable) if observed else None))
                stack.enter_context(patch.object(setup_index, "_uv_version", return_value=(1, 2, 3)))
                stack.enter_context(patch.dict(os.environ, {"CODEX_THREAD_ID": "fixture-private-value"}))
                hosts = ([{"kind": "mcp", "pid": 1234}], []) if observed else ([], ["Process discovery failed"])
                stack.enter_context(patch.object(migration, "discover_hosts", return_value=hosts))
                def before_mutation(*args):
                    text = stderr.getvalue()
                    for value in ("Setup preflight", "Codex", "external terminal", "hidden processes"):
                        self.assertIn(value, text)
                    self.assertNotIn("fixture-private-value", text)
                    for value in (("uv version 1.2.3", "mcp PID 1234", "Python 3.12") if observed
                                  else ("uv version unknown", "unavailable", "Python unknown")):
                        self.assertIn(value, text)
                    raise setup.MigrationRequired("end fixture before setup writes")
                stack.enter_context(patch.object(setup, "session", side_effect=before_mutation))
                self.assertEqual(setup_wavefoundry.main(["--root", str(self.root)]), 1)

    def test_partial_refusals_name_the_storage_owner_without_publishing(self):
        self.legacy()
        def refuse(*expected):
            before = [p for p in (self.index / "sqlite-migration.json",
                                  self.root / ".wavefoundry/upgrade-in-progress.json")]
            saved = {p: p.read_bytes() if p.exists() else None for p in before}
            with self.assertRaises(setup.MigrationRequired) as refusal:
                with setup.session(self.root, ["--deps-only"]):
                    self.fail("partial setup acquired publication authority")
            for value in ("storage_setup_publication_required", "reconcile all layers", "setup", *expected):
                self.assertIn(value, str(refusal.exception))
            self.assertEqual(saved, {p: p.read_bytes() if p.exists() else None for p in before})
        refuse("docs.lance", "source version unknown", "schema 8")
        shutil.rmtree(self.index / "docs.lance")
        with patch.object(migration, "discover_hosts", return_value=([{"kind":"mcp", "pid":100}], [])):
            refuse("hosts observed")
        # Enter through the real checkpoint validation with no current conversion.
        with patch.object(setup.session, "_inspect", return_value=(None, {"entry_path":"setup"})):
            refuse("recorded setup checkpoint")

    def test_pause_binds_source_and_setup_continuation(self):
        self.legacy()
        receipt = self.pause()
        action = receipt["restart_action"]
        self.assertEqual(receipt["entry_path"], "setup")
        self.assertIn("setup_wavefoundry.py", action["command_argv"][1])
        self.assertIn("--confirm-hosts-stopped", action["command_argv"])
        self.assertNotIn("--pack", action["command_argv"])
        self.assertIsNotNone(migration.read_restart_action(self.root, 3, action["invocation_token"]))
        self.assertEqual((self.index / "docs.lance/data").read_bytes(), b"preserve")

    def test_device_drift_resume_preserves_producer_identity_and_action_binding(self):
        self.legacy()
        self.pause()
        identity = migration._identity
        def drift(path):
            captured = identity(path)
            return dict(captured, device=captured['device'] + 17)
        receipt_path = self.index / migration.RECEIPT
        before = receipt_path.read_bytes()
        prior = upgrade_lib.read_upgrade_lock(self.root)
        with patch.object(migration, '_identity', side_effect=drift):
            action = prior['action_required']
            self.assertIsNotNone(migration.read_restart_action(self.root, 3, action['invocation_token']))
            with setup.session(self.root, ['--confirm-hosts-stopped']) as run:
                checkpoint = upgrade_lib.read_upgrade_lock(self.root)
                self.assertEqual(checkpoint['root_identity'], prior['root_identity'])
                self.assertEqual(checkpoint['action_required'], prior['action_required'])
                self.assertEqual(run._inspect()[0]['restart_action'], action)
        self.assertEqual(receipt_path.read_bytes(), before)

    def test_setup_preflight_recovery_keeps_recorded_owner(self):
        import setup_index
        import sqlite_runtime
        self.legacy()
        self.pause()
        for failure in (sqlite_runtime.RuntimeUnavailable("binding unavailable"),
                        sqlite_runtime.StorageRecoveryRequired("WAL unavailable")):
            with self.subTest(failure=type(failure).__name__):
                with patch.object(setup_index, "ensure_migration_deps"), \
                        patch.object(sqlite_runtime, "preflight", side_effect=failure):
                    with self.assertRaises(migration.MigrationRequired) as caught:
                        with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                            run.prepare()
                message = str(caught.exception)
                self.assertIn("recorded owning setup or upgrade continuation", message)
                self.assertNotIn("wf_upgrade", message)
                self.assertEqual(migration.read_receipt(self.index)["entry_path"], "setup")
                self.assertEqual((self.index / "docs.lance/data").read_bytes(), b"preserve")

    def test_shared_forward_and_cleanup_advice_preserves_owner(self):
        for message in (migration._forward_recovery(self.index / "index-state.sqlite"),
                        str(migration._unknown_staging(self.index / "unknown"))):
            self.assertIn("recorded owning setup or upgrade continuation", message)
            self.assertNotIn("standard upgrade", message)
            self.assertNotIn("wf_upgrade", message)

    def test_same_version_source_drift_refuses_without_changing_receipt(self):
        self.legacy()
        self.pause()
        before = (self.index / migration.RECEIPT).read_bytes()
        (self.framework / "behavior.py").write_text("VALUE = 2\n")
        with self.assertRaisesRegex(setup.MigrationRequired, "source_changed"):
            with setup.session(self.root, ["--confirm-hosts-stopped"]):
                self.fail("drift guard bypassed")
        self.assertEqual(before, (self.index / migration.RECEIPT).read_bytes())

    def test_source_guard_control_detects_injected_bypass(self):
        self.legacy()
        receipt = self.pause()
        (self.framework / "behavior.py").write_text("CHANGED = True\n")
        with self.assertRaises(setup.MigrationRequired):
            setup.validate_source_binding(self.root, receipt)
        # Control: replacing the fingerprint oracle makes the same drift pass.
        with patch.object(setup, "framework_fingerprint", return_value=receipt["installed_framework_sha256"]):
            setup.validate_source_binding(self.root, receipt)

    def test_foreign_checkpoint_preserved_before_any_setup_write(self):
        upgrade_lib.write_upgrade_lock(self.root, "old", "new", self.root / "original.zip")
        path = upgrade_lib.upgrade_lock_path(self.root)
        before = path.read_bytes()
        with self.assertRaisesRegex(setup.MigrationRequired, "foreign_upgrade"):
            with setup.session(self.root, []):
                self.fail("foreign owner accepted")
        self.assertEqual(before, path.read_bytes())

    def test_foreign_owner_guard_control_detects_injected_bypass(self):
        upgrade_lib.write_upgrade_lock(self.root, "old", "new", self.root / "original.zip")
        with self.assertRaises(setup.MigrationRequired):
            with setup.session(self.root, []):
                self.fail("owner guard bypassed")
        reached = False
        with patch.object(setup.session, "_inspect", return_value=(None, None)):
            with setup.session(self.root, []):
                reached = True
        self.assertTrue(reached, "control mutation must cross the ownership boundary")

    def test_package_receipt_without_checkpoint_is_not_adopted(self):
        self.legacy()
        receipt = self.pause()
        receipt.pop("entry_path")
        receipt.update(pack_path=str(self.root / "original.zip"), pack_sha256="a" * 64)
        migration._write(self.index, receipt)
        upgrade_lib.remove_upgrade_lock(self.root)
        before = (self.index / migration.RECEIPT).read_bytes()
        with self.assertRaisesRegex(setup.MigrationRequired, "foreign_upgrade"):
            with setup.session(self.root, []):
                self.fail("archive owner accepted")
        self.assertEqual(before, (self.index / migration.RECEIPT).read_bytes())
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_lost_checkpoint_restores_setup_owner(self):
        self.legacy()
        receipt = self.pause()
        upgrade_lib.remove_upgrade_lock(self.root)
        migration.restore_checkpoint(self.root)
        restored = upgrade_lib.read_upgrade_lock(self.root)
        self.assertEqual(restored["entry_path"], "setup")
        self.assertEqual(restored["installed_framework_sha256"], receipt["installed_framework_sha256"])
        self.assertEqual(restored["root_identity"], receipt["root_identity"])

    # Wave 1zrak (DEL-R1): an uninspectable lock is not a foreign upgrade.

    @contextlib.contextmanager
    def _denied_lock_stat(self):
        import errno

        real_stat = os.stat
        lock = upgrade_lib.upgrade_lock_path(self.root)
        denied = {os.path.abspath(lock), os.path.realpath(lock)}

        def fake_stat(path, *args, **kwargs):
            if (kwargs.get("follow_symlinks", True) and not isinstance(path, int)
                    and os.path.abspath(os.fspath(path)) in denied):
                raise PermissionError(errno.EACCES, "Permission denied", os.fspath(path))
            return real_stat(path, *args, **kwargs)

        with patch("os.stat", fake_stat):
            yield

    @staticmethod
    def _upgrade_lib_without_helpers():
        """An older cached ``upgrade_lib`` that predates the 1zrak helpers."""
        import types

        older = types.ModuleType("upgrade_lib")
        for name, value in vars(upgrade_lib).items():
            if name not in {"upgrade_lock_unreadable_cause", "upgrade_lock_unreadable_message"}:
                setattr(older, name, value)
        return older

    def test_restore_checkpoint_refuses_an_uninspectable_setup_lock_path_free(self):
        self.legacy()
        self.pause()
        with self._denied_lock_stat(), self.assertRaises(setup.MigrationRequired) as raised:
            migration.restore_checkpoint(self.root)
        message = str(raised.exception)
        self.assertIn("storage_setup_upgrade_lock_unreadable", message)
        self.assertIn(".wavefoundry/upgrade-in-progress.json cannot be inspected (Permission denied)", message)
        self.assertNotIn(str(self.root), message)

    def test_older_cached_upgrade_lib_keeps_the_older_refusal(self):
        """Mixed versions: without the helper, both sites keep the pre-1zrak
        refusal instead of raising ``AttributeError``."""
        self.legacy()
        self.pause()
        older = self._upgrade_lib_without_helpers()
        with patch.dict(sys.modules, {"upgrade_lib": older}), \
             patch.object(setup, "upgrade_lib", older), self._denied_lock_stat():
            with self.assertRaisesRegex(setup.MigrationRequired, "storage_setup_foreign_upgrade"):
                migration.restore_checkpoint(self.root)
            with self.assertRaisesRegex(setup.MigrationRequired, "storage_setup_foreign_upgrade") as refused:
                with setup.session(self.root, []):
                    self.fail("an uninspectable lock was accepted")
            self.assertNotIn("--resume", str(refused.exception))
            self.assertNotIn("Operator-run", str(refused.exception))

    def test_no_database_old_host_requires_handoff_and_refuses_live_resume(self):
        host = {"kind": "mcp", "pid": 12345}
        with patch.object(migration, "discover_hosts", return_value=([host], [])):
            receipt = self.pause()
            self.assertEqual(receipt["reason"], "existing_framework_without_index")
            with patch.object(migration, "_host_is_running", return_value=True):
                with self.assertRaises(setup.MigrationRequired):
                    with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                        run.prepare()
        self.assertFalse((self.index / "index.sqlite").exists())

    def test_setup_receipt_cannot_be_resumed_by_upgrade(self):
        self.legacy()
        self.pause()
        from types import SimpleNamespace
        ctx = SimpleNamespace(root=self.root, zip_path=None, from_version="1.24.0", to_version="1.24.0")
        with self.assertRaisesRegex(setup.MigrationRequired, "setup_resume_required"):
            migration.prepare_upgrade(ctx)

    def test_windows_continuation_quotes_and_strips_duplicate_root(self):
        with patch.object(migration.os, "name", "nt"):
            # pathlib constructs PosixPath from the existing concrete root on
            # POSIX; patch only the module's Path factory to keep that fixture.
            with patch.object(migration, "Path", type(self.root)):
                action = migration.restart_command(self.root, None, True, entry_path="setup",
                    setup_args=["--root", "old root", "--include-tests"])
        self.assertEqual(action["command_shell"], "PowerShell")
        self.assertEqual(action["command_argv"].count("--root"), 1)
        self.assertIn("--rebuild-storage", action["command_argv"])
        self.assertTrue(action["command"].startswith("& '"))

    def test_cache_change_does_not_change_installed_behavior_fingerprint(self):
        before = setup.framework_fingerprint(self.root)
        (self.framework / "test-cache.json").write_text("{}")
        cache = self.framework / "__pycache__"
        cache.mkdir()
        (cache / "ignored.pyc").write_bytes(b"cache")
        self.assertEqual(before, setup.framework_fingerprint(self.root))
        finder = self.framework / ".DS_Store"
        finder.write_bytes(b"Finder metadata")
        self.assertEqual(before, setup.framework_fingerprint(self.root))
        finder.unlink()
        self.assertEqual(before, setup.framework_fingerprint(self.root))

    def test_interrupted_publication_retains_checkpoint_and_grant_does_not_leak(self):
        self.legacy()
        self.pause()
        previous = os.environ.get(setup._PUBLISHER_ENV)
        with self.assertRaisesRegex(RuntimeError, "build failed"):
            with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                with patch.object(migration, "begin_upgrade_publication"):
                    with run.publication():
                        self.assertTrue(os.environ.get(setup._PUBLISHER_ENV))
                        raise RuntimeError("build failed")
        self.assertEqual(previous, os.environ.get(setup._PUBLISHER_ENV))
        self.assertIsNotNone(upgrade_lib.read_upgrade_lock(self.root))
        self.assertEqual((self.index / "docs.lance/data").read_bytes(), b"preserve")

    def test_checkpoint_migration_id_cannot_be_removed(self):
        self.legacy()
        self.pause()
        upgrade_lib.update_upgrade_lock(self.root, storage_migration_id=None)
        with self.assertRaisesRegex(setup.MigrationRequired, "checkpoint_mismatch"):
            with setup.session(self.root, []):
                self.fail("missing operation identity accepted")

    def test_checkpoint_root_identity_mismatch_refuses_without_mutation(self):
        self.legacy()
        self.pause()
        upgrade_lib.update_upgrade_lock(self.root, root_identity={"device": -1, "inode": -1})
        checkpoint_path = upgrade_lib.upgrade_lock_path(self.root)
        checkpoint_before = checkpoint_path.read_bytes()
        receipt_before = (self.index / migration.RECEIPT).read_bytes()
        with self.assertRaisesRegex(setup.MigrationRequired, "checkpoint_mismatch"):
            with setup.session(self.root, ["--confirm-hosts-stopped"]):
                self.fail("changed checkpoint root identity accepted")
        self.assertEqual(checkpoint_before, checkpoint_path.read_bytes())
        self.assertEqual(receipt_before, (self.index / migration.RECEIPT).read_bytes())
        self.assertEqual((self.index / "docs.lance/data").read_bytes(), b"preserve")

    def test_model_preflight_failure_preserves_legacy_source(self):
        self.legacy()
        import setup_index
        with patch.object(setup_index, "main", return_value=2), self.assertRaisesRegex(setup.MigrationRequired, "models_unavailable"):
            with setup.session(self.root, ["--confirm-hosts-stopped", "--rebuild-storage"]) as run:
                run.prepare()
        self.assertEqual((self.index / "docs.lance/data").read_bytes(), b"preserve")
        self.assertIsNotNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_runtime_provisioning_reclassifies_current_store_without_restart(self):
        real = migration.detect(self.index)
        initial = dict(real, migration_required=True, authority_role="current", sqlite_schema="runtime_unavailable")
        ready = dict(real, migration_required=False, authority_role="current", sqlite_schema=migration.SCHEMA_VERSION)
        with patch.object(migration, "detect", side_effect=[initial, ready]), patch.object(migration, "prepare_upgrade") as prepare:
            with setup.session(self.root, []) as run:
                self.assertTrue(run.requires_index)
                run.prepare()
                self.assertFalse(run.requires_index)
                run.complete()
        prepare.assert_not_called()
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_upgrade_refuses_setup_owner_before_materialization_or_package_search(self):
        self.legacy()
        self.pause()
        import upgrade_wavefoundry
        before = upgrade_lib.upgrade_lock_path(self.root).read_bytes()
        with patch.object(upgrade_wavefoundry, "materialize_lifecycle_policy", side_effect=AssertionError("mutation")), \
             patch.object(upgrade_wavefoundry, "_find_zip", side_effect=AssertionError("package search")), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(upgrade_wavefoundry.main(["--root", str(self.root), "--materialize-lifecycle-policy"]), 3)
            self.assertEqual(upgrade_wavefoundry.main(["--root", str(self.root), "--yes"]), 3)
        self.assertEqual(before, upgrade_lib.upgrade_lock_path(self.root).read_bytes())

    def test_require_ready_dispatches_to_receipt_owner(self):
        # Change 22r96 (AC-3): a setup-owned migration names the repository-
        # selected launcher, in the prose and in the graph-read diagnostic.
        import graph_snapshot
        from setup_commands import setup_recovery
        expected = setup_recovery(self.root)
        self.assertNotEqual(expected["recovery_usage"], "wf setup")

        def refusal():
            with self.assertRaises(setup.MigrationRequired) as raised:
                migration.require_ready(self.index)
            return raised.exception

        def assert_setup_owned(exc):
            self.assertIn("run " + expected["recovery_usage"] + ";", str(exc))
            self.assertNotIn("run wf setup", str(exc))
            diagnostic = graph_snapshot._read_failure("project", exc, self.index).diagnostic
            self.assertEqual(diagnostic["code"], "storage_migration_required")
            for key in ("recovery_usage", "recovery_argv", "recovery_shell"):
                self.assertEqual(diagnostic[key], expected[key], key)
            self.assertNotIn("run wf setup", diagnostic["message"])

        self.legacy()
        assert_setup_owned(refusal())
        receipt = self.pause()
        assert_setup_owned(refusal())
        receipt.pop("entry_path")
        migration._write(self.index, receipt)
        upgrade_owned = refusal()
        self.assertIn("run wf_upgrade", str(upgrade_owned))
        diagnostic = graph_snapshot._read_failure("project", upgrade_owned, self.index).diagnostic
        self.assertEqual(diagnostic["recovery_usage"], "wf_upgrade_status()")
        self.assertEqual(diagnostic["recovery_tools"], ["wf_upgrade_status"])
        self.assertNotIn("recovery_argv", diagnostic)

    def test_setup_checkpoint_publication_tail_names_selected_setup_launcher(self):
        # Change 22r96 (AC-3): the prose tail embeds the selected command.
        import publication_control
        from setup_commands import setup_recovery
        command = setup_recovery(self.root)["recovery_usage"]
        self.assertNotEqual(command, "wf setup")
        tail = publication_control._checkpoint_recovery_tail({"entry_path": "setup"}, self.root)
        self.assertIn(command, tail)
        for bare in ("run wf setup", "rerun ordinary wf setup"):
            self.assertNotIn(bare, tail)
        recorded = publication_control._checkpoint_recovery_tail(
            {"entry_path": "setup", "action_required": {"command": "RECORDED"}}, self.root)
        self.assertEqual(recorded, "resume the recorded wf setup continuation: RECORDED")
        rootless = publication_control._checkpoint_recovery_tail({"entry_path": "setup"})
        self.assertNotIn("rerun ordinary wf setup", rootless)
        self.assertTrue(rootless.startswith("Select the repository"), rootless)


class NativeSetupTests(unittest.TestCase):
    def setUp(self):
        import test_sqlite_storage_migration as fixtures
        self.fixture = fixtures.SchemaEightKindTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root, self.index = self.fixture.root, self.fixture.index
        framework = self.root / ".wavefoundry/framework"
        shutil.copytree(SCRIPTS, framework / "scripts",
                        ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc"))
        (framework / "VERSION").write_text("1.24.0")
        self.addCleanup(patch.stopall)
        patch.object(migration, "discover_hosts", return_value=([], [])).start()

    def test_schema_seven_partial_refusal_names_both_formats_and_preserves_source(self):
        source = self.fixture._seed("7")
        before = source.read_bytes()
        with self.assertRaises(setup.MigrationRequired) as refusal:
            with setup.session(self.root, ["--prewarm-only"]):
                self.fail("prewarm must not convert the database")
        for value in (source.name, "schema 7", "index.sqlite", "schema 8", "storage_setup_publication_required"):
            self.assertIn(value, str(refusal.exception))
        self.assertEqual(source.read_bytes(), before)
        self.assertIsNone(migration.read_receipt(self.index))

    def test_schema_seven_cutover_verifies_in_child_and_preserves_auxiliary(self):
        # Two installed checkouts: A supplies pulled framework bytes; B retains
        # its own older host-local database, memory and unrelated archive.
        with tempfile.TemporaryDirectory() as checkout:
            checkout_a = Path(checkout).resolve()
            source_framework = checkout_a / ".wavefoundry/framework"
            target_framework = self.root / ".wavefoundry/framework"
            shutil.copytree(target_framework, source_framework)
            (source_framework / "pulled-behavior.py").write_text("REVISION = 2\n")
            (target_framework / "pulled-behavior.py").write_text("REVISION = 1\n")
            source_hash = setup.framework_fingerprint(checkout_a)
            shutil.copytree(source_framework, target_framework, dirs_exist_ok=True)
            self.assertEqual(source_hash, setup.framework_fingerprint(self.root))
            self._complete_schema_seven_fixture()
            self.assertEqual(source_hash, setup.framework_fingerprint(checkout_a))
            self.assertFalse((checkout_a / ".wavefoundry/index").exists())

        # Real cleanup retains historical work and candidate fields. A later
        # bootstrap failure must not mistake them for a live staging directory.
        receipt_path = self.index / migration.RECEIPT
        before = receipt_path.read_bytes(), self.fixture.current.read_bytes(), migration._identity(self.fixture.current)
        fail_before_preparation(self.root, seed=False)
        (target_framework / "pulled-behavior.py").write_text("REVISION = 3\n")
        with setup.session(self.root, []) as run:
            run.prepare()
            with run.publication():
                pass
            run.complete()
        self.assertEqual(before, (receipt_path.read_bytes(), self.fixture.current.read_bytes(),
                                  migration._identity(self.fixture.current)))

    def _complete_schema_seven_fixture(self):
        rows = [{"id": "retained-vector", "path": "docs/a.md", "kind": "docs",
                 "text": "preserve searchable embedding", "tags": [], "start_line": 1,
                 "end_line": 1, "vector": [1.0] + [0.0] * 383}]
        source = self.fixture._seed("7", rows=rows)
        import sqlite_runtime
        with contextlib.closing(sqlite_runtime.connect(source, read_only=True)) as conn:
            original_embedding = conn.execute("SELECT embedding FROM vectors_docs").fetchone()
        memory = self.index / "memory-state.sqlite"
        memory.write_bytes(b"separate memory fixture preserved")
        (self.root / "wavefoundry-unrelated.zip").write_bytes(b"not a package")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                run.prepare()
                self.assertTrue(source.exists())
                self.assertEqual(run.index_args(["--background-code", "--docs-only"]), [])
                # The real staged kind already produced a complete all-layer
                # epoch; model-free fixture simulates the subsequent no-op pass.
                with run.publication():
                    pass
                run.complete()
        self.assertFalse(source.exists())
        self.assertEqual(memory.read_bytes(), b"separate memory fixture preserved")
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))
        receipt = migration.read_receipt(self.index)
        self.assertEqual(receipt["state"], "complete")
        self.assertNotEqual(receipt["verification"]["pid"], os.getpid())
        with contextlib.closing(sqlite_runtime.connect(self.fixture.current, read_only=True)) as conn:
            self.assertEqual(conn.execute("SELECT body FROM preserved_memory").fetchone(), ("retain me",))
            self.assertEqual(conn.execute("SELECT embedding FROM vectors_docs").fetchone(), original_embedding)
        with setup.session(self.root, []) as repeat:
            self.assertFalse(repeat.requires_index)
            repeat.complete()

    def test_failed_fresh_verification_retains_source_and_checkpoint(self):
        source = self.fixture._seed("7")
        import subprocess_util
        from types import SimpleNamespace
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(setup.MigrationRequired, "verification_failed"):
                with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                    run.prepare()
                    with run.publication():
                        pass
                    with patch.object(subprocess_util, "isolated_run", return_value=SimpleNamespace(returncode=9)):
                        run.complete()
        self.assertTrue(source.exists())
        self.assertIsNotNone(upgrade_lib.read_upgrade_lock(self.root))
        self.assertNotEqual(migration.read_receipt(self.index)["state"], "complete")
        # Same installed source and original source identity recover forward.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with setup.session(self.root, ["--confirm-hosts-stopped"]) as retry:
                retry.prepare()
                with retry.publication():
                    pass
                retry.complete()
        self.assertFalse(source.exists())
        self.assertEqual(migration.read_receipt(self.index)["state"], "complete")
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_newer_schema_refuses_preserving_database(self):
        source = self.fixture._seed("999")
        before = source.read_bytes()
        with self.assertRaisesRegex(setup.MigrationRequired, "schema_unsupported"):
            with setup.session(self.root, []):
                self.fail("newer schema accepted")
        self.assertEqual(source.read_bytes(), before)
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_legacy_receipt_cleanup_advances_its_owned_checkpoint(self):
        self.fixture._seed("6")
        import sqlite_runtime
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                run.prepare()
                prior = migration.read_receipt(self.index)
                self.assertEqual(prior["receipt_version"], 1)
                with run.publication():
                    # Model-free publication fixture, same native receipt
                    # convention as NativeMigrationTests in the migration suite.
                    with contextlib.closing(sqlite_runtime.connect(self.fixture.current)) as conn, conn:
                        conn.execute("UPDATE build_state SET status='complete', attempt_id='fixture', generation=1 WHERE id=1")
                run.complete()
        receipt = migration.read_receipt(self.index)
        self.assertEqual(receipt["receipt_version"], 2)
        self.assertNotEqual(receipt["migration_id"], prior["migration_id"])
        self.assertEqual(receipt["supersedes"]["migration_id"], prior["migration_id"])
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_fence_write_interruption_recovers_only_through_bound_parent(self):
        self.fixture._seed("6")
        import sqlite_runtime
        original_restore = migration.restore_checkpoint

        def interrupt_after_fence(root):
            receipt = migration.read_receipt(self.index)
            if receipt and receipt.get("reason") == "index_database_fence":
                raise RuntimeError("interrupted after fence receipt")
            return original_restore(root)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "interrupted after fence"):
                with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                    run.prepare()
                    with run.publication():
                        with contextlib.closing(sqlite_runtime.connect(self.fixture.current)) as conn, conn:
                            conn.execute("UPDATE build_state SET status='complete', attempt_id='fixture', generation=1 WHERE id=1")
                    with patch.object(migration, "restore_checkpoint", side_effect=interrupt_after_fence):
                        run.complete()
            receipt = migration.read_receipt(self.index)
            checkpoint = upgrade_lib.read_upgrade_lock(self.root)
            self.assertNotEqual(checkpoint["storage_migration_id"], receipt["migration_id"])
            self.assertEqual(checkpoint["storage_migration_id"], receipt["supersedes"]["migration_id"])
            with setup.session(self.root, ["--confirm-hosts-stopped"]) as retry:
                retry.prepare()
                with retry.publication():
                    pass
                retry.complete()
        self.assertEqual(migration.read_receipt(self.index)["state"], "complete")
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_completed_upgrade_parent_can_resume_interrupted_setup_kind(self):
        self.fixture._seed("7")
        prior = migration._new_receipt(self.fixture.ctx, self.root, self.index, migration.detect(self.index))
        prior.update(receipt_version=1, state="complete")
        prior.pop("kind", None)
        migration._write(self.index, prior)
        original_write = migration._write

        def interrupt_new_record(index, receipt):
            original_write(index, receipt)
            if receipt.get("entry_path") == "setup":
                raise RuntimeError("interrupted new setup receipt")

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "interrupted new setup receipt"):
                with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                    with patch.object(migration, "_write", side_effect=interrupt_new_record):
                        run.prepare()
            checkpoint = upgrade_lib.read_upgrade_lock(self.root)
            receipt = migration.read_receipt(self.index)
            self.assertEqual(checkpoint["storage_migration_id"], prior["migration_id"])
            self.assertNotEqual(receipt["migration_id"], prior["migration_id"])
            identity = migration._identity
            def drift(path):
                captured = identity(path)
                return dict(captured, device=captured['device'] + 17)
            parent_before = setup._receipt_fingerprint(receipt['supersedes'])
            with patch.object(migration, '_identity', side_effect=drift), setup.session(self.root, ["--confirm-hosts-stopped"]) as retry:
                self.assertEqual(setup._receipt_fingerprint(migration.read_receipt(self.index)['supersedes']), parent_before)
                retry.prepare()
                with retry.publication():
                    pass
                retry.complete()
        self.assertEqual(migration.read_receipt(self.index)["state"], "complete")
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_completed_parent_digest_mismatch_refuses_interrupted_handoff(self):
        source = self.fixture._seed("7")
        prior = migration._new_receipt(self.fixture.ctx, self.root, self.index, migration.detect(self.index))
        prior.update(receipt_version=1, state="complete")
        prior.pop("kind", None)
        migration._write(self.index, prior)
        original_write = migration._write

        def interrupt_new_record(index, receipt):
            original_write(index, receipt)
            if receipt.get("entry_path") == "setup":
                raise RuntimeError("interrupted new setup receipt")

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "interrupted new setup receipt"):
                with setup.session(self.root, ["--confirm-hosts-stopped"]) as run:
                    with patch.object(migration, "_write", side_effect=interrupt_new_record):
                        run.prepare()
        checkpoint = upgrade_lib.read_upgrade_lock(self.root)
        binding = dict(checkpoint["setup_completed_parent"], receipt_sha256="0" * 64)
        upgrade_lib.update_upgrade_lock(self.root, setup_completed_parent=binding)
        checkpoint_path = upgrade_lib.upgrade_lock_path(self.root)
        checkpoint_before = checkpoint_path.read_bytes()
        receipt_before = (self.index / migration.RECEIPT).read_bytes()
        source_before = source.read_bytes()
        identity = migration._identity
        def drift(path):
            captured = identity(path)
            return dict(captured, device=captured['device'] + 17)
        with patch.object(migration, '_identity', side_effect=drift), self.assertRaisesRegex(setup.MigrationRequired, "checkpoint_mismatch"):
            with setup.session(self.root, ["--confirm-hosts-stopped"]):
                self.fail("mismatched completed-parent digest accepted")
        self.assertEqual(checkpoint_before, checkpoint_path.read_bytes())
        self.assertEqual(receipt_before, (self.index / migration.RECEIPT).read_bytes())
        self.assertEqual(source_before, source.read_bytes())


class StuckPrestagingRecordTests(NativeSetupTests):
    """Change 1zrag AC-6/AC-7: setup retires the field's spurious pre-staging record."""

    # Run only this class's tests, on NativeSetupTests's fixture.
    test_schema_seven_cutover_verifies_in_child_and_preserves_auxiliary = None
    test_failed_fresh_verification_retains_source_and_checkpoint = None
    test_newer_schema_refuses_preserving_database = None
    test_legacy_receipt_cleanup_advances_its_owned_checkpoint = None
    test_fence_write_interruption_recovers_only_through_bound_parent = None
    test_completed_upgrade_parent_can_resume_interrupted_setup_kind = None
    test_completed_parent_digest_mismatch_refuses_interrupted_handoff = None

    def _stuck(self, setup_owned_parent=False):
        """Reproduce the field write: a stale native binding probed the current store as
        ``runtime_unavailable``; setup wrote a kind record over the complete kind parent and
        the next ``restore_checkpoint`` refused it (the unfixed reader). Then the framework
        bytes change, as they do when the fixed release is installed.

        ``setup_owned_parent`` binds the completed parent to these (old) framework bytes,
        as a parent that setup itself completed would be."""
        current = self.fixture._seed(migration.SCHEMA_VERSION, name=self.fixture.current)
        grandparent = {"receipt_version": migration.RECEIPT_VERSION_LEGACY,
                       "migration_id": "b" * 32, "index_dir": str(self.index.resolve()),
                       "root_identity": migration._identity(self.root), "state": "complete",
                       "old_hosts": [], "artifacts": {}, "reason": "legacy_storage"}
        state = dict(migration.detect(self.index), kind_required=True)
        parent = migration._new_receipt(self.fixture.ctx, self.root, self.index, state, superseded=grandparent)
        parent.update(state="complete", published_sqlite_identity=migration._identity(current))
        if setup_owned_parent:
            parent.update(entry_path="setup", setup_args=[],
                          installed_framework_sha256=setup.framework_fingerprint(self.root))
        migration._write(self.index, parent)
        parent = migration.read_receipt(self.index)
        real_schema = migration._database_schema
        stale = lambda path: "runtime_unavailable" if Path(path).exists() else real_schema(path)
        with patch.object(migration, "_database_schema", side_effect=stale), \
                patch.object(migration, "restore_checkpoint",
                             side_effect=migration.MigrationRequired("storage_receipt_supersedes_invalid")), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(setup.MigrationRequired, "supersedes_invalid"):
                with setup.session(self.root, []) as run:
                    run.prepare()
        stuck = migration.read_receipt(self.index)
        self.assertEqual((stuck["receipt_version"], stuck["kind"], stuck["state"], stuck["source_database"],
                          stuck["reason"], stuck["entry_path"], stuck["source_version"], stuck["target_version"]),
                         (2, migration.KIND_SCHEMA8, "restart_required", "current",
                          "index_database_rename", "setup", "1.24.0", "1.24.0"))
        self.assertEqual(stuck["supersedes"], parent)
        self.assertNotIn("work_dir", stuck)
        checkpoint = upgrade_lib.read_upgrade_lock(self.root)
        self.assertEqual(checkpoint["storage_migration_id"], parent["migration_id"])
        (self.root / ".wavefoundry/framework/fixed-release.py").write_text("FIXED = True\n")
        self.assertNotEqual(setup.framework_fingerprint(self.root), stuck["installed_framework_sha256"])
        return current, parent, stuck

    def _setup_run(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with setup.session(self.root, []) as run:
                run.prepare()
                with run.publication():
                    pass
                run.complete()
        return run

    def _receipt_writes(self):
        """Record every receipt-file write: ``_write`` and the verbatim restore."""
        import upgrade_lib as lib
        writes, inside_write = [], []
        real_write, real_replace = migration._write, lib._durable_json_replace
        def recording_write(index, receipt):
            writes.append(("_write", dict(receipt)))
            inside_write.append(True)
            try:
                return real_write(index, receipt)
            finally:
                inside_write.pop()
        def recording_replace(path, data):
            if Path(path).name == migration.RECEIPT and not inside_write:
                writes.append(("restore", json.loads(json.dumps(data))))
            return real_replace(path, data)
        stack = contextlib.ExitStack()
        stack.enter_context(patch.object(migration, "_write", side_effect=recording_write))
        stack.enter_context(patch.object(lib, "_durable_json_replace", side_effect=recording_replace))
        return writes, stack

    def _assert_retired_and_ready(self, current, database_before, identity_before):
        self.assertEqual(current.read_bytes(), database_before)
        self.assertEqual(migration._identity(current), identity_before)
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))
        self.assertFalse(migration.detect(self.index)["migration_required"])
        migration.require_ready(self.index)
        # A repeat setup is an ordinary no-op.
        with setup.session(self.root, []) as repeat:
            self.assertFalse(repeat.requires_index)

    def test_ordinary_setup_restores_the_complete_version_two_parent_verbatim(self):
        current, parent, stuck = self._stuck()
        database_before = current.read_bytes()
        identity_before = migration._identity(current)
        writes, recording = self._receipt_writes()
        with recording:
            run = self._setup_run()
        self.assertFalse(run.requires_index)
        self.assertEqual(writes, [("restore", parent)], "one receipt write: the parent, verbatim")
        # Byte-identical to the embedded parent as the canonical serializer writes it:
        # no field changes, not even ``updated_at``.
        expected = json.dumps(parent, indent=2) + "\n"
        self.assertEqual((self.index / migration.RECEIPT).read_text("utf-8"), expected)
        receipt = migration.read_receipt(self.index)
        self.assertEqual(receipt, parent)
        self.assertEqual((receipt["receipt_version"], receipt["state"]), (2, "complete"))
        self.assertEqual(receipt["supersedes"]["receipt_version"], migration.RECEIPT_VERSION_LEGACY,
                         "the restored parent is the shape runners 1.24 to 1.28 read")
        self._assert_retired_and_ready(current, database_before, identity_before)

    def test_restored_parent_bound_to_old_framework_bytes_passes_setup_on_new_bytes(self):
        current, parent, _ = self._stuck(setup_owned_parent=True)
        self.assertNotEqual(parent["installed_framework_sha256"], setup.framework_fingerprint(self.root))
        database_before = current.read_bytes()
        identity_before = migration._identity(current)
        self._setup_run()
        self.assertEqual(migration.read_receipt(self.index), parent)
        setup.validate_source_binding(self.root, parent)  # complete: returns, never refuses
        self._assert_retired_and_ready(current, database_before, identity_before)

    def test_a_crash_after_binding_the_checkpoint_resumes_and_restores(self):
        # The retirement binds the checkpoint to the parent BEFORE it rewrites the
        # receipt. A crash between the two leaves the stuck record with that checkpoint;
        # the next ordinary setup must pass _inspect and finish the restore.
        current, parent, stuck = self._stuck()
        upgrade_lib.update_upgrade_lock(self.root, storage_migration_id=parent["migration_id"],
                                        setup_completed_parent={
                                            "migration_id": parent["migration_id"],
                                            "receipt_sha256": setup._receipt_fingerprint(parent)})
        self.assertEqual(migration.read_receipt(self.index)["migration_id"], stuck["migration_id"])
        database_before = current.read_bytes()
        identity_before = migration._identity(current)
        self._setup_run()
        self.assertEqual(migration.read_receipt(self.index), parent)
        self._assert_retired_and_ready(current, database_before, identity_before)

    def test_a_version_one_parent_is_closed_in_place(self):
        # The _begin_chained_kind fence case (N6): restoring a version-1 parent would
        # make detect require the fence again, so the record is closed in place.
        current, parent, stuck = self._stuck()
        grandparent = parent["supersedes"]
        stuck["supersedes"] = grandparent
        migration._write(self.index, stuck)
        upgrade_lib.update_upgrade_lock(self.root, storage_migration_id=stuck["migration_id"])
        database_before = current.read_bytes()
        identity_before = migration._identity(current)
        writes, recording = self._receipt_writes()
        with recording:
            run = self._setup_run()
        self.assertFalse(run.requires_index)
        self.assertEqual([label for label, _ in writes], ["_write"], writes)
        receipt = migration.read_receipt(self.index)
        self.assertEqual((receipt["migration_id"], receipt["state"], receipt["disposition"], receipt["reclaimed_bytes"]),
                         (stuck["migration_id"], "complete", "already_current", 0))
        self.assertEqual(receipt["installed_framework_sha256"], setup.framework_fingerprint(self.root))
        self.assertEqual(receipt["supersedes"], grandparent, "the version-1 parent stays verbatim")
        self._assert_retired_and_ready(current, database_before, identity_before)

    def _refuses_unchanged(self, pattern):
        receipt_path = self.index / migration.RECEIPT
        before = receipt_path.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(setup.MigrationRequired, pattern):
                self._setup_run()
        self.assertEqual(receipt_path.read_bytes(), before)
        self.assertNotEqual(migration.read_receipt(self.index)["state"], "complete")

    def _broken_clause_refuses_in_inspect(self, clause):
        import index_paths
        _, _, stuck = self._stuck()
        if clause == "retired_name":
            index_paths.legacy_index_database_path(self.index).write_bytes(b"retired name occupied")
        elif clause == "work_dir_on_disk":
            # Staging began on disk although the record names no work_dir.
            (self.index / (migration.KIND_WORK_PREFIX + stuck["migration_id"])).mkdir()
        else:
            if clause == "work_dir":
                stuck["work_dir"] = migration.KIND_WORK_PREFIX + stuck["migration_id"]
            elif clause == "staged_state":
                stuck["state"] = "staged"
            elif clause == "source_database":
                stuck["source_database"] = "legacy"
            elif clause == "identity":
                stuck["source_sqlite_identity"] = dict(stuck["source_sqlite_identity"], inode=1)
            migration._write(self.index, stuck)
        self.assertFalse(migration.prestaging_noop_shape(self.index, migration.read_receipt(self.index)))
        checkpoint_path = upgrade_lib.upgrade_lock_path(self.root)
        checkpoint_before = checkpoint_path.read_bytes()
        # Refused in session._inspect, before any setup write.
        self._refuses_unchanged("storage_setup_source_changed")
        self.assertEqual(checkpoint_path.read_bytes(), checkpoint_before)

    def test_recorded_work_dir_keeps_the_exact_bytes_binding(self):
        self._broken_clause_refuses_in_inspect("work_dir")

    def test_legacy_source_role_keeps_the_exact_bytes_binding(self):
        self._broken_clause_refuses_in_inspect("source_database")

    def test_occupied_retired_name_keeps_the_exact_bytes_binding(self):
        self._broken_clause_refuses_in_inspect("retired_name")

    def test_mismatched_source_identity_keeps_the_exact_bytes_binding(self):
        self._broken_clause_refuses_in_inspect("identity")

    def test_work_directory_on_disk_keeps_the_exact_bytes_binding(self):
        self._broken_clause_refuses_in_inspect("work_dir_on_disk")

    def test_staged_state_without_work_dir_keeps_the_exact_bytes_binding(self):
        self._broken_clause_refuses_in_inspect("staged_state")

    def test_outside_the_predicate_without_a_checkpoint_refuses_in_the_receipt_binding(self):
        # No checkpoint, so only the receipt's own exact-bytes binding can refuse.
        _, _, stuck = self._stuck()
        stuck["source_database"] = "legacy"
        migration._write(self.index, stuck)
        upgrade_lib.remove_upgrade_lock(self.root)
        receipt_before = (self.index / migration.RECEIPT).read_bytes()
        with self.assertRaisesRegex(setup.MigrationRequired,
                                    "^storage_setup_source_changed: restore the recorded installed framework ") as failure:
            setup.session(self.root, []).__enter__()
        self.assertIn("before rerunning " + setup.setup_command(self.root), str(failure.exception))
        self.assertEqual((self.index / migration.RECEIPT).read_bytes(), receipt_before)
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))

    def test_completed_receipt_without_published_generation_refuses_recovery(self):
        # Restoring a complete record cannot prove the unpublished generation.
        _, parent, _ = self._stuck()
        import upgrade_lib as lib
        lib._durable_json_replace(self.index / migration.RECEIPT, parent)
        checkpoint_path = upgrade_lib.upgrade_lock_path(self.root)
        checkpoint_before = checkpoint_path.read_bytes()
        receipt_before = (self.index / migration.RECEIPT).read_bytes()
        self.assertEqual(upgrade_lib.read_upgrade_lock(self.root)["storage_migration_id"], parent["migration_id"])
        with self.assertRaisesRegex(setup.MigrationRequired, "Publication pending or unproven"):
            setup.session(self.root, []).__enter__()
        self.assertEqual(checkpoint_path.read_bytes(), checkpoint_before)
        self.assertEqual((self.index / migration.RECEIPT).read_bytes(), receipt_before)

    def test_a_deferral_left_after_provisioning_refuses_before_any_receipt_write(self):
        # DEL-F7: provisioning ended without activating the venv, so the probe
        # reports runtime_unavailable through the deferral guard. prepare refuses
        # instead of classifying from it.
        import venv_bootstrap
        _, parent, _ = self._stuck()
        import upgrade_lib as lib
        lib._durable_json_replace(self.index / migration.RECEIPT, parent)
        upgrade_lib.remove_upgrade_lock(self.root)
        receipt_before = (self.index / migration.RECEIPT).read_bytes()
        self.addCleanup(venv_bootstrap.reset_activation_deferral)
        real_schema = migration._database_schema
        deferred = lambda path: "runtime_unavailable" if Path(path).exists() else real_schema(path)
        with patch.object(venv_bootstrap, "_ACTIVATION_DEFERRED", "absent"), \
                patch.object(migration, "_database_schema", side_effect=deferred), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(setup.MigrationRequired, "^storage_setup_runtime_unavailable: "):
                self._setup_run()
        self.assertEqual((self.index / migration.RECEIPT).read_bytes(), receipt_before)
        self.assertIsNone(venv_bootstrap.activation_deferred(), "the deferral never leaks past the test")

    def test_restored_older_database_under_the_current_name_is_not_retired(self):
        current, parent, stuck = self._stuck()
        import sqlite_runtime
        with contextlib.closing(sqlite_runtime.connect(current)) as conn, conn:
            conn.execute("UPDATE meta SET value='7' WHERE key='store_schema_version'")
        # Structurally it is still the pre-staging shape, so _inspect tolerates it
        # read-only; the qualified probe refuses the retirement and prepare_upgrade
        # keeps the exact-bytes binding.
        self.assertTrue(migration.prestaging_noop_shape(self.index, migration.read_receipt(self.index)))
        self.assertIsNone(migration.retire_prestaging_noop(self.root, setup.framework_fingerprint(self.root)))
        self._refuses_unchanged("storage_setup_source_changed")

    def test_tolerance_never_relaxes_validate_source_binding(self):
        _, _, stuck = self._stuck()
        with self.assertRaisesRegex(setup.MigrationRequired, "storage_setup_source_changed"):
            setup.validate_source_binding(self.root, stuck)


# The fresh child for MismatchedVenvSetupTests. It starts WITHOUT site-packages
# (-S), so the native runtime is not importable until the simulated rebuild's
# activation adds it; heavy and home-writing steps are stubbed, reconciliation,
# detect and the venv bootstrap are real.
_MISMATCH_CHILD = r"""
import json, os, sys
from pathlib import Path
scripts, root, real_site = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, scripts)
import setup_wavefoundry, venv_bootstrap, setup_index, memory_records
report = {"ensure_deps": [], "deferral_at_start": None}
def ensure_deps(target):
    report["ensure_deps"].append(str(target))
    report["runtime_imported_before_activation"] = "sqlite_runtime" in sys.modules
    report["deferral_before_rebuild"] = venv_bootstrap.activation_deferred()
    # The rebuild: a venv for THIS interpreter whose site-packages reach the real runtime.
    venv = venv_bootstrap.tool_venv_base()
    (venv / "pyvenv.cfg").write_text("version = %d.%d.0\n" % sys.version_info[:2], encoding="utf-8")
    site = venv_bootstrap._venv_site_packages(venv)
    site.mkdir(parents=True, exist_ok=True)
    (site / "real-runtime.pth").write_text(real_site + "\n", encoding="utf-8")
def deps_only_main(argv):
    ensure_deps(root)
    setup_index._reexec_with_venv_if_needed()
    report["deferral_after_activation"] = venv_bootstrap.activation_deferred()
    return 0
setup_index.ensure_deps = ensure_deps
setup_wavefoundry._load_setup_index = lambda: type("S", (), {"main": staticmethod(deps_only_main)})
setup_wavefoundry._run_uv_tls_step = lambda *_args: (0, None)
venv_bootstrap.ensure_python_resolves = lambda strict=False: "ok"
setup_wavefoundry._provision_lifecycle_policy_if_absent = lambda root: 0
setup_wavefoundry._provision_workflow_defaults_if_absent = lambda root: 0
setup_wavefoundry._run_render_platform_surfaces = lambda root: 0
memory_records.migrate_legacy_memory_pointers = lambda root: None
def dry_run(root):
    report["reached_step_3"] = True
    return 97
setup_wavefoundry._run_mcp_server_dry_run = dry_run
report["rc"] = setup_wavefoundry.main(["--root", str(root)])
print("REPORT " + json.dumps(report))
"""


class MismatchedVenvSetupTests(NativeSetupTests):
    """Change 1zrag AC-1/AC-2: a fresh setup process over a stale venv rebuilds it and
    reclassifies a current store without writing a receipt."""

    test_schema_seven_cutover_verifies_in_child_and_preserves_auxiliary = None
    test_failed_fresh_verification_retains_source_and_checkpoint = None
    test_newer_schema_refuses_preserving_database = None
    test_legacy_receipt_cleanup_advances_its_owned_checkpoint = None
    test_fence_write_interruption_recovers_only_through_bound_parent = None
    test_completed_upgrade_parent_can_resume_interrupted_setup_kind = None
    test_completed_parent_digest_mismatch_refuses_interrupted_handoff = None

    def test_setup_over_a_mismatched_venv_rebuilds_and_writes_no_receipt(self):
        import sysconfig
        current = self.fixture._seed(migration.SCHEMA_VERSION, name=self.fixture.current)
        state = dict(migration.detect(self.index), kind_required=True)
        parent = migration._new_receipt(self.fixture.ctx, self.root, self.index, state)
        parent.update(state="complete", published_sqlite_identity=migration._identity(current))
        migration._write(self.index, parent)
        receipt_path = self.index / migration.RECEIPT
        receipt_before = receipt_path.read_bytes()
        import venv_bootstrap
        venv = self.root.parent / (self.root.name + "-stale-venv")
        self.addCleanup(shutil.rmtree, venv, True)
        # The platform layout from the bootstrap (``Scripts\python.exe`` on Windows).
        with patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(venv)}):
            python = venv_bootstrap.tool_venv_python()
        python.parent.mkdir(parents=True)
        python.write_text("")
        (venv / "pyvenv.cfg").write_text(
            "version = %d.%d.0\n" % (sys.version_info[0], sys.version_info[1] - 1), encoding="utf-8")
        env = dict(os.environ, WAVEFOUNDRY_TOOL_VENV=str(venv))
        env.pop("PYTHONPATH", None)
        child = __import__("subprocess").run(
            [sys.executable, "-B", "-S", "-c", _MISMATCH_CHILD, str(SCRIPTS), str(self.root),
             sysconfig.get_paths()["purelib"]],
            capture_output=True, text=True, env=env, cwd=str(self.root), timeout=300)
        lines = [line for line in child.stdout.splitlines() if line.startswith("REPORT ")]
        self.assertTrue(lines, child.stdout + child.stderr)
        report = json.loads(lines[-1][len("REPORT "):])
        # AC-1: reconciliation passed and Step 2 rebuilt the venv; no exit-2 guard message.
        self.assertNotIn("the tool venv was built for Python", child.stderr)
        self.assertEqual(report["ensure_deps"], [str(self.root)])
        self.assertEqual(report["deferral_before_rebuild"], "version_mismatch")
        self.assertTrue(report.get("reached_step_3"), child.stderr)
        self.assertEqual(report["rc"], 97)
        # AC-2: the native runtime was not imported before activation; afterwards
        # session.prepare reclassified the store with the provisioned runtime.
        self.assertFalse(report["runtime_imported_before_activation"])
        self.assertIsNone(report["deferral_after_activation"])
        self.assertEqual(receipt_path.read_bytes(), receipt_before)
        self.assertIsNone(upgrade_lib.read_upgrade_lock(self.root))


def fail_before_preparation(root, *, seed=True):
    """Use the real setup writer while the bootstrap cannot probe schema."""
    index = root / ".wavefoundry/index"
    parent = dict(receipt_version=2, kind=migration.KIND_SCHEMA8, migration_id="c" * 32,
                  state="complete", root_identity=migration._identity(root), index_dir=str(index),
                  published_sqlite_identity=migration._identity(index / "index.sqlite"))
    if seed:
        migration._write(index, parent)
    probe = migration._database_schema
    with patch.object(migration, "_database_schema",
                      side_effect=lambda path: "runtime_unavailable" if path.exists() else probe(path)):
        with setup.session(root, []):
            pass  # setup returned nonzero before prepare()
    return upgrade_lib.read_upgrade_lock(root)


class CompletedParentTests(unittest.TestCase):
    def setUp(self):
        import setup_ready_fixture
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = setup_ready_fixture.build(self.root)
        self.index = self.root / ".wavefoundry/index"
        self.database = self.index / "index.sqlite"
        self.lock = upgrade_lib.upgrade_lock_path(self.root)
        self.receipt = self.index / migration.RECEIPT
        self.failed = fail_before_preparation(self.root)
        self.assertEqual(self.failed["failed_phase"], "setup_storage")
        self.assertEqual(self.failed["setup_completed_parent"]["receipt_sha256"],
                         setup._receipt_fingerprint(migration.read_receipt(self.index)))
        self.version = self.root / ".wavefoundry/framework/VERSION"
        self.version.write_text("2.0.0")

    def storage(self):
        return (migration._identity(self.database), self.database.read_bytes(), self.receipt.read_bytes())

    def retry(self, *, interrupted=False):
        import setup_readiness
        before = self.storage()
        if interrupted:
            with self.assertRaises(setup_readiness.NoRecordedSetupFailure):
                setup_readiness.setup_recovery_guidance(self.root)
        else:
            guidance = setup_readiness.setup_recovery_guidance(self.root)
            self.assertEqual(guidance.argv[1:], ["setup", "--root", str(self.root)])
        with setup.session(self.root, []) as run:
            self.assertEqual(before, self.storage())
            current = upgrade_lib.read_upgrade_lock(self.root)
            self.assertIsNone(current["failed_phase"])
            self.assertEqual(current["installed_framework_sha256"], setup.framework_fingerprint(self.root))
            run.prepare()
            with run.publication():
                pass
            run.complete()
        self.assertFalse(self.lock.exists())
        self.assertEqual(before, self.storage())

    def test_changed_source(self):
        self.retry()

    def test_same_source(self):
        self.version.unlink()
        self.retry()

    def assert_refused(self, reason):
        import setup_readiness
        before = self.lock.read_bytes(), self.storage()
        with self.assertRaisesRegex(setup.MigrationRequired, reason) as caught:
            with setup.session(self.root, []):
                self.fail("admitted an unproven parent")
        guidance = setup_readiness.setup_recovery_guidance(self.root)
        self.assertIsNone(guidance.argv)
        self.assertIn(reason, guidance.description())
        self.assertNotIn(" setup --root", migration.setup_resume_refusal(self.root, "retain checkpoint"))
        for evidence in setup_readiness.OWNERSHIP_FILES:
            self.assertIn(evidence, str(caught.exception))
            self.assertIn(evidence, guidance.description())
        self.assertEqual(before, (self.lock.read_bytes(), self.storage()))

    def test_checkpoint_proof(self):
        parent = self.failed["setup_completed_parent"]
        for fields, reason in [
                (dict(setup_completed_parent=dict(migration_id=parent["migration_id"])), "digest"),
                (dict(setup_completed_parent=dict(parent, migration_id="d" * 32)), "migration ID"),
                (dict(storage_migration_id="d" * 32), "migration ID"),
                (dict(root_identity=dict(device=1, inode=1)), "repository"),
                (dict(index_dir=str(self.root)), "index mismatch"),
                (dict(failed_phase=None), "Failed setup"),
                (dict(failed_at=False), "Failed setup"),
                (dict(current_phase="setup_index"), "Failed setup"),
                (dict(setup_failure=""), "Failed setup"),
                (dict(installed_framework_sha256="bad"), "Failed setup"),
                (dict(entry_path="upgrade"), "archive"),
                (dict(zip_path="archive.zip"), "archive"),
                (dict(pack_sha256="a" * 64), "archive"),
                (dict(publisher_grant="token"), "publication"),
                (dict(candidate_sha256="a" * 64), "Staging"),
                (dict(work_dir="stage"), "Staging")]:
            with self.subTest(fields=fields):
                self.lock.write_text(json.dumps(dict(self.failed, **fields)))
                self.assert_refused(reason)

    def test_receipt_proof(self):
        parent = migration.read_receipt(self.index)
        for fields, reason in [
                (dict(changed=True), "digest"),
                (dict(index_dir=str(self.root)), "identity_mismatch"),
                (dict(root_identity={}), "identity_mismatch"),
                (dict(state="staged", entry_path="setup",
                      installed_framework_sha256=self.failed["installed_framework_sha256"]), "Restore"),
                (dict(candidate_sha256="a" * 64), "candidate"),
                (dict(work_identity={}), "candidate"),
                (dict(pending_publication=True), "publication"),
                (dict(published_sqlite_identity={}), "database identity")]:
            with self.subTest(fields=fields):
                receipt = dict(parent, **fields)
                self.receipt.write_text(json.dumps(receipt))
                if "changed" not in fields:
                    binding = dict(self.failed["setup_completed_parent"],
                                   receipt_sha256=setup._receipt_fingerprint(receipt))
                    upgrade_lib.update_upgrade_lock(self.root, setup_completed_parent=binding)
                self.assert_refused(reason)

    def test_disk_staging(self):
        for name in (migration.KIND_WORK_PREFIX + "a" * 32, migration.LEGACY_WORK_PREFIX + "b" * 32,
                     "upgrade-index-staging-receipt.json"):
            with self.subTest(name=name):
                stage = self.index / name
                stage.write_bytes(b"retain")
                self.assert_refused("Staging artifacts")
                self.assertEqual(stage.read_bytes(), b"retain")
                stage.unlink()

    def test_publisher_busy(self):
        import review_evidence
        with review_evidence.project_state_publication_lock(self.root):
            self.assert_refused("storage_setup_busy")
        self.retry()

    def test_other_owners_and_unavailable_lock(self):
        import runtime_lock
        import indexer
        with setup.lifecycle_lock.lifecycle_mutation_lock(self.root, strict=True):
            self.assert_refused("storage_setup_busy")
        with runtime_lock.RuntimeFileLock(self.index / indexer.INDEX_BUILD_LOCK_NAME,
                                         offset=indexer.INDEX_BUILD_LOCK_SENTINEL, style="record"):
            self.assert_refused("storage_setup_busy")
        with patch.object(runtime_lock, "probe_runtime_lock", return_value=runtime_lock.RuntimeLockProbe(None)):
            self.assert_refused("storage_setup_busy")

    def test_unreadable_or_missing_proof(self):
        with patch.object(Path, "iterdir", side_effect=PermissionError()):
            self.assert_refused("unreadable")
        self.receipt.write_text("invalid")
        self.assert_refused("storage_receipt_unreadable")
        self.receipt.unlink()
        before = self.lock.read_bytes()
        with self.assertRaisesRegex(setup.MigrationRequired, "receipt missing"):
            with setup.session(self.root, []):
                self.fail("admitted without receipt")
        self.assertEqual(before, self.lock.read_bytes())
        self.assertFalse(self.receipt.exists())

    def test_pending_generation(self):
        import sqlite3
        with contextlib.closing(sqlite3.connect(self.database)) as connection:
            connection.execute("UPDATE build_state SET status='building'")
            connection.commit()
        self.assert_refused("Publication pending")

    @unittest.skipIf(os.name == "nt", "requires unprivileged symlinks")
    def test_linked_checkpoint(self):
        saved = self.lock.with_suffix(".saved")
        self.lock.rename(saved)
        self.lock.symlink_to(saved)
        self.assert_refused("Linked storage")
        self.assertTrue(self.lock.is_symlink())

    def test_publication_lock_lost_after_inspection(self):
        import review_evidence
        before = self.lock.read_bytes(), self.storage()

        @contextlib.contextmanager
        def unavailable(*args, **kwargs):
            raise review_evidence.ProjectPublicationUnavailable("contended")
            yield

        with patch.object(review_evidence, "project_state_publication_lock", unavailable), \
                self.assertRaisesRegex(setup.MigrationRequired, "storage_setup_busy"):
            with setup.session(self.root, []):
                self.fail("admitted while locked")
        self.assertEqual(before, (self.lock.read_bytes(), self.storage()))
        self.retry()

    def test_locked_recheck(self):
        import review_evidence
        acquire = review_evidence.project_state_publication_lock
        original = self.storage()
        stage = self.index / "upgrade-index-staging-receipt.json"
        for change, reason in (({"pid": -1}, "evidence changed"), ({"publisher_grant": "other"}, "publication"),
                               ({}, "Staging artifacts")):
            with self.subTest(change=change):
                self.lock.write_text(json.dumps(self.failed))
                changed = dict(self.failed, **change)

                @contextlib.contextmanager
                def race(*args, **kwargs):
                    with acquire(*args, **kwargs):
                        if change:
                            self.lock.write_text(json.dumps(changed))
                        else:
                            stage.write_bytes(b"other publisher")
                        yield

                with patch.object(review_evidence, "project_state_publication_lock", race), \
                        self.assertRaisesRegex(setup.MigrationRequired, reason):
                    with setup.session(self.root, []):
                        self.fail("stale admission")
                self.assertEqual(upgrade_lib.read_upgrade_lock(self.root), changed)
                self.assertEqual(self.storage(), original)
                if not change:
                    self.assertEqual(stage.read_bytes(), b"other publisher")

    def test_interruption(self):
        replace = upgrade_lib._durable_json_replace
        for after in (False, True):
            with self.subTest(after=after):
                self.lock.write_text(json.dumps(self.failed))
                before = self.storage()

                def interrupt(path, data):
                    self.assertEqual(path, self.lock)
                    if after:
                        replace(path, data)
                    raise KeyboardInterrupt()

                with patch.object(upgrade_lib, "_durable_json_replace", interrupt), self.assertRaises(KeyboardInterrupt):
                    with setup.session(self.root, []):
                        self.fail("missed replacement")
                current = upgrade_lib.read_upgrade_lock(self.root)
                if after:
                    self.assertNotEqual(current["started_at"], self.failed["started_at"])
                    self.assertEqual(current["installed_framework_sha256"], setup.framework_fingerprint(self.root))
                    for key in ("failed_at", "failed_phase", "setup_failure"):
                        self.assertIsNone(current[key])
                else:
                    self.assertEqual(current, self.failed)
                self.assertEqual(self.storage(), before)
                self.retry(interrupted=after)


if __name__ == "__main__":
    unittest.main()
