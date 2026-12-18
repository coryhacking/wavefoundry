"""Runtime policy and executable-boundary stream/count regression controls."""
from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import runtime_advisory
import wf_cli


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


class WindowsSelectionTests(unittest.TestCase):
    def setUp(self):
        import build_pack
        import render_platform_surfaces as render

        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.framework = self.root / ".wavefoundry/framework"
        self.scripts = self.framework / "scripts"
        # Install only the package entries exercised here. A source-only file must fail.
        for source, name in build_pack.collect_files(SCRIPTS.parent):
            if source.name in {
                "README.md", "011-install-wavefoundry-phase-1.prompt.md",
                "diagnose_python.ps1", "wf_cli.py", "bytecode_cache.py", "cli_stdio.py",
                "runtime_advisory.py", "venv_bootstrap.py", "setup_commands.py",
            }:
                target = self.root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        render.render_bin_launchers(self.root)
        render.render_codex_mcp_config(self.root)
        render.render_codex_hooks(self.root, notify=False)
        self.guide = (self.framework / "README.md").read_text(encoding="utf-8").split(
            "## Choose Python on Windows\n", 1)[1].split("\n## ", 1)[0]

    def test_installed_windows_notice(self):
        with patch.object(sys, "platform", "win32"), \
             patch.object(sys, "version_info", (3, 12, 9)), \
             patch.object(sys, "executable", "Store/python.exe"):
            notice = runtime_advisory.format_advisory(runtime_advisory.python_runtime_advisory())
        pointer = ".wavefoundry/framework/README.md#choose-python-on-windows"
        seed = self.framework / "seeds/011-install-wavefoundry-phase-1.prompt.md"
        self.assertIn("](../README.md#choose-python-on-windows)", seed.read_text(encoding="utf-8"))
        command = r'powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"'
        for expected in ("3.12.9", "Store/python.exe", "blocks nothing", "can keep", pointer, command):
            self.assertIn(expected, notice)
        self.assertIn(command, self.guide)
        self.assertTrue((self.scripts / "diagnose_python.ps1").is_file())
        for term in ("Legacy python.org", "Python install manager", "PYTHON_MANAGER_DEFAULT",
                     "native Windows confirmation", "pymanager list"):
            self.assertIn(term, self.guide)

    def interpreter(self, directory, version, name="python3.exe"):
        # POSIX stand-ins report their identity before forwarding the real entry argv.
        folder = self.root / directory
        folder.mkdir(exist_ok=True)
        program = folder / name
        body = "exit 17" if not version else (
            f"echo {directory}/{name}@{version}\nexec {shlex.quote(sys.executable)} -B \"$@\"")
        if version:
            # Execute the diagnostic's own -c payload with a simulated sys identity.
            prefix = (f"import sys; sys.executable='{directory}/{name}'; "
                      f"sys.version_info=({version.replace('.', ',')},0); ")
            body = ('if [ "$1" = "-I" ] && [ "$2" = "-S" ]; then\n'
                    f'  exec {shlex.quote(sys.executable)} -I -S -B -c {shlex.quote(prefix)}"$5"\n'
                    'fi\n' + body)
        program.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        program.chmod(0o755)
        if name == "python3.exe":
            (folder / "python3").symlink_to(name)
        return folder

    def launch(self, argv, path):
        return subprocess.run(argv, cwd=self.root, timeout=15, stdin=subprocess.DEVNULL,
                              env={"PATH": os.pathsep.join(map(str, path)),
                                   "WAVEFOUNDRY_TOOL_VENV": str(self.root / "empty")},
                              capture_output=True, text=True)

    @unittest.skipUnless(os.name == "posix", "POSIX simulation of Windows process selection")
    def test_rendered_callers_select_bootstrap(self):
        import tomllib

        cmd = (self.framework.parent / "bin/wf.cmd").read_text(encoding="utf-8")
        # Model cmd's PATH modifier and %* expansion, not batch parsing.
        lookup = re.search(r'for %%I in \(([^)]+)\) do set "WF_PYTHON3=%%~\$PATH:I"', cmd)
        entry = re.search(r'"%WF_PYTHON3%" "%REPO_ROOT%\\([^"]+)" %\*', cmd)
        cli = [lookup[1], entry[1].replace("\\", "/")]
        self.assertEqual(cli, ["python3.exe", ".wavefoundry/framework/scripts/wf_cli.py"])
        config = tomllib.loads((self.root / ".codex/config.toml").read_text(encoding="utf-8"))
        mcp = config["mcp_servers"]["wavefoundry"]
        hooks = json.loads((self.root / ".codex/hooks.json").read_text(encoding="utf-8"))
        stop = hooks["hooks"]["Stop"][0]["hooks"][0]["commandWindows"]
        self.assertEqual(mcp["command"], "python3")
        self.assertEqual(shlex.split(stop)[:3], ["python3", "-I", "-c"])
        # Leave the CLI dispatcher and generated hook wrapper intact. Replace only
        # downstream work so no setup, server or stop action touches the workstation.
        (self.scripts / "setup_wavefoundry.py").write_text(
            "def main(argv): print('setup', *argv)\n", encoding="utf-8")
        (self.scripts / "server.py").write_text("print('server')\n", encoding="utf-8")
        (self.scripts / "stop_coordinator.py").write_text(
            "import sys; print(*sys.argv[1:])\n", encoding="utf-8")
        callers = [
            (cli + ["--help"], "usage:"),
            (cli + ["setup", "--check", "--json"], "setup --check --json"),
            ([mcp["command"], *mcp["args"]], "server"),
            (shlex.split(stop), "codex stop"),
        ]
        store = self.interpreter("WindowsApps", "3.12")
        manager = self.interpreter("Manager", "3.14")
        # A terminal can select 3.14 while a child launched by name still sees 3.12.
        alias = self.launch(["/bin/sh", "-c",
                             "alias python3='./Manager/python3.exe'\n"
                             "python3 --version\ncommand python3 --version"], [store, manager])
        self.assertEqual(alias.returncode, 0, alias.stderr)
        self.assertEqual([s for s in alias.stdout.splitlines() if "@" in s],
                         ["Manager/python3.exe@3.14", "WindowsApps/python3.exe@3.12"])
        for path, identity in [([store, manager], "WindowsApps/python3.exe@3.12"),
                               ([manager, store], "Manager/python3.exe@3.14")]:
            for argv, marker in callers:
                with self.subTest(argv=argv, identity=identity):
                    result = self.launch(argv, path)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.splitlines()[0], identity)
                    self.assertIn(marker, result.stdout)

    @unittest.skipUnless(os.name == "posix", "POSIX simulation of PowerShell probes")
    def test_diagnostic_branches(self):
        script = (self.scripts / "diagnose_python.ps1").read_text(encoding="utf-8")
        self.assertIn("$canonical = Get-PythonProbe 'python3'", script)
        self.assertIn("if ($canonical.state -ne 'ok')", script)
        args = re.search(r"StartInfo.Arguments = '(.+)'", script)[1].replace("''", "'")
        legacy = self.interpreter("Legacy", "3.14", "python.exe")
        broken = self.interpreter("WindowsApps", None)
        good = self.interpreter("Store", "3.12")
        for path, state in [([legacy], "missing"), ([broken, legacy], "failed_exit"),
                            ([good, legacy], "ok")]:
            with self.subTest(state=state):
                with self.assertRaises(FileNotFoundError):
                    self.launch(["py.exe"], path)
                probe = ["python3.exe", *shlex.split(args)]
                if state == "missing":
                    with self.assertRaises(FileNotFoundError):
                        self.launch(probe, path)
                else:
                    result = self.launch(probe, path)
                    self.assertEqual(result.returncode, 17 if state == "failed_exit" else 0)
                    if state == "ok":
                        self.assertEqual(json.loads(result.stdout), {
                            "executable": "Store/python3.exe", "version": [3, 12]})
                        self.assertIn("may stay", self.guide)
                if state != "ok":
                    candidate = self.launch(["python.exe", *probe[1:]], path)
                    self.assertEqual(json.loads(candidate.stdout), {
                        "executable": "Legacy/python.exe", "version": [3, 14]})
                    self.assertIn("ask IT", script)
                    self.assertIn("Send IT", self.guide)
                    self.assertIn("cause as unknown", self.guide)
                self.assertIn("'" + state + "'", script)
                self.assertIn("**" + state + "**", self.guide)


