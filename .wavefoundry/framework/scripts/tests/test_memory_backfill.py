from __future__ import annotations

import json
import io
import contextlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from framework_files import source_path  # wf_server-aware source locations (wave 1yzd0)

import memory_backfill
import memory_cli
import memory_records
import index_state_store
import server_impl
import setup_wavefoundry
import vocabulary_profile

if str(SCRIPTS / "tests") not in sys.path:
    sys.path.insert(0, str(SCRIPTS / "tests"))
from record_layout_support import localize_record_text, waves_dir  # noqa: E402

_RECORD = vocabulary_profile.RECORD_FILENAME


# Wave 1z8ox (change 1z8ow): timed git and probe calls now go through
# run_with_tree_kill; route it back through isolated_run so a "must not run"
# guard on subprocess.run still catches a routed site.
_TREE_KILL_SHIM = None


def setUpModule():
    global _TREE_KILL_SHIM
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from tree_kill_support import ModuleShim

    _TREE_KILL_SHIM = ModuleShim()
    _TREE_KILL_SHIM.start()


def tearDownModule():
    if _TREE_KILL_SHIM is not None:
        _TREE_KILL_SHIM.stop()


def _reset_activation_deferral():
    """Change 1zrag AC-15: in-process ``setup_wavefoundry.main`` records a process-global
    activation deferral; clear it on the bootstrap setup uses and the one in sys.modules."""
    setup_wavefoundry.venv_bootstrap.reset_activation_deferral()
    loaded = sys.modules.get("venv_bootstrap")
    if loaded is not None and hasattr(loaded, "reset_activation_deferral"):
        loaded.reset_activation_deferral()


