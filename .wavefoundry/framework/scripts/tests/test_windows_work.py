"""Windows work ownership, handle safety and removal through wave_work."""
from __future__ import annotations

import errno
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import vocabulary_profile as vp  # noqa: E402
import wave_work as work  # noqa: E402
from record_layout_support import waves_dir  # noqa: E402


class WorkFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="wf-win-work-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "repo"
        self.key = "abc12"
        self.wave = waves_dir(self.root) / f"{self.key} example" / vp.RECORD_FILENAME
        self.wave.parent.mkdir(parents=True)
        self.wave.write_text("# Wave Record\n\nStatus: closed\n", encoding="utf-8")
        self.folder = self.root / work.WORK_ROOT / self.key
        self.owner = self.folder / work.OWNER_FILE
        self.payload = self.folder / "scratch"

    def close_cleanup(self, generation):
        return work.cleanup_work(self.root, self.wave, expected_generation=generation)

    def token(self):
        preview = work.explicit_cleanup(self.root, self.key)
        self.assertTrue(preview["apply_possible"], preview)
        self.assertTrue(preview["confirmation"], preview)
        return preview["confirmation"]

    def apply(self, token):
        return work.explicit_cleanup(self.root, self.key, apply=True, confirmation=token)


class BackendSelectionTests(WorkFixture):
    def load(self, backend):
        # Limit the simulated Windows platform to the import and self-check.
        with mock.patch.object(work, "os", wraps=os) as platform_os, \
                mock.patch.dict(sys.modules, windows_work_io=backend):
            platform_os.name = "nt"
            return work._load_windows_io()

    def test_only_a_checked_backend_is_selected(self):
        backend = mock.Mock()
        backend.self_check.return_value = True
        self.assertIs(self.load(backend), backend)
        backend.self_check.assert_called_once_with()
        with mock.patch.object(work, "_SAFE_DELETE", False), \
                mock.patch.object(work, "_WINDOWS_IO", backend):
            self.assertTrue(work.can_remove_work())

    def test_missing_module_and_failed_check_preserve_work(self):
        if work.can_remove_work():
            generation = work.ensure_work(self.root, self.wave)["generation"]
            token = self.token()
        else:
            self.folder.mkdir(parents=True)
            generation, token = "a" * 32, "previous-preview"
        original_owner = self.owner.read_bytes() if self.owner.exists() else None
        self.payload.write_bytes(b"keep")
        unchecked = mock.Mock()
        unchecked.self_check.return_value = False
        for cause, module in (("import", None), ("self-check", unchecked)):
            with self.subTest(cause=cause):
                backend = self.load(module)
                self.assertIsNone(backend)
                with mock.patch.object(work, "_SAFE_DELETE", False), \
                        mock.patch.object(work, "_WINDOWS_IO", backend):
                    self.assertFalse(work.can_remove_work())
                    closed = self.close_cleanup(generation)
                    preview = work.explicit_cleanup(self.root, self.key)
                    applied = self.apply(token)
                self.assertEqual(closed["outcome"], "preserved", closed)
                self.assertIn("safe_work_io_unsupported", closed["notice"])
                self.assertFalse(preview["apply_possible"])
                self.assertIsNone(preview["confirmation"])
                self.assertIn("safe_work_io_unsupported", preview["apply_blockers"])
                self.assertEqual(applied["outcome"], "refused", applied)
                self.assertEqual(applied["reason"], "safe_work_io_unsupported")
                self.assertEqual(self.payload.read_bytes(), b"keep")
                if original_owner is not None:
                    self.assertEqual(self.owner.read_bytes(), original_owner)
        unchecked.self_check.assert_called_once_with()

    @unittest.skipUnless(work.can_remove_work(), "requires a removal backend")
    def test_explicit_partial_failure_keeps_errno_and_winerror(self):
        self.folder.mkdir(parents=True)
        self.payload.touch()
        token = self.token()

        def fail_final_removal(stage):
            if stage == "rmdir":
                error = PermissionError(errno.EACCES, "sharing violation")
                error.winerror = 32
                raise error

        with mock.patch.object(work, "_checkpoint", fail_final_removal):
            result = self.apply(token)
        self.assertEqual(result["outcome"], "partially_removed", result)
        self.assertEqual(result["removed_entries"], 1)
        self.assertEqual(result["failed_entry"], ".")
        self.assertEqual(result["failed_operation"], "rmdir")
        self.assertEqual(result["failed_errno"], "EACCES")
        self.assertEqual(result["failed_winerror"], 32)
        self.assertFalse(self.payload.exists())
        self.assertTrue(self.folder.is_dir())