class RuntimePolicyTests(unittest.TestCase):
    def test_policy_uses_executing_version_not_executable_or_path(self):
        for version in ((3, 10, 9), (3, 11, 8), (3, 12, 1), (3, 13, 0), (3, 14, 0), (4, 0, 0)):
            for executable in ("/old/python3.11", "/new/python3.13"):
                with self.subTest(version=version, executable=executable), \
                     patch.object(sys, "version_info", version), \
                     patch.object(sys, "executable", executable), \
                     patch.dict(os.environ, {"PATH": "/unrelated/python3.14"}), \
                     patch("subprocess.run", side_effect=AssertionError("runtime policy must not probe")), \
                     contextlib.redirect_stdout(io.StringIO()) as out, \
                     contextlib.redirect_stderr(io.StringIO()) as err:
                    advisory = runtime_advisory.python_runtime_advisory()
                    if version[:2] in ((3, 11), (3, 12), (3, 13)):
                        self.assertEqual(advisory["code"], "python_runtime_deprecated")
                        self.assertEqual(advisory["severity"], "warning")
                        self.assertEqual(advisory["actual_version"], ".".join(map(str, version)))
                        self.assertEqual(advisory["recommended_minimum"], "3.14")
                        self.assertIn("installed from python.org stops receiving security fixes", advisory["message"])
                        self.assertIn("blocks nothing", advisory["message"])
                        self.assertEqual(advisory["executable"], executable)
                        self.assertIn("Setup does not install Python", advisory["guidance"])
                        self.assertIn("Every project on this machine shares one tool environment", advisory["guidance"])
                        self.assertIn("upgrade the other projects first", advisory["guidance"])
                        self.assertIn(executable, runtime_advisory.format_advisory(advisory))
                    else:
                        self.assertIsNone(advisory)
                    self.assertEqual(out.getvalue(), "")
                    self.assertEqual(err.getvalue(), "")

    def test_imports_and_reload_are_silent(self):
        with patch.object(sys, "version_info", (3, 11, 9)), \
             contextlib.redirect_stdout(io.StringIO()) as out, \
             contextlib.redirect_stderr(io.StringIO()) as err:
            for _ in range(2):
                importlib.reload(runtime_advisory)
                importlib.reload(wf_cli)
                runtime_advisory.python_runtime_advisory()
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "")

    def test_cli_dispatch_and_help_warn_once_each_without_changing_payload_or_exit(self):
        for version in ((3, 11, 9), (3, 12, 2), (3, 13, 0), (3, 14, 0)):
            for argv in (["--help"], ["setup"], ["setup", "--check", "--json"], ["docs-lint"]):
                with self.subTest(version=version, argv=argv):
                    def dispatch(command, rest):
                        # Child policy reads, like health/monitor calls, never emit.
                        for _ in range(3):
                            runtime_advisory.python_runtime_advisory()
                        print('{"child":true}')
                        return 7
                    with patch.object(sys, "version_info", version), \
                         patch.object(wf_cli, "_dispatch", side_effect=dispatch), \
                         patch.object(wf_cli.venv_bootstrap, "activate_tool_venv"):
                        for _ in range(2):
                            with contextlib.redirect_stdout(io.StringIO()) as out, \
                                 contextlib.redirect_stderr(io.StringIO()) as err:
                                code = wf_cli.main(argv)
                            self.assertEqual(err.getvalue().count("Python 3.14 is recommended"), int(version[1] < 14))
                            self.assertNotIn("Python 3.14 is recommended", out.getvalue())
                            self.assertEqual(code, 0 if argv == ["--help"] else 7)
                            if code == 7:
                                self.assertEqual(json.loads(out.getvalue()), {"child": True})