class HistoricalMemoryBackfillTests(unittest.TestCase):
    def setUp(self):
        _reset_activation_deferral()
        self.addCleanup(_reset_activation_deferral)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        waves_dir(self.root).mkdir(parents=True)
        (self.root / "foo.py").write_text("VALUE = 1\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _wave(
        self,
        name: str,
        *,
        status: str = "closed",
        decision: bool = True,
        change_id: str = "1abc-enh historical-decision",
    ) -> Path:
        wave = waves_dir(self.root) / name
        wave.mkdir()
        wave.joinpath(_RECORD).write_text(
            localize_record_text(
                "# Wave\n\n"
                f"Status: {status}\n\n"
                f"Change ID: `{change_id}`\n"
            ),
            encoding="utf-8",
        )
        if decision:
            wave.joinpath(f"{change_id}.md").write_text(
                "# Change\n\n## Decision Log\n\n"
                "| Date | Decision | Reason | Alternatives |\n"
                "| --- | --- | --- | --- |\n"
                "| 2026-01-01 | Keep `foo.py` local | Avoid remote authority | none |\n",
                encoding="utf-8",
            )
        return wave

    def _add_decisions(self, wave: Path, count: int, *, prefix: str = "1b") -> None:
        wave_md = wave / _RECORD
        admitted: list[str] = []
        for index in range(count):
            change_id = f"{prefix}{index:03d}-enh decision-{index}"
            admitted.append(localize_record_text(f"Change ID: `{change_id}`"))
            wave.joinpath(f"{change_id}.md").write_text(
                "# Change\n\n## Decision Log\n\n"
                "| Date | Decision | Reason | Alternatives |\n"
                "| --- | --- | --- | --- |\n"
                f"| 2026-01-01 | Keep `foo.py` local for case {index} | "
                f"Durable reason {index} | none |\n",
                encoding="utf-8",
            )
        wave_md.write_text(
            wave_md.read_text(encoding="utf-8")
            + "\n"
            + "\n".join(admitted)
            + "\n",
            encoding="utf-8",
        )

    def _review_batch(self):
        result = server_impl.memory_backfill_response(self.root, mode="create")
        self.assertEqual(result["status"], "ok", result)
        return result

    def _review_drafts(self, count=1):
        refresh = mock.patch.object(server_impl, "_trigger_background_index_refresh_for_paths")
        refresh.start()
        self.addCleanup(refresh.stop)
        wave = self._wave("1aaa closed", decision=count == 1)
        if count > 1:
            self._add_decisions(wave, count)
        data = self._review_batch()["data"]
        self.assertEqual(data["candidates_pending"], count)
        return data["validation_worklist"]

    def _reject_draft(self, item):
        rejected = server_impl.memory_validate_response(
            self.root, item["memory_id"], "reject", "Decision duplicated.",
            "Duplicate material in foo.py.", True, True, "duplicates",
        )
        self.assertEqual(rejected["status"], "ok", rejected)

    def _purge_draft(self, item):
        self._reject_draft(item)
        result = server_impl.memory_purge_response(self.root, item["memory_id"], True, True)
        self.assertEqual(result["status"], "ok", result)

    def test_review_reporting_purge_completes_before_any_intervening_summary(self):
        first, = self._review_drafts()
        self._purge_draft(first)
        for _ in range(2):
            response = self._review_batch()
            data = response["data"]
            self.assertEqual(data["candidates_pending"], 0)
            self.assertEqual(data["validation_worklist"], [])
            self.assertEqual(data["rejected"], 0)
            self.assertEqual(data["state"], "indexed")
            self.assertNotIn("Review memories", response["usage"])
            memory_backfill.begin_lifecycle_inventory(self.root)
            report = memory_backfill.historical_memory_report(self.root, entry_path="setup")
            self.assertEqual(report["candidates_awaiting_validation"], 0)
            self.assertNotIn("Review memories", report["next_step"])

    def test_review_reporting_reused_id_contributes_one_verdict(self):
        first, = self._review_drafts()
        self._purge_draft(first)
        self._review_batch()
        self._wave("1aab later", change_id="1abd-enh another-decision")
        # Force ID reuse even if the date rolls over between the two drafts.
        records = server_impl._load_script("memory_records")
        with mock.patch.object(records, "mint_memory_id", return_value=first["memory_id"]) as mint:
            second = self._review_batch()["data"]
            mint.assert_called_once()
        self.assertEqual(second["state"], "awaiting_validation")
        self.assertEqual(second["candidates_drafted"], 2)
        self.assertEqual(second["candidates_pending"], 1)
        item, = second["validation_worklist"]
        self.assertEqual(item["memory_id"], first["memory_id"])
        self.assertNotEqual(item["source_event"], first["source_event"])
        promoted = server_impl.memory_validate_response(
            self.root, item["memory_id"], "promote", "Reuse the local decision.",
            "The new decision still matches foo.py.", True, True, "none",
        )
        self.assertEqual(promoted["status"], "ok", promoted)
        final = self._review_batch()["data"]
        self.assertEqual((final["promoted"], final["state"]), (1, "indexed"))
        # Losing the old marker must never attribute the new verdict to the old source.
        (self.root / memory_records.MEMORY_PURGE_DISPOSITIONS).unlink()
        lost = self._review_batch()
        self.assertEqual(lost["data"]["promoted"], 1)
        self.assertEqual(lost["data"]["validation_worklist"], [{**first, "state": "missing"}])
        self.assertEqual(lost["data"]["state"], "awaiting_validation")
        self.assertNotIn("memory_validate", lost["next_tools"])

    def test_review_reporting_lost_purged_and_live_before_paging(self):
        purged, lost, live = self._review_drafts(3)
        self._purge_draft(purged)
        folder = self.root / memory_records.MEMORY_DIR
        (folder / (lost["memory_id"] + ".md")).unlink()
        response = self._review_batch()
        data = response["data"]
        self.assertEqual(data["candidates_pending"], 2)
        self.assertEqual(data["candidates_drafted"], 3)
        self.assertEqual(data["validation_worklist"], [{**lost, "state": "missing"}, live])
        self.assertIn("memory_validate", response["next_tools"])
        self.assertIn("missing", response["usage"])
        page = memory_backfill.validation_worklist(self.root, data["run_id"], limit=1)
        self.assertEqual(page["validation_worklist"], [{**lost, "state": "missing"}])
        self.assertEqual(page["validation_worklist_remaining"], 1)
        self._purge_draft(live)
        for _ in range(2):
            result = self._review_batch()
            self.assertNotIn("memory_validate", result["next_tools"])
            self.assertIn("missing", result["usage"])
            memory_backfill.begin_lifecycle_inventory(self.root)
            report = memory_backfill.historical_memory_report(self.root, entry_path="upgrade")
            self.assertEqual(report["candidates_awaiting_validation"], 1)
            self.assertIn("missing", report["next_step"])
            self.assertEqual(memory_backfill.project_historical_memory_report(report), report)

    def test_review_reporting_marker_never_hides_matching_body(self):
        live, = self._review_drafts()
        memory_records.record_purged_source_event(self.root, live["source_event"])
        data = self._review_batch()["data"]
        self.assertEqual(data["candidates_pending"], 1)
        self.assertEqual(data["validation_worklist"], [live])
        self._reject_draft(live)
        memory_records.archive_memory_record(
            self.root, live["memory_id"], reason="Keep rejection history.", eligibility_confirmed=True,
        )
        archived = self._review_batch()["data"]
        self.assertEqual((archived["rejected"], archived["candidates_pending"]), (1, 0))
        path = self.root / memory_records.MEMORY_ARCHIVE_DIR / (live["memory_id"] + ".md")
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace(f"Source event: `{live['source_event']}`\n", ""), encoding="utf-8")
        self.assertIsNone(memory_records.parse_memory_record(path)["source_event"])
        self.assertEqual(self._review_batch()["data"]["rejected"], 1)

    def test_review_reporting_once_per_read_preserves_history(self):
        items = self._review_drafts(3)
        for item in items:
            self._purge_draft(item)
        run = memory_backfill.ensure_run(self.root)
        path = self.root / memory_records.MEMORY_PURGE_DISPOSITIONS
        before = path.read_bytes()
        loader = memory_records.load_purged_source_event_digests
        for reader in (memory_backfill.run_summary, memory_backfill.validation_worklist):
            with mock.patch.object(memory_records, loader.__name__, wraps=loader) as read:
                reader(self.root, run)
                read.assert_called_once_with(self.root)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(memory_backfill.run_summary(self.root, run)["candidates_drafted"], 3)

    def test_review_reporting_unavailable_is_never_empty(self):
        self._review_drafts()
        path = self.root / memory_records.MEMORY_PURGE_DISPOSITIONS
        for case in ("malformed", "directory"):
            with self.subTest(case=case):
                if case == "malformed":
                    path.write_text("{", encoding="utf-8")
                else:
                    path.unlink()
                    path.mkdir()
                manual = server_impl.memory_backfill_response(self.root, mode="create")
                self.assertEqual(manual["status"], "error")
                self.assertEqual(manual["diagnostics"][0]["code"], "memory_backfill_state_unavailable")
                self.assertNotIn("candidates_pending", manual["data"])
                for entry in ("setup", "upgrade"):
                    memory_backfill.begin_lifecycle_inventory(self.root)
                    report = memory_backfill.historical_memory_report(self.root, entry_path=entry)
                    self.assertEqual(report["status"], "unavailable")
                    self.assertNotIn("candidates_awaiting_validation", report)
                    self.assertNotIn("Review memories", report["next_step"])
                    self.assertNotIn(str(self.root), str(report))
                    self.assertEqual(memory_backfill.project_historical_memory_report(report), report)

    def test_review_reporting_reminders_follow_inventory_and_can_repeat(self):
        self._wave("1aaa closed")
        inventory = memory_backfill.historical_memory_report(self.root, entry_path="setup")
        self.assertIn("closed waves", inventory["next_step"])
        self.assertNotIn("memory_validate", inventory["next_step"])
        draft = self._review_batch()
        self.assertIn("memory_validate", draft["next_tools"])
        for _ in range(2):
            memory_backfill.begin_lifecycle_inventory(self.root)
            report = memory_backfill.historical_memory_report(self.root, entry_path="upgrade")
            self.assertEqual(report["candidates_awaiting_validation"], 1)
            self.assertIn("Review memories", report["next_step"])
            self.assertEqual(memory_backfill.project_historical_memory_report(report), report)
        project = memory_backfill.project_historical_memory_report
        old = dict(report, candidates_awaiting_validation=0, next_step="Run Review memories")
        self.assertNotIn("Review memories", project(old)["next_step"])
        for bad in (dict(old, status="unavailable"), dict(old, missing_records=1), {}):
            result = project(bad)
            self.assertEqual(result["status"], "unavailable")
            self.assertNotIn("Review memories", result["next_step"])

    def test_inventory_is_git_independent_and_closed_only(self):
        self._wave("1aaa closed")
        self._wave("1aab active", status="implementing")
        with mock.patch("subprocess.run", side_effect=AssertionError("git must not run")):
            inventory = memory_backfill.inventory_closed_waves(self.root)
        self.assertEqual([row["wave_id"] for row in inventory], ["1aaa closed"])

    def test_inventory_and_resolver_ignore_symlinked_wave_directories(self):
        with tempfile.TemporaryDirectory() as outside_tmp:
            outside = Path(outside_tmp) / "1zzz outside"
            outside.mkdir()
            outside.joinpath(_RECORD).write_text(
                "# Outside\n\nStatus: closed\n", encoding="utf-8"
            )
            link = waves_dir(self.root) / "1zzz outside"
            try:
                link.symlink_to(outside, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"directory symlinks unavailable: {exc}")
            self.assertEqual(memory_backfill.inventory_closed_waves(self.root), ())
            supply = server_impl._load_script("memory_supply")
            self.assertEqual(
                supply.resolve_wave_dir(self.root, "1zzz"),
                (None, "wave_not_found"),
            )

    def test_inventory_rejects_symlinked_waves_parent(self):
        with tempfile.TemporaryDirectory() as outside_tmp:
            outside = Path(outside_tmp)
            wave = outside / "1zzz external"
            wave.mkdir()
            wave.joinpath(_RECORD).write_text(
                "# Outside\n\nStatus: closed\n", encoding="utf-8"
            )
            waves_root = waves_dir(self.root)
            waves_root.rmdir()
            try:
                waves_root.symlink_to(outside, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"directory symlinks unavailable: {exc}")
            with self.assertRaises(OSError):
                memory_backfill.inventory_closed_waves(self.root)
            response = server_impl.memory_backfill_response(
                self.root, mode="create", entry_path="upgrade"
            )
            self.assertEqual(response["status"], "error")
            self.assertEqual(
                response["diagnostics"][0]["code"],
                "historical_memory_inventory_failed",
            )

    def test_inventory_rejects_symlinked_wave_sources_inside_real_directory(self):
        wave = waves_dir(self.root) / "1zzz outside-source"
        wave.mkdir()
        outside = self.root.parent / f"{self.root.name}-outside-wave.md"
        outside.write_text("# Outside\n\nStatus: closed\n", encoding="utf-8")
        try:
            wave.joinpath(_RECORD).symlink_to(outside)
        except OSError as exc:
            self.skipTest(f"file symlinks unavailable: {exc}")
        try:
            inventory = memory_backfill.inventory_closed_waves(self.root)
            self.assertEqual(len(inventory), 1)
            self.assertEqual(inventory[0]["status"], "unsupported")
            response = server_impl.memory_backfill_response(
                self.root, mode="create", entry_path="upgrade"
            )
            self.assertEqual(response["data"]["waves_unsupported"], 1)
            self.assertEqual(memory_records.load_memory_records(self.root), [])
        finally:
            outside.unlink(missing_ok=True)

    def test_public_backfill_rejects_unbounded_or_unknown_entry_path(self):
        response = server_impl.memory_backfill_response(
            self.root,
            mode="create",
            entry_path="x" * 70000,
        )
        self.assertEqual(response["status"], "error")
        self.assertEqual(
            response["data"]["valid_entry_paths"],
            ["manual", "setup", "upgrade"],
        )
        self.assertLess(len(json.dumps(response)), 2048)

    def test_public_create_inventories_history_once(self):
        self._wave("1aaa closed")
        original = memory_backfill.inventory_closed_waves
        original_loader = server_impl._load_script
        with mock.patch.object(
            memory_backfill,
            "inventory_closed_waves",
            wraps=original,
        ) as inventory, mock.patch.object(
            server_impl,
            "_load_script",
            side_effect=lambda name: (
                memory_backfill
                if name == "memory_backfill"
                else original_loader(name)
            ),
        ):
            response = server_impl.memory_backfill_response(
                self.root, mode="create", entry_path="manual"
            )
        self.assertEqual(response["status"], "ok")
        self.assertEqual(inventory.call_count, 1)

    def test_concurrent_first_run_creation_is_atomic_across_processes(self):
        barrier = self.root / "release-workers"
        child = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import memory_backfill
