"""Native qualification. This file can also run standalone against an installed checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[4] if __name__ != "__main__" else Path.cwd()
REPORT = False


def observe(case, **facts):
    if REPORT:
        print(json.dumps({"case": case, **facts}), flush=True)


def engine_version_matches(reported, required):
    return reported == required or reported.startswith(required + ".")


class QualificationVersionTests(unittest.TestCase):
    def test_engine_version_observations(self):
        self.assertFalse(engine_version_matches("5.0.10586.117", "5.1"))
        self.assertTrue(engine_version_matches("5.1.19041.1", "5.1"))
        self.assertTrue(engine_version_matches("7.4.2", "7"))
        self.assertFalse(engine_version_matches("8.0.0", "7"))


def run_launcher(root, args, env):
    # Relative command name needs no cmd quoting. The launcher's own path contains spaces.
    cmd = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
    return subprocess.run(
        [str(cmd), "/d", "/c", r".wavefoundry\bin\wf.cmd", *args], cwd=root, env=env,
        stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=30,
    )


@unittest.skipUnless(os.name == "nt", "requires native Windows process semantics")
class NativePythonDiagnosticTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="wf seeded checkout ")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.system32 = Path(os.environ["SystemRoot"]) / "System32"
        self.ps51 = self.system32 / "WindowsPowerShell/v1.0/powershell.exe"
        self.scripts = self.root / ".wavefoundry/framework/scripts"
        self.scripts.mkdir(parents=True)
        self.shim = self.root / ".wavefoundry/bin/wf.cmd"
        self.shim.parent.mkdir()
        shutil.copyfile(PROJECT / ".wavefoundry/bin/wf.cmd", self.shim)
        self.diagnostic = self.scripts / "diagnose_python.ps1"
        shutil.copyfile(PROJECT / ".wavefoundry/framework/scripts/diagnose_python.ps1", self.diagnostic)
        (self.scripts / "wf_cli.py").write_bytes(b"raise AssertionError('must not enter setup')\n")

    def diagnose(self, engine, script, env):
        result = subprocess.run(
            [str(engine), "-NoProfile", "-File", str(script), "-Json"], cwd=self.root, env=env,
            stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=45,
        )
        self.assertTrue(result.stdout.strip(), result.stderr)
        return result.returncode, json.loads(result.stdout)

    def test_missing_python_preserves_seeded_checkout_and_fails_launcher(self):
        root = self.root
        (root / ".mcp.json").write_bytes(b'{"command":"python3"}')
        (root / ".wavefoundry/install-log.md").write_bytes(b"- [x] Installation complete\n")
        (root / ".wavefoundry/index").mkdir()
        (root / ".wavefoundry/index/retained").write_bytes(b"existing index")

        def snapshot():
            return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}

        before = snapshot()
        env = dict(os.environ, PATH=str(self.system32))
        self.assertIsNone(shutil.which("python3", path=env["PATH"]))
        rc, report = self.diagnose(self.ps51, self.diagnostic, env)
        self.assertEqual(rc, 2)
        self.assertFalse(report["interpreter_ready"])
        self.assertEqual(report["probes"][0]["state"], "missing")
        self.assertEqual(report["probes"][0]["command"], "python3")
        self.assertTrue(any("ask IT" in line for line in report["next_steps"]))
        launcher = run_launcher(root, ["setup"], env)
        observe("missing", exit=launcher.returncode, stderr=launcher.stderr)
        self.assertEqual(launcher.returncode, 2, launcher.stderr)
        self.assertIn("diagnose_python.ps1", launcher.stderr)
        self.assertIn("python3", launcher.stderr)
        self.assertEqual(before, snapshot())

    def test_unstartable_and_windowsapps_alias_diagnosis(self):
        for directory, message in (("broken", "python3 could not start"), ("WindowsApps", "App execution alias")):
            with self.subTest(directory=directory):
                fake_bin = self.root / directory
                fake_bin.mkdir()
                (fake_bin / "python3.exe").write_bytes(b"invalid executable image")
                env = dict(os.environ, PATH=os.pathsep.join((str(fake_bin), str(self.system32))))
                result = run_launcher(self.root, ["setup"], env)
                observe(directory, exit=result.returncode, stderr=result.stderr)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def test_exit_and_live_launcher_replacement(self):
        released = self.shim.read_bytes()
        # A changed comment is enough to move the next cmd read back to the dispatch
        # line if the running cmd.exe resumes at the previous version's byte offset.
        dispatch = next(line for line in released.splitlines(keepends=True)
                        if line.startswith(b"python3 ") and b"wf_cli.py" in line)
        prefix = b"REM " + b"x" * (len(dispatch) - 6) + b"\r\n"
        replacement = prefix + released
        log = self.root / "calls.jsonl"
        (self.scripts / "wf_cli.py").write_bytes(
            b"import json, os, sys\nfrom pathlib import Path\n"
            b"with Path('calls.jsonl').open('a', encoding='utf-8') as out:\n"
            b"    print(json.dumps(sys.argv[1:]), file=out)\n"
            b"pending = Path('pending.cmd')\n"
            b"if pending.exists():\n"
            b"    os.replace(pending, '.wavefoundry/bin/wf.cmd')\n"
            b"sys.exit(int(sys.argv[2]))\n"
        )
        for replace in (False, True):
            for rc in (0, 37):
                with self.subTest(replace=replace, rc=rc):
                    self.shim.write_bytes(released)
                    log.unlink(missing_ok=True)
                    if replace:
                        (self.root / "pending.cmd").write_bytes(replacement)
                    args = ["upgrade", str(rc), "argument with spaces"]
                    result = run_launcher(self.root, args, os.environ.copy())
                    calls = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
                    after = self.shim.read_bytes()
                    observe("dispatch", replace=replace, expected_exit=rc, exit=result.returncode,
                            before_sha256=hashlib.sha256(released).hexdigest(),
                            after_sha256=hashlib.sha256(after).hexdigest(), calls=calls,
                            stdout=result.stdout, stderr=result.stderr)
                    self.assertEqual(after, replacement if replace else released, result.stderr)
                    self.assertEqual(calls, [args], result.stderr)
                    self.assertEqual(result.returncode, rc, result.stderr)
                    self.assertEqual(result.stderr.strip(), "")
                    self.assertEqual(result.stdout.strip(), "")

    def check_engine(self, engine, required):
        about = subprocess.run(
            [str(engine), "-NoProfile", "-Command",
             "$PSVersionTable.PSVersion.ToString(); ((ConvertFrom-Json '[3,11]')[1]).GetType().FullName"],
            capture_output=True, text=True, timeout=30, check=True,
        ).stdout.splitlines()
        observe("engine", version=about[0], json_integer_type=about[1], architecture=platform.machine())
        self.assertTrue(engine_version_matches(about[0], required),
                        f"Expected PowerShell {required}, observed {about[0]}")
        rc, report = self.diagnose(engine, self.diagnostic, os.environ.copy())
        self.assertEqual((rc, report["probes"][0]["state"]), (0, "ok"), report)
        self.assertTrue(report["interpreter_ready"])

        # Use the real child process, bounded probe, ConvertFrom-Json and classifier.
        # Substitute only the JSON producer in a temporary copy for unreachable or malformed identities.
        producer = "print(json.dumps({''version'':list(sys.version_info[:2]),''executable'':sys.executable}))"
        source = self.diagnostic.read_text("utf-8")
        self.assertEqual(source.count(producer), 1)
        fixture = self.root / "identity fixture.ps1"
        fixture.write_bytes(source.replace(producer, "import os;print(os.environ[''WF_TEST_IDENTITY''])").encode("utf-8"))
        for version, state in (([3, 11], "ok"), ([3, 10], "too_old"), ([-1, 11], "invalid_output"),
                               ([3, -1], "invalid_output"), (["3", 11], "invalid_output"),
                               ([3, 11.5], "invalid_output"), ([3, True], "invalid_output"),
                               ([3], "invalid_output"), (None, "invalid_output")):
            with self.subTest(version=version):
                identity = {"executable": "fixture.exe"}
                if version is not None:
                    identity["version"] = version
                env = dict(os.environ, WF_TEST_IDENTITY=json.dumps(identity))
                rc, report = self.diagnose(engine, fixture, env)
                self.assertEqual((rc, report["probes"][0]["state"]), (0 if state == "ok" else 2, state), report)
                self.assertEqual(report["interpreter_ready"], state == "ok")

    def test_windows_powershell_identity(self):
        self.check_engine(self.ps51, "5.1")

    def test_powershell_seven_identity(self):
        engine = shutil.which("pwsh.exe")
        if not engine:
            self.skipTest("PowerShell 7 is unavailable")
        self.check_engine(engine, "7")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Qualify the Windows launcher in a disposable checkout.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Installed project root")
    args = parser.parse_args()
    PROJECT = args.root.resolve()
    if os.name != "nt" or not shutil.which("pwsh.exe") or not shutil.which("python3.exe"):
        parser.exit(2, "Native Windows, PowerShell 7 (pwsh.exe) and a working python3.exe on PATH are required.\n")
    REPORT = True
    unittest.main(argv=[__file__], verbosity=2)
