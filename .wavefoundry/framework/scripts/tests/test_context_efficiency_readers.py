"""Read-only telemetry compatibility controls for wave 25dol."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import context_efficiency as ce
import subprocess_util


def record(db, phase, ordinal):
    db.execute("INSERT INTO phase_state VALUES('w',?,'implement',?,1)", (phase, ordinal))
    db.execute(
        "INSERT INTO telemetry_event(event_id,producer_id,wave_id,phase_id,stage,"
        "tool_name,event_kind,request_tokens,response_tokens,created_at) "
        "VALUES(?,'a','w',?,'implement','code_read','retrieval',1,2,1)",
        (phase, phase),
    )
    db.execute(
        "INSERT OR REPLACE INTO evaluation_scope VALUES('w','p','implement','d',?,1)",
        (json.dumps({"x": phase}),),
    )
    db.commit()


def values(root):
    return [
        ce.implement_stage_retrieval_calls(root, "w"),
        ce.latest_phase_id(root, "w", "implement"),
        ce.registered_applicability(root, "w", "p"),
    ]


class TelemetryReaders(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "store #? ü" if os.name != "nt" else Path(tmp.name)
        self.path = ce.store_path(self.root)
        self.wal = Path(str(self.path) + "-wal")
        self.shm = Path(str(self.path) + "-shm")

    def seed(self):
        db = ce._open_write_store(self.root)
        try:
            record(db, "p", 1)
        finally:
            db.close()

    def test_same_build_and_live_snapshot(self):
        self.seed()
        self.assertEqual(values(self.root), [1, "p", {"x": "p"}])
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        reader = ce._open_read_store(self.root)
        self.addCleanup(reader.close)
        query = "SELECT COUNT(*) FROM telemetry_event"
        self.assertEqual(reader.execute(query).fetchone(), (1,))
        db.execute("PRAGMA wal_autocheckpoint=0")
        record(db, "q", 2)
        self.assertGreater(self.wal.stat().st_size, 0)
        self.assertEqual(reader.execute(query).fetchone(), (1,))
        self.assertEqual(values(self.root), [2, "q", {"x": "q"}])
        with self.assertRaises(sqlite3.OperationalError):
            reader.execute("DELETE FROM telemetry_event")

    def test_missing_denied_and_invalid(self):
        with patch.object(ce, "_probe_readonly_wal") as probe:
            self.assertEqual(values(self.root), [None] * 3)
            self.assertFalse(self.path.exists())
            self.seed()
            with patch.object(ce.os, "access", return_value=False):
                self.assertEqual(values(self.root), [None] * 3)
            if os.name == "posix" and os.getuid():
                self.path.chmod(0)
                try:
                    self.assertEqual(values(self.root), [None] * 3)
                finally:
                    self.path.chmod(0o600)
            self.path.write_bytes(b"invalid" * 200)
            self.assertEqual(values(self.root), [None] * 3)
            self.assertEqual(ce.read_store_health(self.root)["status"], "failed")
            probe.assert_not_called()

    def test_commit_before_native_retry(self):
        self.seed()
        writer = sqlite3.connect(self.path)
        self.addCleanup(writer.close)
        connect = sqlite3.connect
        calls = []

        def open_reader(uri, /, **kwargs):
            self.assertEqual(uri, self.path.as_uri() + "?mode=ro")
            calls.append(uri)
            if len(calls) == 1:
                exc = sqlite3.OperationalError("deferred open")
                exc.sqlite_errorcode = 14
                raise exc
            return connect(uri, **kwargs)

        def commit(path):
            self.assertEqual(path, self.path)
            record(writer, "q", 2)
            return True

        with patch.object(ce.sys, "platform", "darwin"), patch.object(
            ce, "_probe_readonly_wal", side_effect=commit
        ), patch.object(ce.sqlite3, "connect", side_effect=open_reader):
            self.assertEqual(values(self.root), [2, "q", {"x": "q"}])
            self.assertEqual(len(calls), 4)

    def test_only_one_retry_for_cantopen(self):
        self.seed()
        with patch.object(ce.sys, "platform", "darwin"), patch.object(
            ce, "_probe_readonly_wal", return_value=True
        ) as probe, patch.object(ce.sqlite3, "connect") as connect:
            connect.side_effect = sqlite3.OperationalError("database is locked")
            self.assertIsNone(ce.latest_phase_id(self.root, "w", "implement"))
            probe.assert_not_called()
            connect.reset_mock()
            connect.side_effect = sqlite3.OperationalError("unable to open database file")
            self.assertIsNone(ce.latest_phase_id(self.root, "w", "implement"))
            self.assertEqual(connect.call_count, 2)
            probe.assert_called_once_with(self.path)
            probe.return_value = False
            connect.reset_mock()
            self.assertIsNone(ce.latest_phase_id(self.root, "w", "implement"))
            self.assertEqual(connect.call_count, 1)

    @unittest.skipUnless(sys.platform == "darwin", "Apple SQLite fallback")
    def test_wrong_pin_and_protected_directory(self):
        self.seed()
        import setup_requirements
        with patch.object(setup_requirements, "APSW_REQUIREMENT", "apsw==0.0.0.0"):
            self.assertFalse(ce._probe_readonly_wal(self.path))
        if not self.wal.exists() and not self.shm.exists() and os.getuid():
            self.path.chmod(0o444)
            self.path.parent.chmod(0o555)
            try:
                self.assertFalse(ce._probe_readonly_wal(self.path))
                self.assertFalse(self.wal.exists())
                self.assertFalse(self.shm.exists())
            finally:
                self.path.parent.chmod(0o755)
                self.path.chmod(0o600)

    @unittest.skipUnless(sys.platform == "darwin", "Apple SQLite fallback")
    def test_reject_project_interpreter(self):
        python = self.root / "bin/python"
        python.parent.mkdir(parents=True)
        python.touch()
        with patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(self.root)}), patch.object(
            subprocess_util, "run_with_tree_kill"
        ) as run:
            self.assertFalse(ce._probe_readonly_wal(self.path))
            run.assert_not_called()

    @unittest.skipUnless(sys.platform == "darwin", "Apple SQLite fallback")
    def test_bounded_isolated_probe(self):
        with patch.object(subprocess_util, "run_with_tree_kill", side_effect=subprocess.TimeoutExpired("probe", 3)) as run:
            self.assertFalse(ce._probe_readonly_wal(self.path))
            if not run.called:
                self.skipTest("default managed Python unavailable")
            args, kwargs = run.call_args
            self.assertEqual(args[0][1:3], ["-IBS", "-c"])
            self.assertEqual(kwargs["env"], {})
            self.assertEqual(kwargs["timeout"], 3)
            self.assertFalse(kwargs.get("shell"))
            self.assertEqual(Path(args[0][0]).parent.parent, kwargs["cwd"])
            self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)

    @unittest.skipUnless(sys.platform == "darwin", "Apple SQLite fallback")
    def test_apple_python39_diagnostic_mixed_build_and_transition(self):
        """Apple Python 3.9 is diagnostic only. See 25doj for 3.11+ qualification."""
        self.check_mixed_build("/usr/bin/python3")

    def check_mixed_build(self, reader, prelude=""):
        if not Path(reader).is_file():
            self.skipTest("Apple Python unavailable")
        # Qualify dependencies separately so a broken schema probe cannot cause a skip.
        with patch.object(ce, "_WAL_READ_PROBE", ce._APSW_RUNTIME_CHECK):
            if not ce._probe_readonly_wal(self.path):
                self.skipTest("trusted default runtime or matching APSW unavailable")
        self.seed()
        if self.wal.exists() or self.shm.exists():
            self.skipTest("writer retains sidecars")
        baseline = """