root = Path(sys.argv[2])
barrier = Path(sys.argv[3])
deadline = time.monotonic() + 15
while not barrier.exists():
    if time.monotonic() >= deadline:
        raise SystemExit("barrier timeout")
    time.sleep(0.005)
print(memory_backfill.ensure_run(root, "setup"), flush=True)
"""
        workers = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    child,
                    str(SCRIPTS),
                    str(self.root),
                    str(barrier),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for _ in range(16)
        ]
        barrier.write_text("go\n", encoding="utf-8")
        run_ids: list[str] = []
        for worker in workers:
            stdout, stderr = worker.communicate(timeout=30)
            self.assertEqual(worker.returncode, 0, stderr)
            run_ids.append(stdout.strip())
        self.assertEqual(len(set(run_ids)), 1, run_ids)

    def test_sqlite_authority_rejects_symlink_target_outside_root(self):
        index = self.root / ".wavefoundry" / "index"
        index.mkdir(parents=True)
        outside = self.root.parent / f"{self.root.name}-outside.sqlite"
        outside.write_bytes(b"")
        try:
            index.joinpath("memory-state.sqlite").symlink_to(outside)
        except OSError as exc:
            outside.unlink(missing_ok=True)
            self.skipTest(f"file symlinks unavailable: {exc}")
        try:
            with self.assertRaises(OSError):
                memory_backfill.ensure_run(self.root, "manual")
            self.assertEqual(outside.stat().st_size, 0)
        finally:
            outside.unlink(missing_ok=True)

    def test_random_claim_replaces_crashed_owner_under_next_os_lock(self):
        self._wave("1aaa closed")
        run_id = memory_backfill.ensure_run(self.root, "manual")
        memory_backfill.sync_inventory(self.root, run_id)
        first = memory_backfill.claim_next(self.root, run_id)
        second = memory_backfill.claim_next(self.root, run_id)
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertEqual(first["wave_id"], second["wave_id"])
        self.assertNotEqual(first["claim_token"], second["claim_token"])
        with self.assertRaises(RuntimeError):
            memory_backfill.complete_claim(
                self.root,
                run_id,
                first["wave_id"],
                first["claim_token"],
                outcome="no_source",
                candidate_count=0,
                exhausted=True,
            )

    def test_real_child_death_releases_lock_and_claim_is_recovered(self):
        self._wave("1aaa closed")
        barrier = self.root / "start-child"
        child = r"""
import os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import memory_backfill
from review_evidence import project_state_publication_lock
root = Path(sys.argv[2])
barrier = Path(sys.argv[3])
while not barrier.exists():
    time.sleep(0.01)
with project_state_publication_lock(root):
    run_id = memory_backfill.ensure_run(root, "upgrade")
    memory_backfill.sync_inventory(root, run_id)
    claim = memory_backfill.claim_next(root, run_id)
    if claim is None:
        raise SystemExit(3)
    os._exit(19)
"""
        proc = subprocess.Popen(
            [
                sys.executable,
                "-B",
                "-c",
                child,
                str(SCRIPTS),
                str(self.root),
                str(barrier),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        barrier.write_text("go\n", encoding="utf-8")
        stdout, stderr = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 19, (stdout, stderr))

        recovered = server_impl.memory_backfill_response(
            self.root, mode="create", entry_path="upgrade"
        )
        self.assertEqual(recovered["status"], "ok", recovered)
        self.assertEqual(recovered["data"]["failures"], 0)
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 1)

    def test_two_real_processes_serialize_without_duplicate_candidates(self):
        self._wave("1aaa closed")
        barrier = self.root / "start-two"
        child = r"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import server_impl
root = Path(sys.argv[2])
barrier = Path(sys.argv[3])
while not barrier.exists():
    time.sleep(0.01)
result = server_impl.memory_backfill_response(
    root, mode="create", entry_path="upgrade"
)
print(json.dumps({"status": result["status"], "data": result["data"]}))
"""
        processes = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    child,
                    str(SCRIPTS),
                    str(self.root),
                    str(barrier),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for _ in range(2)
        ]
        barrier.write_text("go\n", encoding="utf-8")
        outputs = [proc.communicate(timeout=30) for proc in processes]
        for proc, (stdout, stderr) in zip(processes, outputs):
            self.assertEqual(proc.returncode, 0, stderr)
            self.assertEqual(json.loads(stdout)["status"], "ok")
        records = memory_records.load_memory_records(self.root)
        self.assertEqual(len(records), 1)
        self.assertEqual(
            len({record["source_event"] for record in records}),
            1,
        )

    def test_two_real_processes_advance_different_waves_with_exact_pages(self):
        self._wave("1aaa closed")
        self._wave("1aab closed", change_id="1abd-enh second-decision")
        barrier = self.root / "start-different-waves"
        child = r"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import server_impl
root = Path(sys.argv[2])
barrier = Path(sys.argv[3])
while not barrier.exists():
    time.sleep(0.01)
