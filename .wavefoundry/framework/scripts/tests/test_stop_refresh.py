"""AC-6 of 25ykg. Run the rendered Codex Stop in a Codex-only checkout."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import render_platform_surfaces as renderer  # noqa: E402

INDEXER = r"""
import atexit, os, sys, time
from pathlib import Path

root = Path(__file__).resolve().parents[3]
index = root / ".wavefoundry/index"
case = os.environ["REFRESH_CASE"]
pending = index / "reindex-pending"

def record(event):
    with (root / "events").open("a") as stream:
        print(event, file=stream)

def barrier(stage):
    record(stage)
    if case == "overlap":
        deadline = time.monotonic() + 30
        while not (root / ("release-" + stage)).exists():
            if time.monotonic() > deadline:
                record("timeout")
                sys.exit(1)
            time.sleep(.02)

def _index_build_lock_held(folder):
    assert folder == index
    if case == "busy":
        record("busy")
        return True, None
    return False, None

def record_hook_reindex_spawn(folder):
    pass

def mark_reindex_pending(folder):
    assert folder == index
    pending.touch()
    record("restored")

def project_index_inputs_stale(project):
    assert Path(project) == root
    barrier("probe")
    return {"unknown": None, "fresh": False}.get(case, True)

if __name__ == "__main__":
    assert Path.cwd() == root and sys.argv[1:] == ["--root", str(root), "--content", "all"]
    barrier("build")
    sys.exit(1 if case == "failure" else 0)
else:
    atexit.register(record, "done")
"""


class StopRefreshTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.body = self.root / renderer.STOP_BODY_REL
        self.body.parent.mkdir(parents=True)
        for name in ("stop_coordinator.py", "runtime_lock.py", "subprocess_util.py"):
            shutil.copyfile(SCRIPTS / name, self.body.with_name(name))
        self.body.with_name("indexer.py").write_text(INDEXER, encoding="utf-8")
        self.index = self.root / ".wavefoundry/index"
        self.index.mkdir()
        self.pending = self.index / "reindex-pending"
        self.events = self.root / "events"
        self.events.touch()
        self.env = dict(os.environ, WAVEFOUNDRY_HONEST_ACCOUNT="0",
                        WAVEFOUNDRY_TOOL_VENV=str(self.root / "venv"))

    def stop(self, case):
        self.env["REFRESH_CASE"] = case
        argv = shlex.split(renderer.codex_stop_command("stop"))
        self.assertEqual(argv[:3], ["python3", "-I", "-c"])
        result = subprocess.run([sys.executable, *argv[1:]], cwd=self.root, env=self.env,
                                input=b"{}", capture_output=True, timeout=8, check=True)
        self.assertEqual((result.stdout, result.stderr), (b"", b""))

    def refresh(self):
        subprocess.run([sys.executable, "-I", str(self.body), "--refresh", "codex"],
                       cwd=self.root, env=self.env, input=b"", capture_output=True,
                       timeout=5, check=True)

    def wait_for(self, event="done"):
        deadline = time.monotonic() + 8
        while event not in (events := self.events.read_text().splitlines()):
            if time.monotonic() >= deadline:
                self.fail(f"Missing {event} in {events}")
            time.sleep(.02)
        return events

    def test_refresh_decisions(self):
        cases = {
            "fresh": ["probe"],
            "unknown": ["probe"],
            "busy": ["busy"],
            "pending": ["build"],
            "failure": ["build", "restored"],
        }
        for case, expected in cases.items():
            with self.subTest(case=case):
                self.events.write_text("")
                self.pending.unlink(missing_ok=True)
                if case in ("busy", "pending", "failure"):
                    self.pending.touch()
                self.stop(case)
                self.assertEqual(self.wait_for(), expected + ["done"])
                self.assertEqual(self.pending.exists(), case in ("busy", "failure"))

    def test_abandoned_claim_retries_on_claude_and_preserves_later_edit(self):
        self.pending.touch()
        claim = self.index / "stop-refresh.inflight"
        script = self.body.with_name("subprocess_util.py")
        with script.open("a", encoding="utf-8") as stream:
            stream.write("""
original_run = isolated_run
def isolated_run(*args, **kwargs):
    import indexer, os
    if indexer.case == "crash":
        os._exit(73)
    indexer.pending.touch()
    return original_run(*args, **kwargs)
""")
        argv = [sys.executable, "-I", "-B", str(self.body)]
        crashed = subprocess.run([*argv, "--refresh", "claude"], cwd=self.root,
                                 env=dict(self.env, REFRESH_CASE="crash"), timeout=8)
        self.assertEqual(crashed.returncode, 73)
        self.assertTrue(claim.exists())
        self.assertFalse(self.pending.exists())
        subprocess.run([*argv, "claude", "stop"], cwd=self.root, input=b"{}",
                       env=dict(self.env, REFRESH_CASE="unknown"), timeout=8, check=True)
        self.assertEqual(self.wait_for(), ["build", "done"])
        self.assertFalse(claim.exists())
        self.assertTrue(self.pending.exists())

    def test_absent_index_stays_absent(self):
        self.index.rmdir()
        self.stop("absent")
        self.assertFalse(self.index.exists())
        self.assertEqual(self.events.read_text(), "")

    def test_mismatched_venv_preserves_pending(self):
        for name in ("venv_bootstrap.py", "setup_commands.py"):
            shutil.copyfile(SCRIPTS / name, self.body.with_name(name))
        with self.body.with_name("venv_bootstrap.py").open("a", encoding="utf-8") as bootstrap:
            bootstrap.write('\nimport atexit\natexit.register(lambda: Path("events").write_text('
                            'Path("events").read_text() + str(activation_deferred()) + "\\n"))\n')
        venv = self.root / "venv"
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        python.parent.mkdir(parents=True)
        python.touch()
        (venv / "pyvenv.cfg").write_text("version = 3.7.0\n")
        self.pending.touch()
        self.stop("degraded")
        self.assertEqual(self.wait_for("version_mismatch"), ["version_mismatch"])
        self.assertTrue(self.pending.exists())

    def test_stalled_probe_returns_and_overlap_skips_probe_and_build(self):
        try:
            self.stop("overlap")
            for stage in ("probe", "build"):
                self.wait_for(stage)
                self.refresh()  # Must exit while the first worker still holds the lock.
                (self.root / ("release-" + stage)).touch()
        finally:
            for stage in ("probe", "build"):
                (self.root / ("release-" + stage)).touch()
        self.assertEqual(self.wait_for(), ["probe", "build", "done"])