class McpExecutableAdvisoryTests(unittest.TestCase):
    """Run the real runner; replace heavyweight construction with a JSON transport stub."""

    def invoke(self, version, *args, imported=False):
        driver = r'''
import importlib, json, pathlib, runpy, sys, types
scripts, root, version, imported = sys.argv[1:5]
sys.argv = [str(pathlib.Path(scripts) / 'server.py'), '--root', root, *sys.argv[5:]]
sys.path.insert(0, scripts)
sys.dont_write_bytecode = True
sys.version_info = tuple(map(int, version.split('.')))
import setup_readiness, venv_bootstrap
setup_readiness.capture_loaded_identity = lambda: {}
def assess(*args, **kwargs):
    import runtime_advisory
    return {'status': 'action_required', 'startup_blocked': False, 'actions': [],
            'reasons': [{'code': 'independent', 'message': 'independent readiness issue'}],
            'advisories': [runtime_advisory.python_runtime_advisory()]}
setup_readiness.assess_setup = assess
venv_bootstrap.activate_tool_venv = lambda **kwargs: None
venv_bootstrap.tool_venv_python = lambda: pathlib.Path(sys.executable)
sys.modules['server_impl'] = types.ModuleType('server_impl')
def trace(frame, event, arg):
    if event == 'call' and frame.f_code.co_name == 'main' and frame.f_code.co_filename.endswith('/server.py'):
        def build(root):
            frame.f_globals['_handler'] = object()
            class Transport:
                def run(self, **kwargs):
                    # Repeated assessments and imported/reloaded runner facades must stay silent.
                    for _ in range(2):
                        frame.f_globals['_assess_startup'](root)
                    import server
                    importlib.reload(server)
                    print(json.dumps({'jsonrpc': '2.0', 'id': 1, 'result': 'ok'}), flush=True)
            return Transport()
        frame.f_globals['build_server'] = build
        sys.settrace(None)
    return trace
sys.settrace(trace)
runpy.run_path(sys.argv[0], run_name='imported_runner' if imported == 'yes' else '__main__')
'''
        with tempfile.TemporaryDirectory() as root:
            return subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", driver, str(SCRIPTS), root,
                 ".".join(map(str, version)), "yes" if imported else "no", *args],
                capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL,
            )

    def test_real_executable_owns_one_notice_and_keeps_json_stdout(self):
        for version in ((3, 11, 9), (3, 12, 1), (3, 13, 0), (3, 14, 0)):
            with self.subTest(version=version):
                completed = self.invoke(version)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(json.loads(completed.stdout), {"jsonrpc": "2.0", "id": 1, "result": "ok"})
                self.assertEqual(completed.stderr.count("Python 3.14 is recommended"), int(version[1] < 14))
                self.assertIn("independent readiness issue", completed.stderr)

    def test_help_dry_run_and_imports_do_not_emit_advisory(self):
        for args, imported in ((["--help"], False), (["--dry-run"], False), ([], True)):
            with self.subTest(args=args, imported=imported):
                completed = self.invoke((3, 11, 9), *args, imported=imported)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertNotIn("Python 3.14 is recommended", completed.stderr)
                self.assertNotIn("Python 3.14 is recommended", completed.stdout)

    def test_setup_child_verification_does_not_repeat_cli_notice(self):
        import setup_wavefoundry

        def child(argv, **kwargs):
            self.assertEqual(argv[-1], "--dry-run")
            completed = self.invoke((3, 11, 9), "--dry-run")
            self.assertEqual(completed.returncode, 0, completed.stderr)
            # The real setup helper inherits the child's stderr.
            print(completed.stderr, end="", file=sys.stderr)
            return completed

        def setup_main(argv=None):
            runtime_advisory.python_runtime_advisory()
            return setup_wavefoundry._run_mcp_server_dry_run(SCRIPTS.parents[2])

        with patch.object(sys, "version_info", (3, 11, 9)), \
             patch.object(setup_wavefoundry, "main", side_effect=setup_main), \
             patch.object(setup_wavefoundry.subprocess_util, "isolated_run", side_effect=child) as spawn, \
             contextlib.redirect_stdout(io.StringIO()) as out, \
             contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(wf_cli.main(["setup"]), 0)
        spawn.assert_called_once()
        self.assertEqual(err.getvalue().count("Python 3.14 is recommended"), 1)
        self.assertIn("mcp-server --dry-run: OK", err.getvalue())
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