result = server_impl.memory_backfill_response(
    root, mode="create", limit=1, entry_path="upgrade"
)
print(json.dumps({
    "status": result["status"],
    "processed": [row["wave_id"] for row in result["data"]["processed"]],
}))
"""
        processes = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    child,
                    str(SCRIPTS),
                    str(self.root),
                    str(barrier),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for _ in range(2)
        ]
        barrier.write_text("go\n", encoding="utf-8")
        outputs = [proc.communicate(timeout=30) for proc in processes]
        payloads = []
        for proc, (stdout, stderr) in zip(processes, outputs):
            self.assertEqual(proc.returncode, 0, stderr)
            payloads.append(json.loads(stdout))
        self.assertEqual([item["status"] for item in payloads], ["ok", "ok"])
        self.assertEqual(
            {wave for item in payloads for wave in item["processed"]},
            {"1aaa closed", "1aab closed"},
        )
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 2)

    def test_public_batch_creates_candidate_then_validation_releases_gate(self):
        self._wave("1aaa closed")
        with mock.patch.object(
            server_impl, "_trigger_background_index_refresh_for_paths"
        ) as refresh:
            response = server_impl.memory_backfill_response(
                self.root, mode="create", entry_path="upgrade"
            )
        self.assertEqual(response["status"], "ok", response)
        self.assertEqual(response["data"]["state"], "awaiting_validation")
        self.assertEqual(response["data"]["candidates_drafted"], 1)
        self.assertEqual(response["data"]["validation_worklist_count"], 1)
        self.assertEqual(
            response["data"]["validation_worklist"][0]["memory_id"],
            memory_records.load_memory_records(self.root)[0]["memory_id"],
        )
        refresh.assert_called()
        records = memory_records.load_memory_records(self.root)
        self.assertEqual(len(records), 1)
        candidate = records[0]
        self.assertEqual(candidate["status"], "candidate")

        with mock.patch.object(
            server_impl, "_trigger_background_index_refresh_for_paths"
        ) as validation_refresh:
            validated = server_impl.memory_validate_response(
                self.root,
                candidate["memory_id"],
                "promote",
                "Reuse the local decision.",
                "The historical decision still matches foo.py.",
                True,
                True,
                "none",
            )
        self.assertEqual(validated["status"], "ok", validated)
        validation_refresh.assert_called()
        run_id = response["data"]["run_id"]
        summary = memory_backfill.run_summary(self.root, run_id)
        self.assertEqual(summary["state"], "indexed")
        memory_backfill.mark_indexed(self.root, run_id)
        self.assertEqual(memory_backfill.run_summary(self.root, run_id)["state"], "indexed")

    def test_validation_worklist_is_run_scoped_and_pages_exact_candidate_ids(self):
        wave = self._wave("1aaa closed", decision=False)
        self._add_decisions(wave, 25)
        first = server_impl.memory_backfill_response(
            self.root, mode="create", limit=20, entry_path="upgrade"
        )
        self.assertEqual(first["data"]["validation_worklist_count"], 20)
        self.assertEqual(len(first["data"]["validation_worklist"]), 20)
        self.assertEqual(
            {
                row["memory_id"] for row in first["data"]["validation_worklist"]
            },
            {
                record["memory_id"]
                for record in memory_records.load_memory_records(self.root)
            },
        )
        second = server_impl.memory_backfill_response(
            self.root, mode="create", limit=20, entry_path="upgrade"
        )
        self.assertEqual(second["data"]["validation_worklist_count"], 25)
        self.assertEqual(len(second["data"]["validation_worklist"]), 20)
        self.assertEqual(second["data"]["validation_worklist_remaining"], 5)

    def test_rewrite_outcome_tracks_original_candidate_not_replacement_order(self):
        self._wave("1aaa closed")
        batch = server_impl.memory_backfill_response(
            self.root, mode="create", entry_path="upgrade"
        )
        candidate = memory_records.load_memory_records(self.root)[0]
        rewritten = server_impl.memory_validate_response(
            self.root,
            candidate["memory_id"],
            "rewrite",
            "Use the corrected rule.",
            "The historical decision is useful after correction.",
            True,
            True,
            "none",
            rewrite_kind="decision",
            rewrite_title="Zzz corrected rule",
            rewrite_summary="Use the corrected local decision.",
            rewrite_evidence=["1aaa", "foo.py"],
            rewrite_targets=["foo.py"],
            rewrite_confidence=0.9,
        )
        self.assertEqual(rewritten["status"], "ok", rewritten)

        summary = memory_backfill.run_summary(
            self.root, batch["data"]["run_id"]
        )

        self.assertEqual(summary["rewritten"], 1)
        self.assertEqual(summary["promoted"], 0)
        self.assertEqual(summary["candidates_pending"], 0)

    def test_cli_rewrite_forwards_complete_correction_contract(self):
        response = {"status": "ok", "data": {"state": "awaiting_validation"}}
        with mock.patch.object(
            memory_cli.memory_handlers,
            "memory_validate_response",
            return_value=response,
        ) as validate, mock.patch("builtins.print"):
            exit_code = memory_cli.main(
                [
                    "validate",
                    "--root",
                    str(self.root),
                    "--memory-id",
                    "1abc-memory",
                    "--verdict",
                    "rewrite",
                    "--action-delta",
                    "Use the corrected rule.",
                    "--rationale",
                    "Current evidence supports the correction.",
                    "--canonical-overlap",
                    "none",
                    "--evidence-verified",
                    "--current-target-verified",
                    "--rewrite-kind",
                    "constraint",
                    "--rewrite-title",
                    "Corrected",
                    "--rewrite-summary",
                    "Use the corrected implementation.",
                    "--rewrite-evidence",
                    "docs/spec.md",
                    "--rewrite-target",
                    "foo.py",
                    "--rewrite-confidence",
                    "0.9",
                ]
            )
        self.assertEqual(exit_code, memory_backfill.ACTION_REQUIRED_EXIT)
        self.assertEqual(validate.call_args.kwargs["rewrite_kind"], "constraint")
        self.assertEqual(validate.call_args.kwargs["rewrite_evidence"], ["docs/spec.md"])
        self.assertEqual(validate.call_args.kwargs["rewrite_targets"], ["foo.py"])

    def test_candidate_committed_before_checkpoint_is_recovered_on_retry(self):
        self._wave("1aaa closed")
        backfill_impl = server_impl._load_script("memory_backfill")
        original = backfill_impl.complete_claim
        calls = 0

        def crash_after_file(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("simulated death after candidate write")
            return original(*args, **kwargs)

        with mock.patch.object(backfill_impl, "complete_claim", side_effect=crash_after_file):
            first = server_impl.memory_backfill_response(
                self.root, mode="create", entry_path="upgrade"
            )
        self.assertEqual(first["data"]["failures"], 1)
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 1)
        second = server_impl.memory_backfill_response(
            self.root, mode="create", entry_path="upgrade"
        )
        self.assertEqual(second["data"]["failures"], 0)
        self.assertEqual(second["data"]["candidates_pending"], 1)
        self.assertEqual(second["data"]["candidates_drafted"], 1)
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 1)

    def test_process_death_after_completed_batch_replays_as_noop(self):
        self._wave("1aaa closed")
        child = r"""
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import server_impl
result = server_impl.memory_backfill_response(
    Path(sys.argv[2]), mode="create", entry_path="upgrade"
)
if result["status"] != "ok" or result["data"]["remaining_waves"] != 0:
    raise SystemExit(3)