def junction(link, target):
    subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
                   check=True, capture_output=True)


@unittest.skipUnless(os.name == "nt", "requires native Windows handles")
class WindowsWorkTests(WorkFixture):
    def setUp(self):
        super().setUp()
        self.assertFalse(work._SAFE_DELETE)
        self.assertIsNotNone(work._WINDOWS_IO)
        created = work.ensure_work(self.root, self.wave)
        self.assertTrue(created["available"], created)
        self.generation = created["generation"]
        self.payload.write_bytes(b"scratch")
        self.outside = self.base / "outside"
        self.outside.mkdir()
        self.sentinel = self.outside / "keep"
        self.sentinel.write_bytes(b"external")

    def assert_removed(self, result):
        self.assertEqual(result["outcome"], "removed", result)
        self.assertFalse(os.path.lexists(self.folder))

    def test_warning_precedes_registered_close(self):
        from server_tools_support import close_container
        from test_wave_work_lifecycle import WaveWorkLifecycleTests
        case = WaveWorkLifecycleTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        wid, _, cid = case.wave()
        scratch = case.scratch(wid)
        case.finish(wid, cid)
        preview = close_container(case.call, case.root, wid, mode="dry_run")
        self.assertEqual(preview["status"], "dry_run", preview)
        self.assertEqual(len(case.removal(preview)), 1)
        self.assertTrue(scratch.exists())
        closed = case.ok(close_container(case.call, case.root, wid, mode="create"))
        self.assertEqual(closed["work_cleanup"]["outcome"], "removed")
        self.assertFalse(case.work(wid).exists())

    def test_preview_limit_and_complete_multi_page_deletion(self):
        nested = self.folder / "many"
        nested.mkdir()
        expected = {f"entry-{i:04d}" for i in range(610)}
        for name in expected:
            (nested / name).touch()
        with work._WINDOWS_IO.root_handle(nested) as folder:
            self.assertEqual(len(folder.names(limit=1)), 1)
            self.assertCountEqual(folder.names(), expected)
        preview = work.work_folder_contents(self.root, self.key, entry_limit=3)
        self.assertFalse(preview["complete"])
        self.assertEqual(preview["reason"], "entry_limit")
        self.assert_removed(self.close_cleanup(self.generation))

    def test_junction_open_returns_link_identity(self):
        io = work._WINDOWS_IO
        junction(self.folder / "external", self.outside)
        with io.root_handle(self.folder) as parent:
            with io.child(parent, "external") as link:
                self.assertTrue(link.reparse)
                with self.assertRaises(OSError):
                    link.names()

    def test_persisted_volume_and_file_identity_required(self):
        import json
        original = json.loads(self.owner.read_bytes())
        for field in ("repository_directory", "directory"):
            for index in (0, 1):
                with self.subTest(field=field, index=index):
                    updated = dict(original)
                    updated[field] = list(original[field])
                    updated[field][index] += 1
                    self.owner.write_text(json.dumps(updated), encoding="utf-8")
                    self.assertEqual(self.close_cleanup(self.generation)["outcome"], "preserved")
                    self.assertTrue(self.payload.exists())

    def test_nested_junction_and_directory_symlink_leave_target_intact(self):
        nested = self.folder / "nested"
        nested.mkdir()
        junction(nested / "junction", self.outside)
        (nested / "symlink").symlink_to(self.outside, target_is_directory=True)
        self.assert_removed(self.close_cleanup(self.generation))
        self.assertEqual(self.sentinel.read_bytes(), b"external")

    def test_reopen_rotates_generation_and_rejects_old_close(self):
        reopened = work.ensure_work(self.root, self.wave, reopen=True)
        current = reopened["generation"]
        self.assertNotEqual(current, self.generation)
        for stale in (None, self.generation):
            result = self.close_cleanup(stale)
            self.assertEqual(result["outcome"], "preserved", result)
            self.assertEqual(self.payload.read_bytes(), b"scratch")
        self.assertEqual(work.describe_work(self.root, self.wave)["generation"], current)
        self.assert_removed(self.close_cleanup(current))

    def test_wrong_and_stale_tokens_then_confirm_missing_owner(self):
        token = self.token()
        changed = self.owner.read_bytes() + b" "
        self.owner.write_bytes(changed)
        for invalid in ("wrong", token):
            result = self.apply(invalid)
            self.assertEqual(result["outcome"], "refused", result)
            self.assertEqual(result["reason"], "preview_stale")
            self.assertEqual(self.payload.read_bytes(), b"scratch")
            self.assertEqual(self.owner.read_bytes(), changed)
        self.owner.unlink()
        self.assertEqual(self.close_cleanup(self.generation)["outcome"], "preserved")
        self.assertEqual(self.payload.read_bytes(), b"scratch")
        self.assert_removed(self.apply(self.token()))

    def test_live_state_at_checkpoint_blocks_explicit_cleanup(self):
        token = self.token()
        def reopen(stage):
            if stage == "explicit_cleanup":
                self.wave.write_text("Status: active\n", encoding="utf-8")
        with mock.patch.object(work, "_checkpoint", reopen):
            self.assertEqual(self.apply(token)["outcome"], "refused")
        self.assertEqual(self.payload.read_bytes(), b"scratch")

    def test_absent_record_becoming_active_stops_after_first_removal(self):
        self.wave.unlink()
        self.wave.parent.rmdir()
        self.assertEqual(work.classify_work_keys(self.root, [self.key])[self.key]["state"],
                         "not_found_in_checkout")
        token = self.token()
        first = self.folder / "a-first"
        first.write_bytes(b"first")
        done = work._Progress.done

        def publish(progress):
            done(progress)
            if progress.removed == 1:
                self.wave.parent.mkdir()
                self.wave.write_text("Status: implementing\n", encoding="utf-8")

        with mock.patch.object(work._Progress, "done", publish):
            result = self.apply(token)
        self.assertEqual(result["outcome"], "partially_removed", result)
        self.assertEqual(result["removed_entries"], 1)
        self.assertFalse(first.exists())
        self.assertEqual(self.payload.read_bytes(), b"scratch")
        self.assertTrue(self.owner.exists())

    def test_reopened_record_stops_final_directory_removal(self):
        token = self.token()

        def reopen(stage):
            if stage == "rmdir":
                self.wave.write_text("Status: active\n", encoding="utf-8")

        with mock.patch.object(work, "_checkpoint", reopen):
            result = self.apply(token)
        self.assertEqual(result["outcome"], "partially_removed", result)
        self.assertEqual(result["failed_entry"], ".")
        self.assertTrue(self.folder.exists())

    def test_share_delete_reader_cannot_leave_a_pending_deletion(self):
        import _winapi
        handle = _winapi.CreateFile(str(self.payload), 0x80000000, 7, 0, 3, 0, 0)
        try:
            result = self.close_cleanup(self.generation)
            self.assertEqual(result["outcome"], "preserved", result)
            self.assertEqual(result["removed_entries"], 0)
            self.assertEqual(result["failed_winerror"], 32)
        finally:
            _winapi.CloseHandle(handle)
        self.assertTrue(self.payload.exists())

    def test_locked_owner_reports_windows_error(self):
        with self.owner.open("rb"):
            result = self.close_cleanup(self.generation)
        self.assertEqual(result["outcome"], "preserved", result)
        self.assertEqual(result["failed_entry"], ".owner.json")
        self.assertEqual(result["failed_winerror"], 32)
        self.assertTrue(self.payload.exists())

    def test_owner_appearing_after_confirmation_stops_explicit_cleanup(self):
        self.owner.unlink()
        token = self.token()

        def add_owner(stage):
            if stage == "explicit_cleanup":
                self.owner.write_bytes(b"new owner")

        with mock.patch.object(work, "_checkpoint", add_owner):
            result = self.apply(token)
        self.assertEqual(result["outcome"], "refused", result)
        self.assertEqual(self.owner.read_bytes(), b"new owner")
        self.assertEqual(self.payload.read_bytes(), b"scratch")

    def test_owner_symlink_to_valid_bytes_is_never_authority(self):
        target = self.outside / "owner"
        original = self.owner.read_bytes()
        self.owner.rename(target)
        self.owner.symlink_to(target)
        self.assertFalse(work.describe_work(self.root, self.wave)["available"])
        self.assertEqual(self.close_cleanup(self.generation)["outcome"], "preserved")
        preview = work.explicit_cleanup(self.root, self.key)
        self.assertFalse(preview["apply_possible"], preview)
        self.assertIsNone(preview["confirmation"])
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(self.payload.read_bytes(), b"scratch")

    def test_junction_in_place_of_work_root_is_refused(self):
        parent = self.folder.parent
        moved = self.outside / "work"
        parent.rename(moved)
        junction(parent, moved)
        self.assertFalse(work.describe_work(self.root, self.wave)["available"])
        self.assertEqual(self.close_cleanup(self.generation)["outcome"], "preserved")
        self.assertEqual(self.apply("wrong")["outcome"], "refused")
        self.assertEqual((moved / self.key / self.payload.name).read_bytes(), b"scratch")

    def check_pins(self, stage, cleanup):
        attempted = []
        replacement = self.base / "new-owner"
        replacement.write_bytes(b"replacement")

        def attempt_mutations(current):
            if current != stage:
                return
            attempted.append(current)
            for path in (self.folder.parent, self.folder):
                try:
                    path.rename(self.base / "moved")
                except OSError as exc:
                    self.assertIn(exc.winerror, (5, 32))
                else:
                    junction(path, self.outside)
                    self.fail(f"unpinned directory at {stage}: {path}")
            with self.assertRaises(PermissionError):
                replacement.replace(self.owner)
            with self.assertRaises(PermissionError):
                self.owner.write_bytes(b"changed")

        with mock.patch.object(work, "_checkpoint", attempt_mutations):
            result = cleanup()
        self.assertEqual(attempted, [stage])
        self.assertEqual(self.sentinel.read_bytes(), b"external")
        self.assert_removed(result)

    def test_close_pins_parents_and_owner(self):
        self.check_pins("cleanup", lambda: self.close_cleanup(self.generation))

    def test_explicit_cleanup_pins_parents_and_owner(self):
        token = self.token()
        self.check_pins("explicit_cleanup", lambda: self.apply(token))

    def test_explicit_owner_stays_pinned_until_last_unlink(self):
        token = self.token()
        self.check_pins("unlink_owner", lambda: self.apply(token))

    def test_late_child_forces_partial_close_and_owner_restoration(self):
        late = self.folder / "late"

        def create_child(stage):
            if stage == "rmdir":
                late.write_bytes(b"late")

        with mock.patch.object(work, "_checkpoint", create_child):
            result = self.close_cleanup(self.generation)
        self.assertEqual(result["outcome"], "partially_removed", result)
        self.assertEqual(result["removed_entries"], 1)
        self.assertEqual(result["failed_entry"], ".")
        self.assertEqual(result["failed_operation"], "rmdir")
        self.assertEqual(result["failed_winerror"], 145)  # ERROR_DIR_NOT_EMPTY
        self.assertFalse(self.payload.exists())
        self.assertEqual(late.read_bytes(), b"late")
        self.assertEqual(work.describe_work(self.root, self.wave)["generation"], self.generation)
        self.assert_removed(self.close_cleanup(self.generation))

    def test_file_open_in_another_process_reports_sharing_violation(self):
        holder = (
            "import sys\n"
            "with open(sys.argv[1], 'rb'):\n"
            "    print('ready', flush=True)\n"
            "    sys.stdin.read()\n"
        )
        with subprocess.Popen([sys.executable, "-I", "-c", holder, str(self.payload)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            self.assertEqual(child.stdout.readline().strip(), b"ready")
            result = self.close_cleanup(self.generation)
        self.assertEqual(result["outcome"], "preserved", result)
        self.assertEqual(result["removed_entries"], 0)
        self.assertEqual(result["failed_entry"], self.payload.name)
        self.assertIn(result["failed_operation"], ("open", "unlink"))
        self.assertTrue(result["failed_errno"])
        self.assertEqual(result["failed_winerror"], 32)  # ERROR_SHARING_VIOLATION
        self.assertEqual(self.payload.read_bytes(), b"scratch")
        self.assert_removed(self.close_cleanup(self.generation))