import sqlite3, sys
if sys.version_info < (3, 9):
    sys.exit(2)
try:
    db = sqlite3.connect(sys.argv[1], uri=True)
    db.execute("SELECT COUNT(*) FROM telemetry_event").fetchone()
except sqlite3.OperationalError as exc:
    if str(exc) == "unable to open database file":
        sys.exit(14)
    raise
"""
        try:
            native = subprocess.run(
                [reader, "-IB", "-c", prelude + baseline, self.path.as_uri() + "?mode=ro"],
                timeout=10, capture_output=True,
            )
        except (OSError, subprocess.TimeoutExpired):
            self.skipTest("Apple Python unavailable")
        if native.returncode != 14:
            self.skipTest("Apple Python unsupported or SQLite does not reproduce CANTOPEN")
        original = self.path.read_bytes()
        if not ce._probe_readonly_wal(self.path):
            self.fail("managed APSW did not complete its read-only, query-only schema read")
        script = """
import json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import context_efficiency as ce
root = Path(sys.argv[2])
probe = ce._probe_readonly_wal
calls = []
def observe(path):
    calls.append(True)
    if sys.argv[4] == "transition":
        print("detected", flush=True)
        input()
    return probe(path)
ce._probe_readonly_wal = observe
ops = [lambda: ce.implement_stage_retrieval_calls(root,'w'),
       lambda: ce.latest_phase_id(root,'w','implement'),
       lambda: ce.registered_applicability(root,'w','p')]
result = ops[int(sys.argv[3])]()
print(json.dumps([sqlite3.sqlite_version, len(calls), result]))
"""
        for index, expected in enumerate([1, "p", {"x": "p"}, 2]):
            with self.subTest(index=index), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = ce.store_path(root)
                path.parent.mkdir(parents=True)
                shutil.copyfile(self.path, path)
                transition = index == 3
                args = [reader, "-IB", "-c", prelude + script, str(SCRIPTS), str(root),
                        str(index % 3), "transition" if transition else "clean"]
                with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      text=True) as child:
                    try:
                        if transition:
                            import select
                            self.assertTrue(select.select([child.stdout], [], [], 10)[0])
                            self.assertEqual(child.stdout.readline().strip(), "detected")
                            writer = sqlite3.connect(path)
                            self.addCleanup(writer.close)
                            record(writer, "q", 2)
                            self.assertGreater(Path(str(path) + "-wal").stat().st_size, 0)
                        out, _ = child.communicate("\n", timeout=10)
                    finally:
                        if child.poll() is None:
                            child.kill()
                self.assertEqual(child.returncode, 0)
                version, calls, result = json.loads(out)
                self.assertEqual(calls, 1, version)
                self.assertEqual(result, expected)
                self.assertEqual(path.read_bytes(), original)
                self.assertTrue(Path(str(path) + "-shm").exists())
                if transition:
                    writer.close()
                else:
                    self.assertEqual(Path(str(path) + "-wal").stat().st_size, 0)