os._exit(23)
"""
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                child,
                str(SCRIPTS),
                str(self.root),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 23, (proc.stdout, proc.stderr))
        retry = server_impl.memory_backfill_response(
            self.root, mode="create", entry_path="upgrade"
        )
        self.assertEqual(retry["status"], "ok", retry)
        self.assertEqual(retry["data"]["processed"], [])
        self.assertEqual(retry["data"]["remaining_waves"], 0)
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 1)

    def test_source_fingerprint_change_requeues_completed_wave(self):
        wave = self._wave("1aaa closed", decision=False)
        run_id = memory_backfill.ensure_run(self.root, "manual")
        memory_backfill.sync_inventory(self.root, run_id)
        claim = memory_backfill.claim_next(self.root, run_id)
        self.assertIsNotNone(claim)
        memory_backfill.complete_claim(
            self.root,
            run_id,
            claim["wave_id"],
            claim["claim_token"],
            outcome="no_source",
            candidate_count=0,
            exhausted=True,
        )
        self.assertEqual(
            memory_backfill.run_summary(self.root, run_id)["remaining_waves"],
            0,
        )
        wave.joinpath("1abc-enh added-decision.md").write_text(
            "# Change\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-02 | Keep `foo.py` local | Durable reason | none |\n",
            encoding="utf-8",
        )
        changed = memory_backfill.sync_inventory(self.root, run_id)
        self.assertEqual(changed["remaining_waves"], 1)
        self.assertEqual(changed["state"], "awaiting_validation")

    def test_fingerprint_requeue_preserves_exact_durable_candidate_census(self):
        wave = self._wave("1aaa closed")
        first = server_impl.memory_backfill_response(
            self.root, mode="create", entry_path="upgrade"
        )
        candidate = memory_records.load_memory_records(self.root)[0]
        server_impl.memory_validate_response(
            self.root,
            candidate["memory_id"],
            "promote",
            "Keep the verified historical decision.",
            "The target still implements it.",
            True,
            True,
            "none",
        )
        wave.joinpath(_RECORD).write_text(
            wave.joinpath(_RECORD).read_text(encoding="utf-8")
            + "\n<!-- local source update -->\n",
            encoding="utf-8",
        )

        changed = memory_backfill.sync_inventory(
            self.root, first["data"]["run_id"]
        )

        self.assertEqual(changed["candidates_drafted"], 1)
        self.assertEqual(changed["promoted"], 1)
        self.assertEqual(changed["remaining_waves"], 1)

    def test_malformed_ledger_is_unsupported_not_empty_success(self):
        wave = self._wave("1aaa closed", decision=False)
        wave.joinpath("events.jsonl").write_text("{bad json}\n", encoding="utf-8")
        response = server_impl.memory_backfill_response(
            self.root, mode="create", entry_path="upgrade"
        )
        self.assertEqual(response["status"], "ok", response)
        self.assertEqual(response["data"]["waves_unsupported"], 1)
        self.assertEqual(response["data"]["waves_no_source"], 0)

    def test_large_history_obeys_named_wave_and_candidate_bounds(self):
        for index in range(12):
            self._wave(
                f"1a{index:02d} closed",
                change_id=f"1b{index:02d}-enh decision-{index}",
            )
        response = server_impl.memory_backfill_response(
            self.root, mode="create", limit=20, entry_path="manual"
        )
        self.assertLessEqual(len(response["data"]["processed"]), 10)
        self.assertLessEqual(response["data"]["candidates_drafted"], 20)
        self.assertGreater(response["data"]["remaining_waves"], 0)

    def test_all_handled_wave_completes_once_without_bypassing_validation(self):
        self._wave('1aaa closed')
        preview = server_impl.memory_propose_response(self.root, '1aaa')
        sources = [d['source_event'] for d in preview['data']['proposed']]
        self.assertEqual(len(sources), 1)
        seeded = server_impl.memory_propose_response(
            self.root, '1aaa', mode='create', source_events=sources,
            _defer_index_refresh=True,
        )
        self.assertEqual(seeded['data']['records_written'], 1)
        first = server_impl.memory_backfill_response(
            self.root, mode='create', limit=1, entry_path='upgrade',
        )
        self.assertEqual(first['status'], 'ok', first)
        self.assertEqual(len(first['data']['processed']), 1)
        processed = first['data']['processed'][0]
        self.assertEqual(processed['outcome'], 'extracted')
        self.assertIs(processed['exhausted'], True)
        self.assertEqual(processed['candidates_written'], 0)
        self.assertEqual(first['data']['remaining_waves'], 0)
        self.assertEqual(first['data']['candidates_pending'], 1)
        self.assertEqual(first['data']['state'], 'awaiting_validation')
        self.assertEqual(memory_records.load_memory_records(self.root)[0]['status'], 'candidate')
        second = server_impl.memory_backfill_response(
            self.root, mode='create', limit=1, entry_path='upgrade',
        )
        self.assertEqual(second['status'], 'ok', second)
        self.assertEqual(second['data']['processed'], [])
        self.assertEqual(second['data']['remaining_waves'], 0)
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 1)

    def test_empty_create_reports_exhaustion_for_already_handled_sources(self):
        self._wave('1aaa closed')
        sources = [d['source_event'] for d in server_impl.memory_propose_response(
            self.root, '1aaa')['data']['proposed']]
        self.assertEqual(len(sources), 1)
        seeded = server_impl.memory_propose_response(
            self.root, '1aaa', mode='create', source_events=sources,
            _defer_index_refresh=True,
        )
        self.assertEqual(seeded['data']['records_written'], 1)
        import wf_server.memory_handlers as handlers
        historical = handlers._memory_propose_response_locked(
            self.root, '1aaa', mode='create', limit=1,
            _historical_batch=True, defer_index_refresh=True,
        )
        selected = server_impl.memory_propose_response(
            self.root, '1aaa', mode='create', limit=1, source_events=sources,
            _defer_index_refresh=True,
        )
        for name, response in [('historical', historical), ('explicit selection', selected)]:
            with self.subTest(path=name):
                self.assertEqual(response['status'], 'ok', response)
                self.assertEqual(response['data']['records_written'], 0)
                self.assertEqual(response['data']['records_remaining'], 0)
                self.assertIs(response['data']['exhausted'], True)
                self.assertEqual(response['data']['skipped_dispositions'], 1)
                self.assertEqual(response['data']['written'], [])
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 1)

    def test_nonempty_exact_final_page_reports_exhaustion(self):
        self._wave('1aaa closed')
        sources = [d['source_event'] for d in server_impl.memory_propose_response(
            self.root, '1aaa')['data']['proposed']]
        self.assertEqual(len(sources), 1)
        response = server_impl.memory_propose_response(
            self.root, '1aaa', mode='create', limit=1, source_events=sources,
            _defer_index_refresh=True,
        )
        self.assertEqual(response['status'], 'ok', response)
        self.assertEqual(response['data']['records_written'], 1)
        self.assertEqual(response['data']['records_remaining'], 0)
        self.assertIs(response['data']['exhausted'], True)

    def test_nonempty_overflow_page_remains_unexhausted(self):
        wave = self._wave('1aaa closed', decision=False)
        self._add_decisions(wave, 2)
        sources = [d['source_event'] for d in server_impl.memory_propose_response(
            self.root, '1aaa')['data']['proposed']]
        self.assertEqual(len(sources), 2)
        response = server_impl.memory_propose_response(
            self.root, '1aaa', mode='create', limit=1, source_events=sources,
            _defer_index_refresh=True,
        )
        self.assertEqual(response['status'], 'ok', response)
        self.assertEqual(response['data']['records_written'], 1)
        self.assertEqual(response['data']['records_remaining'], 1)
        self.assertIs(response['data']['exhausted'], False)

    def test_repeated_batches_exhaust_after_disposition_filtering(self):
        wave = self._wave("1aaa closed", decision=False)
        self._add_decisions(wave, 25)

        first = server_impl.memory_backfill_response(
            self.root, mode="create", limit=20, entry_path="manual"
        )
        self.assertEqual(first["data"]["candidates_drafted"], 20)
        self.assertEqual(first["data"]["remaining_waves"], 1)
        self.assertEqual(first["data"]["processed"][0]["exhausted"], False)

        second = server_impl.memory_backfill_response(
            self.root, mode="create", limit=20, entry_path="manual"
        )
        self.assertEqual(second["data"]["candidates_drafted"], 25)
        self.assertEqual(second["data"]["remaining_waves"], 0)
        self.assertEqual(second["data"]["processed"][0]["candidates_written"], 5)
        self.assertEqual(second["data"]["processed"][0]["exhausted"], True)

        third = server_impl.memory_backfill_response(
            self.root, mode="create", limit=20, entry_path="manual"
        )
        self.assertEqual(third["data"]["processed"], [])
        self.assertEqual(len(memory_records.load_memory_records(self.root)), 25)

    def test_response_size_is_bounded_even_when_failure_text_is_huge(self):
        self._wave("1aaa closed")
        huge = "x" * (memory_backfill.MAX_RESPONSE_BYTES * 2)
        failed = {
            "status": "error",
            "data": {},
            "diagnostics": [{"code": "query_failed", "message": huge}],
        }
        import wf_server.memory_handlers as memory_handlers
        with mock.patch.object(
            memory_handlers,
            "_memory_propose_response_locked",
            return_value=failed,
        ) as propose:
            response = server_impl.memory_backfill_response(
                self.root, mode="create", entry_path="manual"
            )
        propose.assert_called()
        encoded = json.dumps(response["data"], ensure_ascii=False).encode("utf-8")
        self.assertLessEqual(len(encoded), memory_backfill.MAX_RESPONSE_BYTES)
        self.assertTrue(response["data"]["response_truncated"])

    def test_empty_project_is_ready_without_materializing_wave_work(self):
        run_id = memory_backfill.ensure_run(self.root, "setup")
        summary = memory_backfill.sync_inventory(self.root, run_id)
        self.assertEqual(summary["eligible_waves"], 0)
        self.assertEqual(summary["state"], "indexed")

    def _seed_migrated_memory_record(
        self, legacy_id: str, *, prefix: str = "1abc1"
    ) -> str:
        slug = memory_records.slugify(legacy_id[4:])
        memory_id = f"{prefix}-mem {slug}"
        content = memory_records.render_memory_record(
            memory_id=memory_id,
            kind="decision",
            summary="A historical candidate already resolved by migration.",
            evidence=["`1aaaa-bug historical-source` — observed"],
            targets=["foo.py"],
            status="superseded",
            source_event="decision-log:historical",
            validation="rewrite",
            date="2026-01-10",
        )
        content = content.replace(
            "Status: superseded\n",
            "Status: superseded\nSuperseded by: `1abc9-mem successor`\n",
        )
        memory_records.write_memory_record(self.root, content, memory_id)
        return memory_id

    def _insert_stale_source(self, run_id: str, memory_id: str, event: str = "decision-log:x") -> None:
        conn = memory_backfill._connect(self.root)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO memory_backfill_sources"
                    "(run_id,wave_id,source_event,memory_id) VALUES(?,?,?,?)",
                    (run_id, "1aaa closed", event, memory_id),
                )
        finally:
            conn.close()

    def test_sync_inventory_repairs_unique_normalized_legacy_memory_id(self):
        """The ordinary same-version synchronization path repairs the pfq6 row."""

        legacy_id = "mem-" + ("a" * 59) + "-"
        lifecycle_id = self._seed_migrated_memory_record(legacy_id)
        run_id = memory_backfill.ensure_run(self.root, "manual")
        self._insert_stale_source(run_id, legacy_id, event="decision-log:historical")

        repaired = memory_backfill.sync_inventory(self.root, run_id)
        self.assertEqual(repaired["memory_id_references_repaired"], 1)
        self.assertEqual(repaired["candidates_pending"], 0)
        self.assertEqual(repaired["state"], "indexed")
        conn = memory_backfill._connect(self.root)
        try:
            row = conn.execute(
                "SELECT memory_id FROM memory_backfill_sources WHERE run_id=?",
                (run_id,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(str(row["memory_id"]), lifecycle_id)

        unchanged = memory_backfill.sync_inventory(self.root, run_id)
        self.assertEqual(unchanged["memory_id_references_repaired"], 0)

    def test_review_reporting_repaired_id_cannot_transfer_an_unrelated_verdict(self):
        legacy_id = "mem-migrated"
        self._seed_migrated_memory_record(legacy_id)
        run = memory_backfill.ensure_run(self.root)
        self._insert_stale_source(run, legacy_id)
        summary = memory_backfill.sync_inventory(self.root, run)
        self.assertEqual(summary["memory_id_references_repaired"], 1)
        self.assertEqual(summary["rewritten"], 0)
        self.assertEqual(summary["candidates_pending"], 1)
        self.assertEqual(summary["missing_records"], 1)

    def test_sync_inventory_leaves_unresolved_legacy_memory_id_actionable(self):
        run_id = memory_backfill.ensure_run(self.root, "manual")
        legacy_id = "mem-no-longer-present"
        self._insert_stale_source(run_id, legacy_id)

        summary = memory_backfill.sync_inventory(self.root, run_id)

        self.assertEqual(summary["memory_id_references_repaired"], 0)
        self.assertEqual(summary["candidates_pending"], 1)
        self.assertEqual(summary["state"], "awaiting_validation")
        worklist = memory_backfill.validation_worklist(self.root, run_id)
        self.assertEqual(
            worklist["validation_worklist"][0]["state"], "missing"
        )

    def test_sync_inventory_refuses_ambiguous_legacy_memory_id_mapping(self):
        legacy_id = "mem-ambiguous-record"
        first = self._seed_migrated_memory_record(legacy_id, prefix="1abc1")
        self._seed_migrated_memory_record(legacy_id, prefix="1abc2")
        run_id = memory_backfill.ensure_run(self.root, "manual")
        self._insert_stale_source(run_id, legacy_id)

        with self.assertRaisesRegex(ValueError, "ambiguous migrated memory id"):
            memory_backfill.sync_inventory(self.root, run_id)

        conn = memory_backfill._connect(self.root)
        try:
            row = conn.execute(
                "SELECT memory_id FROM memory_backfill_sources WHERE run_id=?",
                (run_id,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(str(row["memory_id"]), legacy_id)
        self.assertNotEqual(str(row["memory_id"]), first)




    def _validated_publication_run(self) -> str:
        """Canonical-producer fixture: one promoted candidate, run ready_for_index."""

        self._wave("1aaa closed")
        batch = server_impl.memory_backfill_response(
            self.root, mode="create", entry_path="setup"
        )
        candidate = memory_records.load_memory_records(self.root)[0]
        validated = server_impl.memory_validate_response(
            self.root,
            candidate["memory_id"],
            "promote",
            "Reuse the local decision.",
            "The target remains current.",
            True,
            True,
            "none",
        )
        self.assertEqual(validated["status"], "ok")
        return str(batch["data"]["run_id"])

    def test_publication_survives_trailing_graph_pass_in_same_scope(self):
        """1t9th field reproduction: a content pass followed by a trailing
        graph-only pass inside ONE publication scope. Pre-fix, the trailing
        finalize consulted the gate while the run was already
        `publishing_index`, was refused, stranded the build state at
        `building`, and the receipt could never match again — so
        resume_after_memory failed deterministically."""

        run_id = self._validated_publication_run()
        index_dir = self.root / ".wavefoundry" / "index"
        with memory_backfill.index_publication_scope(run_id):
            content_attempt = index_state_store.begin_build_epoch(index_dir, "all")
            self.assertTrue(
                index_state_store.finalize_build_epoch(index_dir, content_attempt)
            )
            graph_attempt = index_state_store.begin_build_epoch(index_dir, "graph")
            self.assertTrue(
                index_state_store.finalize_build_epoch(index_dir, graph_attempt)
            )
        self.assertEqual(
            memory_backfill.run_summary(self.root, run_id)["state"], "indexed"
        )
        state = index_state_store.read_build_state(index_dir)
        self.assertEqual(state["status"], "complete")
        self.assertEqual(state["attempt_id"], graph_attempt)
        # The lifecycle completion check must now pass without any recovery.
        memory_backfill.complete_index_publication(self.root, run_id)








    def test_setup_help_is_observational(self):
        with mock.patch.object(
            setup_wavefoundry,
            "_provision_lifecycle_policy_if_absent",
            side_effect=AssertionError("help must not provision"),
        ), mock.patch.object(
            setup_wavefoundry,
            "_run_render_platform_surfaces",
            side_effect=AssertionError("help must not render"),
        ), mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(setup_wavefoundry.main(["--help"]), 0)
        help_text = stdout.getvalue()
        self.assertIn("show this help without changing the project", help_text)
        self.assertIn(
            "Historical-memory validation remains agent-owned", help_text
        )
        self.assertIn("--background-code and --background-docs", help_text)
        self.assertIn("are forwarded to setup_index.py", help_text)
        self.assertIn("Review memories", help_text)
        self.assertNotIn("publication receipt", help_text)
        self.assertNotIn("intentionally ignored", help_text)

    def test_setup_resume_has_no_one_purpose_public_surface(self):
        setup_source = (SCRIPTS / "setup_wavefoundry.py").read_text(encoding="utf-8")
        server_source = source_path("server_impl.py").read_text(encoding="utf-8")
        self.assertNotIn("wave_setup_resume_after_memory", server_source)
        self.assertNotIn("wf_resume_setup_after_memory", server_source)
        self.assertNotIn("setup --resume-after-memory", setup_source)


class AdvisoryMemoryInventoryTests(unittest.TestCase):
    setUp = HistoricalMemoryBackfillTests.setUp
    tearDown = HistoricalMemoryBackfillTests.tearDown
    _wave = HistoricalMemoryBackfillTests._wave
    # Inherit only fixtures, not the old case collection.
    def test_lifecycle_sync_reuses_one_inventory_and_has_no_publication_authority(self):
        self._wave("1aaa closed")
        manual = memory_backfill.ensure_run(self.root, "manual")
        with mock.patch.object(memory_backfill, "_inventory", wraps=memory_backfill._inventory) as walk:
            lifecycle = memory_backfill.ensure_run(self.root, "upgrade")
            first = memory_backfill.sync_inventory(self.root, lifecycle)
            second = memory_backfill.sync_inventory(self.root, lifecycle)
            report = memory_backfill.historical_memory_report(self.root)
        self.assertEqual(walk.call_count, 1)
        self.assertEqual(first, second)
        self.assertEqual(first["state"], "indexed")
        self.assertEqual(first["candidates_drafted"], 0)
        self.assertEqual(report["closed_waves_without_memory"], 1)
        self.assertEqual(report["candidates_awaiting_validation"], 0)
        conn = memory_backfill._connect(self.root)
        try:
            self.assertEqual(conn.execute("SELECT state FROM memory_backfill_runs WHERE run_id=?", (manual,)).fetchone()[0], "inventory_pending")
        finally:
            conn.close()
        env = dict(os.environ)
        with memory_backfill.index_publication_scope(lifecycle):
            self.assertEqual(dict(os.environ), env)

    def test_advisory_failures_are_path_free_but_manual_failures_propagate(self):
        for failure in (OSError("private/path"), ValueError("private/value"), RuntimeError("private/state")):
            with self.subTest(kind=type(failure).__name__):
                memory_backfill._lifecycle_sync.clear()
                with mock.patch.object(memory_backfill, "_connect", side_effect=failure), contextlib.redirect_stderr(io.StringIO()):
                    lifecycle = memory_backfill.ensure_run(self.root, "upgrade")
                    self.assertIsInstance(lifecycle, str)
                    summary = memory_backfill.sync_inventory(self.root, lifecycle)
                    for name in ("state", "remaining_waves", "candidates_pending", "failures", "candidates_drafted", "eligible_waves", "last_failure"):
                        self.assertIn(name, summary)
                    self.assertEqual(summary["state"], "indexed")
                    self.assertNotIn("private/", json.dumps(summary))
                    self.assertEqual(memory_backfill.reconcile_index_publication(self.root, lifecycle), summary)
                    self.assertEqual(memory_backfill.validation_worklist(self.root, lifecycle)["validation_worklist_count"], 0)
                    with self.assertRaises(type(failure)):
                        memory_backfill.ensure_run(self.root, "manual")
        with mock.patch.object(memory_backfill, "_connect", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                memory_backfill.ensure_run(self.root, "upgrade")

    def test_legacy_completed_no_source_is_covered_and_pending_source_is_deduplicated(self):
        wave = self._wave("1aaa closed", decision=False)
        legacy = memory_backfill.ensure_run(self.root, "upgrade")
        memory_backfill.sync_inventory(self.root, legacy)
        conn = memory_backfill._connect(self.root)
        try:
            conn.execute("UPDATE memory_backfill_waves SET state='no_source',outcome='no_source' WHERE run_id=?", (legacy,))
            conn.execute("INSERT INTO memory_backfill_sources VALUES(?,?,?,?)", (legacy, wave.name, "source:legacy-pending", "missing-record"))
        finally:
            conn.close()
        manual = memory_backfill.ensure_run(self.root, "manual")
        summary = memory_backfill.sync_inventory(self.root, manual)
        self.assertEqual(summary["remaining_waves"], 0)
        self.assertIsNone(memory_backfill.claim_next(self.root, manual))
        self.assertEqual(summary["candidates_pending"], 1)
        page = memory_backfill.validation_worklist(self.root, manual)
        self.assertEqual(page["validation_worklist_count"], 1)
        self.assertEqual(page["validation_worklist"][0]["source_event"], "source:legacy-pending")
        conn = memory_backfill._connect(self.root)
        try:
            conn.execute("INSERT INTO memory_backfill_sources VALUES(?,?,?,?)", (manual, wave.name, "source:legacy-pending", "missing-record"))
        finally:
            conn.close()
        self.assertEqual(memory_backfill.run_summary(self.root, manual)["candidates_pending"], 1)
        self.assertEqual(memory_backfill.validation_worklist(self.root, manual)["validation_worklist_count"], 1)
        self.assertEqual(memory_backfill.historical_memory_report(self.root, entry_path="setup")["closed_waves_without_memory"], 0)
        # A genuinely changed wave fingerprint reopens on-demand extraction.
        (wave / _RECORD).write_text((wave / _RECORD).read_text() + "\nNew source material.\n")
        self.assertEqual(memory_backfill.sync_inventory(self.root, manual)["remaining_waves"], 1)
        self.assertIsNotNone(memory_backfill.claim_next(self.root, manual))

    def test_persisted_report_projection_refuses_extra_content_and_bad_counts(self):
        report = memory_backfill.project_historical_memory_report({"closed_waves_without_memory": 2, "candidates_awaiting_validation": 3, "private_path": "secret/path", "next_step": "secret text"})
        self.assertEqual(set(report), {"closed_waves_without_memory", "candidates_awaiting_validation", "next_step"})
        self.assertNotIn("secret", json.dumps(report))
        for value in (True, -1, "1"):
            self.assertEqual(memory_backfill.project_historical_memory_report({"closed_waves_without_memory": value, "candidates_awaiting_validation": 0})["status"], "unavailable")

    def test_new_lifecycle_invocation_resets_sync_but_not_manual_progress(self):
        first = memory_backfill.historical_memory_report(self.root, entry_path="setup")
        self.assertEqual(first["closed_waves_without_memory"], 0)
        self._wave("1aaa closed")
        memory_backfill.begin_lifecycle_inventory(self.root)
        second = memory_backfill.historical_memory_report(self.root, entry_path="setup")
        self.assertEqual(second["closed_waves_without_memory"], 1)

    def test_setup_main_reports_pending_inventory_or_unavailability_without_pausing(self):
        import types
        # Setup refuses a root without the framework copy (change 21ayw).
        (self.root / ".wavefoundry" / "framework").mkdir(parents=True, exist_ok=True)
        self._wave("1aaa closed")
        for state, background in (
            ("pending", None), ("pending", "--background-code"),
            ("pending", "--background-docs"), ("unreadable", None),
            ("corrupt", None),
        ):
            with self.subTest(state=state, background=background), contextlib.ExitStack() as controls:
                if state == "corrupt":
                    (self.root / ".wavefoundry/index/memory-state.sqlite").write_bytes(b"not sqlite")
                if state == "unreadable":
                    controls.enter_context(mock.patch.object(memory_backfill, "_inventory", side_effect=OSError("PRIVATE_PATH_MUST_NOT_LEAK")))
                fake_index = mock.Mock(return_value=0)
                controls.enter_context(mock.patch.object(setup_wavefoundry, "_load_setup_index", return_value=types.SimpleNamespace(main=fake_index)))
                controls.enter_context(mock.patch.object(setup_wavefoundry, "_run_uv_tls_step", return_value=(0, None)))
                for name in ("_run_render_platform_surfaces", "_run_mcp_server_dry_run"):
                    controls.enter_context(mock.patch.object(setup_wavefoundry, name, return_value=0))
                controls.enter_context(mock.patch.object(setup_wavefoundry.venv_bootstrap, "ensure_python_resolves"))
                controls.enter_context(mock.patch.object(setup_wavefoundry.venv_bootstrap, "activate_tool_venv"))
                import setup_readiness
                stamp = controls.enter_context(mock.patch.object(setup_readiness, "write_setup_stamp"))
                output = io.StringIO()
                controls.enter_context(contextlib.redirect_stdout(output))
                controls.enter_context(contextlib.redirect_stderr(output))
                argv = ["--root", str(self.root)] + ([background] if background else [])
                self.assertEqual(setup_wavefoundry.main(argv), 0)
                self.assertEqual(fake_index.call_count, 2)
                if background:
                    self.assertIn(background, fake_index.call_args.args[0])
                    stamp.assert_not_called()
                    self.assertIn("full core readiness was not verified", output.getvalue())
                else:
                    stamp.assert_called_once()
                line = next(line for line in output.getvalue().splitlines() if line.startswith("Historical memory: "))
                report = json.loads(line.removeprefix("Historical memory: "))
                if state == "pending":
                    self.assertEqual(report["closed_waves_without_memory"], 1)
                    self.assertEqual(report["candidates_awaiting_validation"], 0)
                else:
                    self.assertEqual(report["status"], "unavailable")
                self.assertNotIn("PRIVATE_PATH_MUST_NOT_LEAK", output.getvalue())

    def test_public_manual_corrupt_state_is_an_error_not_an_empty_report(self):
        path = self.root / ".wavefoundry/index/memory-state.sqlite"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"corrupt sqlite")
        result = server_impl.memory_backfill_response(self.root, mode="create")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["diagnostics"][0]["code"], "memory_backfill_state_unavailable")

    def test_manual_backfill_and_validation_refuse_retained_upgrade_without_writes(self):
        import upgrade_lib
        upgrade_lib.write_upgrade_lock(self.root, "1.30.0", "1.31.0")
        upgrade_lib.update_upgrade_lock(self.root, current_phase="awaiting_memory_validation")
        before = upgrade_lib.upgrade_lock_path(self.root).read_bytes()
        calls = (
            lambda: server_impl.memory_backfill_response(self.root, mode="create"),
            lambda: server_impl.memory_validate_response(self.root, "1abc-mem candidate", "retain", "", "", False, False, "none"),
        )
        for call in calls:
            response = call()
            self.assertEqual(response["status"], "error", response)
            self.assertEqual(response["diagnostics"][0]["code"], "upgrade_in_progress")
        self.assertEqual(upgrade_lib.upgrade_lock_path(self.root).read_bytes(), before)
        self.assertFalse((self.root / ".wavefoundry/index/memory-state.sqlite").exists())

    def test_failed_inventory_rows_stay_counted_in_lifecycle_and_row_only_reports(self):
        self._wave("1aaa closed")
        run = memory_backfill.ensure_run(self.root, "upgrade")
        memory_backfill.sync_inventory(self.root, run)
        conn = memory_backfill._connect(self.root)
        try:
            conn.execute("UPDATE memory_backfill_waves SET state='failed' WHERE run_id=?", (run,))
        finally:
            conn.close()
        memory_backfill._lifecycle_sync.clear()
        # A direct summary and row-only report use the same distinct census.
        summary = memory_backfill.run_summary(self.root, run)
        report = memory_backfill.historical_memory_report(self.root)
        self.assertEqual(summary["remaining_waves"] + summary["failures"], 1)
        self.assertEqual(report["closed_waves_without_memory"], 1)

    def test_known_lifecycle_run_stays_advisory_after_reload_and_later_corruption(self):
        import importlib
        run = memory_backfill.ensure_run(self.root, "upgrade")
        importlib.reload(memory_backfill)
        path = self.root / ".wavefoundry/index/memory-state.sqlite"
        path.write_bytes(b"corrupt sqlite")
        with contextlib.redirect_stderr(io.StringIO()):
            for call in (memory_backfill.sync_inventory, memory_backfill.run_summary, memory_backfill.reconcile_index_publication, memory_backfill.validation_worklist):
                self.assertEqual(call(self.root, run)["state"], "indexed")
        with self.assertRaises(Exception):
            memory_backfill.ensure_run(self.root, "manual")

    def test_legacy_state_labels_are_read_as_terminal_without_rewriting_rows(self):
        manual = memory_backfill.ensure_run(self.root, "manual")
        for state in ("ready_for_index", "publishing_index"):
            conn = memory_backfill._connect(self.root)
            try:
                conn.execute("UPDATE memory_backfill_runs SET state=? WHERE run_id=?", (state, manual))
            finally:
                conn.close()
            self.assertEqual(memory_backfill.run_summary(self.root, manual)["state"], "indexed")
            conn = memory_backfill._connect(self.root)
            try:
                self.assertEqual(conn.execute("SELECT state FROM memory_backfill_runs WHERE run_id=?", (manual,)).fetchone()[0], state)
            finally:
                conn.close()


class ActivationDeferralFixtureTests(unittest.TestCase):
    """Change 1zrag AC-15: the in-process setup fixture never leaks a deferral."""

    def test_fixture_cleanup_clears_a_deferral_set_during_the_test(self):
        case = HistoricalMemoryBackfillTests("test_setup_help_is_observational")
        case.setUp()
        bootstrap = setup_wavefoundry.venv_bootstrap
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(Path(directory) / "absent")}):
            bootstrap.activate_tool_venv(allow_version_mismatch=True)
        self.assertEqual(bootstrap.activation_deferred(), "absent")
        case.tearDown()
        case.doCleanups()
        self.assertIsNone(bootstrap.activation_deferred())


class RootDefaultDiscoveryTests(unittest.TestCase):
    """Wave 1t3gt / 1t1b3: --root must default to the discovered repo root, never cwd."""

    def test_discover_root_ignores_cwd(self):
        import os
        import repo_root

        repo = SCRIPTS.parents[2]
        original = os.getcwd()
        os.chdir(SCRIPTS)
        try:
            self.assertEqual(repo_root.discover_root(None), repo)
        finally:
            os.chdir(original)

    def test_discover_root_explicit_override_wins(self):
        import repo_root

        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                repo_root.discover_root(tmp), Path(tmp).resolve()
            )

    def test_backfill_cli_defaults_to_repo_root_from_subdirectory(self):
        import os

        repo = SCRIPTS.parents[2]
        original = os.getcwd()
        os.chdir(SCRIPTS)
        try:
            with mock.patch.object(
                memory_backfill, "ensure_run", return_value="run-x"
            ) as ensure, mock.patch.object(
                memory_backfill,
                "sync_inventory",
                return_value={"state": "inventory_pending"},
            ), mock.patch("sys.stdout", new_callable=io.StringIO):
                memory_backfill.main([])
            self.assertEqual(ensure.call_args[0][0], repo)
        finally:
            os.chdir(original)

    def test_memory_cli_defaults_to_repo_root_from_subdirectory(self):
        import os

        repo = SCRIPTS.parents[2]
        original = os.getcwd()
        os.chdir(SCRIPTS)
        try:
            with mock.patch.object(
                memory_cli.memory_handlers,
                "memory_backfill_response",
                return_value={"status": "ok", "data": {}},
            ) as resp, mock.patch("sys.stdout", new_callable=io.StringIO):
                memory_cli.main(["backfill"])
            resp.assert_called_once()
            self.assertEqual(resp.call_args[0][0], repo)
        finally:
            os.chdir(original)

    def test_no_cwd_dot_default_remains(self):
        for script in ("memory_backfill.py", "memory_cli.py"):
            source = source_path(script).read_text(encoding="utf-8")
            self.assertNotIn('"--root", default="."', source, script)


if __name__ == "__main__":
    unittest.main()
