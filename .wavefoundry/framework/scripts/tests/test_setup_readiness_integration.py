"""Public setup/startup boundaries and the shared monitor assessment contract."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
import runtime_advisory


def expected_notice():
    advisory = runtime_advisory.python_runtime_advisory()
    if advisory is not None:
        # Isolated Python can report the resolved Homebrew executable rather
        # than the parent's symlink spelling; provenance belongs to the child.
        advisory["executable"] = subprocess.check_output(
            [sys.executable, "-I", "-S", "-c", "import sys; print(sys.executable)"], text=True,
        ).strip()
    return runtime_advisory.format_advisory(advisory) + "\n" if advisory is not None else ""


def result(status="ready", *, blocked=False, signature=None):
    return {
        "schema_version": 1, "status": status, "signature": signature or {},
        "reasons": [], "actions": [], "startup_blocked": blocked,
        "limitations": [], "timings_ms": {},
    }


class CompletedParentLauncherTests(unittest.TestCase):
    def test_launcher_matches_setup_owner(self):
        import render_platform_surfaces
        import review_evidence
        import setup_ready_fixture
        import setup_readiness
        import upgrade_lib
        from test_setup_reconciliation import fail_before_preparation

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            env = setup_ready_fixture.build(root)
            render_platform_surfaces.render_bin_launchers(root)
            failed = fail_before_preparation(root)
            (root / ".wavefoundry/framework/VERSION").write_text("2.0.0")
            command = setup_readiness.repository_launcher_argv(root, "setup", "--root", str(root))

            def check(message, eligible=False):
                paths = [root / name for name in setup_readiness.OWNERSHIP_FILES]
                paths.append(root / ".wavefoundry/index/index.sqlite")
                before = [p.read_bytes() for p in paths]
                result = subprocess.run([*command, "--check", "--json"], cwd=root, env=env,
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                public = json.loads(result.stdout)
                direct = setup_ready_fixture.check(root, env)
                self.assertEqual(public["reasons"], direct["reasons"])
                self.assertEqual(public["actions"], [{"kind": "resume", "argv": command}] if eligible else [])
                reason = next(r for r in public["reasons"] if r["code"] == "recovery_pending")
                self.assertIn(message, reason["message"])
                if not eligible:
                    for relative in setup_readiness.OWNERSHIP_FILES:
                        self.assertIn(relative, reason["message"])
                self.assertEqual([p.read_bytes() for p in paths], before)

            check("recorded phase: setup_storage", eligible=True)
            with review_evidence.project_state_publication_lock(root):
                check("Wait for the publisher")
            upgrade_lib.update_upgrade_lock(root, setup_completed_parent={
                "migration_id": failed["storage_migration_id"]})
            check("Contact a maintainer")


class PublicBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.scripts = self.root / ".wavefoundry/framework/scripts"
        self.scripts.mkdir(parents=True)
        for name in ("wf_cli.py", "setup_wavefoundry.py", "server.py", "repo_root.py", "cli_stdio.py", "subprocess_util.py", "runtime_advisory.py", "bytecode_cache.py"):
            shutil.copy2(SCRIPTS / name, self.scripts / name)
        (self.scripts / "venv_bootstrap.py").write_text(
            "def activate_tool_venv(**kwargs):\n    raise AssertionError('ACTIVATION TRIPWIRE')\n"
            "def tool_venv_python():\n    raise AssertionError('VENV TRIPWIRE')\n"
        )
        (self.scripts / "server_impl.py").write_text("raise AssertionError('HEAVY IMPORT TRIPWIRE')\n")
        (self.scripts / "setup_readiness.py").write_text(
            "import json, os\n"
            "def capture_loaded_identity(): return {'launch': 'test'}\n"
            "def assess_setup(root, **kwargs):\n"
            "    return {'schema_version': 1, 'status': 'action_required', 'root': str(root), "
            "'startup_blocked': os.environ.get('TEST_BLOCKED') == '1', 'actions': [], 'reasons': []}\n"
            "def assess_setup_settled(root, *, sleep=None, notify=None, **kwargs):\n"
            "    return assess_setup(root, **kwargs)\n"
            "def format_text(result): return json.dumps(result)\n"
            "def exit_code(result): return {'ready': 0, 'action_required': 1, 'indeterminate': 2}[result['status']]\n"
            "def write_setup_stamp(root): raise AssertionError('STAMP TRIPWIRE')\n"
        )

    def invoke(self, name, *args, blocked=False):
        env = dict(os.environ, TEST_BLOCKED="1" if blocked else "0")
        return subprocess.run(
            [sys.executable, "-I", "-S", str(self.scripts / name), *args],
            capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL, env=env,
        )

    def test_dispatcher_check_precedes_activation_and_writes_nothing(self):
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        target = self.root / "target with spaces"
        target.mkdir()
        completed = self.invoke("wf_cli.py", "setup", "--check", "--json", "--root", str(target))
        self.assertEqual(completed.returncode, 1, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["root"], str(target))
        self.assertEqual(payload["status"], "action_required")
        self.assertEqual(completed.stderr, expected_notice())
        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_check_rejects_repair_flags_before_activation(self):
        for flag in ("--deps-only", "--rebuild", "--check-gpu", "--background-code", "--roo", "--check=true"):
            with self.subTest(flag=flag):
                completed = self.invoke("wf_cli.py", "setup", "--check", flag)
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertNotIn("TRIPWIRE", completed.stderr)
                self.assertEqual(completed.stdout, "")

    def test_startup_blocked_status_precedes_activation_and_heavy_imports(self):
        completed = self.invoke("server.py", "--root", str(self.root), blocked=True)
        self.assertEqual(completed.returncode, 1, completed.stderr)
        self.assertEqual(completed.stdout, "")
        notice = expected_notice()
        self.assertTrue(completed.stderr.startswith(notice))
        self.assertEqual(json.loads(completed.stderr[len(notice):])["root"], str(self.root))

    def test_startup_advisory_does_not_disable_non_index_startup(self):
        completed = self.invoke("server.py", "--root", str(self.root))
        self.assertIn("ACTIVATION TRIPWIRE", completed.stderr)
        self.assertIn('"action_required"', completed.stderr)
        self.assertEqual(completed.stdout, "")

    def test_mcp_minor_mismatch_retains_only_one_private_complete_line_for_the_target(self):
        from concurrent.futures import ThreadPoolExecutor
        for name in ("venv_bootstrap.py", "setup_commands.py", "contained_files.py"):
            shutil.copy2(SCRIPTS / name, self.scripts / name)
        target = self.root / "target"
        (target / "docs").mkdir(parents=True)
        (target / "docs/workflow-config.json").write_text("{}")
        venv = self.root / "other minor"
        launcher = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        launcher.parent.mkdir(parents=True)
        launcher.touch()
        old = f"{sys.version_info.major}.{sys.version_info.minor + 1}"
        (venv / "pyvenv.cfg").write_text(f"version = {old}.0")
        cache = target / ".wavefoundry/cache"
        trace = cache / "last-startup-failure.log"
        with patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(venv)}):
            def launch(*extra, blocked=False):
                return self.invoke("server.py", "--root", str(target), *extra, blocked=blocked)
            def verify(result, exit_code=2):
                self.assertEqual(result.returncode, exit_code, result.stderr)
                self.assertEqual(result.stdout, "")
                line = next(line for line in result.stderr.splitlines() if "was built for Python" in line)
                for value in (old, f"{sys.version_info.major}.{sys.version_info.minor}", sys.executable,
                              str(venv), str(target), "setup"):
                    self.assertIn(value, line)
                return line + "\n"
            verify(launch("--dry-run"))
            self.assertFalse(trace.exists())
            with ThreadPoolExecutor(max_workers=2) as pool:
                lines = [verify(result) for result in pool.map(lambda _: launch(), range(2))]
            self.assertIn(trace.read_text(), lines)
            self.assertLessEqual(trace.stat().st_size, 8192)
            self.assertEqual(list(cache.iterdir()), [trace])
            if os.name != "nt":
                self.assertEqual(trace.stat().st_mode & 0o777, 0o600)
            # The real startup can refuse before activation when it assessed the mismatch first.
            assessor = self.scripts / "setup_readiness.py"
            assessor.write_text(assessor.read_text().replace("'reasons': []",
                                "'reasons': [{'code':'environment_incompatible'}]"))
            trace.unlink()
            self.assertEqual(verify(launch(blocked=True), 1), trace.read_text())
            outside = self.root / "outside"
            outside.write_bytes(b"preserve")
            trace.unlink()
            os.link(outside, trace)
            verify(launch())
            self.assertTrue(trace.samefile(outside))
            self.assertEqual(outside.read_bytes(), b"preserve")
            trace.unlink()
            if os.name != "nt":
                trace.symlink_to(outside)
                verify(launch())
                self.assertTrue(trace.is_symlink())
                self.assertEqual(outside.read_bytes(), b"preserve")
                trace.unlink()
                sibling = target / "user-owned.txt"
                sibling.write_bytes(b"inside")
                trace.symlink_to(sibling)
                verify(launch())
                self.assertTrue(trace.is_symlink())
                self.assertEqual(sibling.read_bytes(), b"inside")
                trace.unlink()
                cache.rmdir()
                cache.symlink_to(self.root, target_is_directory=True)
                verify(launch())
                self.assertFalse((self.root / trace.name).exists())
                cache.unlink()
            (target / "docs/workflow-config.json").unlink()
            verify(launch())
            self.assertFalse(trace.exists())

    def test_known_bad_activation_before_check_is_detected(self):
        path = self.scripts / "setup_wavefoundry.py"
        path.write_text(path.read_text().replace(
            "import venv_bootstrap  # the single venv resolver (wave 1p7pl)",
            "import venv_bootstrap\nvenv_bootstrap.activate_tool_venv()",
        ))
        completed = self.invoke("wf_cli.py", "setup", "--check", "--json")
        self.assertIn("ACTIVATION TRIPWIRE", completed.stderr)
        self.assertEqual(completed.stdout, "")

    def test_real_venv_pth_is_not_executed_by_check(self):
        shutil.copy2(SCRIPTS / "venv_bootstrap.py", self.scripts / "venv_bootstrap.py")
        venv = self.root / "venv"
        executable = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        executable.parent.mkdir(parents=True)
        executable.touch()
        site = venv / ("Lib/site-packages" if os.name == "nt" else f"lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages")
        site.mkdir(parents=True)
        marker = self.root / "pth-executed"
        (site / "poison.pth").write_text(f"import pathlib; pathlib.Path({str(marker)!r}).touch()\n")
        (venv / "pyvenv.cfg").write_text(f"version = {sys.version_info.major}.{sys.version_info.minor}.0\n")
        with patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(venv)}):
            completed = self.invoke("wf_cli.py", "setup", "--check", "--json")
        self.assertEqual(completed.returncode, 1, completed.stderr)
        self.assertFalse(marker.exists())
        self.assertEqual(list(self.root.rglob("__pycache__")), [])


def _reset_activation_deferral():
    """Change 1zrag AC-15: clear the process-global activation deferral that an
    in-process ``setup_wavefoundry.main`` can record."""
    import setup_wavefoundry
    setup_wavefoundry.venv_bootstrap.reset_activation_deferral()
    loaded = sys.modules.get("venv_bootstrap")
    if loaded is not None and hasattr(loaded, "reset_activation_deferral"):
        loaded.reset_activation_deferral()


class SharedAssessmentTests(unittest.TestCase):
    def setUp(self):
        _reset_activation_deferral()
        self.addCleanup(_reset_activation_deferral)

    def test_fixture_cleanup_clears_a_deferral(self):
        import setup_wavefoundry
        bootstrap = setup_wavefoundry.venv_bootstrap
        with tempfile.TemporaryDirectory() as directory, \
                patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(Path(directory) / "absent")}):
            bootstrap.activate_tool_venv(allow_version_mismatch=True)
        self.assertEqual(bootstrap.activation_deferred(), "absent")
        self.doCleanups()
        self.assertIsNone(bootstrap.activation_deferred())

    def test_real_dispatcher_assessor_missing_environment_preserves_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            scripts = root / ".wavefoundry/framework/scripts"
            shutil.copytree(SCRIPTS, scripts, ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc"))
            venv = root / "empty-venv"
            site = venv / ("Lib/site-packages" if os.name == "nt" else f"lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages")
            site.mkdir(parents=True)
            marker = root / "pth-executed"
            (site / "poison.pth").write_text(f"import pathlib; pathlib.Path({str(marker)!r}).touch()\n")
            (root / "docs").mkdir()
            (root / "docs/workflow-config.json").write_text("{}")

            def census(*, bytecode_cache=True):
                # Change 1zyv1: a starting server may write the project bytecode
                # cache (runtime state, not setup state); the report-only check
                # writes nothing at all.
                return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in root.rglob("*") if p.is_file()
                        and (bytecode_cache or not p.relative_to(root).as_posix().startswith(".wavefoundry/cache/"))}

            before = census()
            driver = (
                "import runpy,sys\n"
                "def audit(event,args):\n"
                "    if event in ('socket.connect','socket.getaddrinfo'): raise AssertionError('network')\n"
                "sys.addaudithook(audit)\n"
                "try: runpy.run_path(sys.argv[1],run_name='__main__')\n"
                "except SystemExit:\n"
                "    assert not {'fastembed','onnxruntime','server_impl','setup_index'} & set(sys.modules)\n"
                "    raise\n"
            )
            # run_path leaves sys.argv[1:] intact; the dispatcher sees setup as
            # its first argument after the script path is removed here.
            driver = driver.replace("try: runpy.run_path(sys.argv[1],run_name='__main__')", "script=sys.argv.pop(1)\ntry: runpy.run_path(script,run_name='__main__')")
            completed = subprocess.run(
                [sys.executable, "-I", "-S", "-c", driver, str(scripts / "wf_cli.py"),
                 "setup", "--check", "--json", "--root", str(root)],
                capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL,
                env=dict(os.environ, WAVEFOUNDRY_TOOL_VENV=str(venv)),
            )
            self.assertEqual(completed.returncode, 1, completed.stderr)
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["status"], "action_required")
            self.assertTrue(payload["startup_blocked"])
            self.assertEqual(completed.stderr, expected_notice())
            self.assertEqual(before, census())
            self.assertFalse(marker.exists())
            startup = subprocess.run(
                [sys.executable, "-I", "-S", "-c", driver, str(scripts / "server.py"),
                 "--root", str(root)],
                capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL,
                env=dict(os.environ, WAVEFOUNDRY_TOOL_VENV=str(venv)),
            )
            self.assertEqual(startup.returncode, 1, startup.stderr)
            self.assertEqual(startup.stdout, "")
            self.assertIn("action_required", startup.stderr)
            self.assertEqual(before, census(bytecode_cache=False))

    def test_existing_monitor_tick_observes_setup_without_triggering_setup(self):
        import server_impl
        from unittest.mock import Mock

        handler = server_impl.ImplHandler.__new__(server_impl.ImplHandler)
        handler._monitor_condition = server_impl.threading.Condition()
        handler._monitors_paused = False
        handler._active_monitors = set()
        handler.root = Path.cwd()
        handler.assess_setup = Mock(return_value=result("action_required"))
        stop = Mock()
        stop.wait.side_effect = [False, True]
        thread = Mock()
        with patch.object(server_impl, "_read_monitor_config", return_value={"enabled": True}), \
             patch.object(server_impl.threading, "Event", return_value=stop), \
             patch.object(server_impl.threading, "Thread", return_value=thread) as constructor, \
             patch.object(server_impl, "_maybe_refresh_if_stale") as refresh:
            handler._start_staleness_monitor()
            constructor.call_args.kwargs["target"]()
        handler.assess_setup.assert_called_once_with()
        # The existing incremental refresher receives no assessment result or
        # repair action; its independent source-change behavior is unchanged.
        self.assertEqual(refresh.call_args.args, (handler.root,))
        self.assertEqual(set(refresh.call_args.kwargs), {"observer"})
        constructor.assert_called_once()

    def test_registered_health_returns_shared_assessment_before_monitor_snapshot(self):
        import server_impl
        from unittest.mock import Mock

        from declaration_support import RecordingFastMCP  # shared FastMCP-backed double (change 1zim4)
        registry = RecordingFastMCP()
        tools = registry.tools

        handler = Mock(root=Path(self.enterContext(tempfile.TemporaryDirectory())))
        assessment = result("indeterminate")
        with patch.object(sys, "version_info", (3, 12, 9)):
            assessment["advisories"] = [runtime_advisory.python_runtime_advisory()]
        handler.assess_setup.return_value = assessment
        calls = []
        handler.assess_setup.side_effect = lambda **kwargs: calls.append("assessment") or assessment
        handler.background_monitor_status.side_effect = lambda: calls.append("snapshot") or {"setup_readiness": assessment}
        with patch.object(server_impl, "index_health_response", return_value={"status": "ok", "data": {}}):
            server_impl.register_mcp_surface(registry, lambda: handler)
            response = tools["index_health"]()
        self.assertEqual(calls, ["assessment", "snapshot"])
        self.assertEqual(response["data"]["setup_readiness"], assessment)
        self.assertEqual(response["data"]["setup_readiness"]["advisories"][0]["actual_version"], "3.12.9")

    def test_explicit_main_argv_not_import_time_sys_argv_controls_check(self):
        import setup_readiness
        import setup_wavefoundry
        with patch.object(sys, "argv", ["unrelated", "--deps-only"]), \
             patch.object(setup_wavefoundry.venv_bootstrap, "activate_tool_venv", side_effect=AssertionError("activation")), \
             patch.object(setup_readiness, "assess_setup", return_value=result("indeterminate")) as assess, \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(setup_wavefoundry.main(["--check", "--json"]), 2)
        self.assertEqual(json.loads(output.getvalue())["status"], "indeterminate")
        assess.assert_called_once_with(Path.cwd().resolve())

    @staticmethod
    def _transient(*codes):
        found = result("indeterminate")
        found["reasons"] = [{"code": code, "message": code} for code in codes]
        return found

    def test_settled_assessment_retries_only_while_every_reason_is_transient(self):
        """Wave 1zuq3: the bounded retry upgrade cleanup already used (wave 1z1vs)."""
        import setup_readiness
        root = Path.cwd()
        cases = [
            ("transient then ready", [self._transient("inputs_changed"), result("ready")], [2.0], "ready"),
            ("persistent", [self._transient("probe_timeout")] * 6, [2.0, 5.0, 10.0], "indeterminate"),
            ("not transient", [self._transient("assessment_unproven")], [], "indeterminate"),
            ("mixed", [self._transient("inputs_changed", "assessment_unproven")], [], "indeterminate"),
            ("no reasons", [result("indeterminate")], [], "indeterminate"),
            ("action required", [result("action_required")], [], "action_required"),
        ]
        for label, planned, expected_waits, expected_status in cases:
            with self.subTest(case=label):
                waits, notified = [], []
                with patch.object(setup_readiness, "assess_setup", side_effect=list(planned)) as assess:
                    settled = setup_readiness.assess_setup_settled(
                        root, sleep=waits.append, notify=notified.append)
                self.assertEqual(settled["status"], expected_status)
                self.assertEqual(waits, expected_waits)
                self.assertEqual(notified, expected_waits)
                self.assertEqual(assess.call_count, len(expected_waits) + 1)
                for call in assess.call_args_list:
                    self.assertEqual(call.args, (root,))
                    self.assertEqual(call.kwargs, {})

    def test_setup_check_settles_a_transient_before_reporting(self):
        """Wave 1zuq3 field report: `wf setup --check` right after setup exited 2 on inputs_changed."""
        import setup_readiness
        import setup_wavefoundry
        planned = [self._transient("inputs_changed"), result("ready")]
        with patch.object(setup_readiness, "assess_setup", side_effect=planned) as assess, \
             patch("time.sleep") as sleep, \
             contextlib.redirect_stdout(io.StringIO()) as output, \
             contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(setup_wavefoundry.main(["--check", "--json"]), 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "ready")
        self.assertEqual(assess.call_count, 2)
        sleep.assert_called_once_with(2.0)
        self.assertIn("retrying in 2s", errors.getvalue())

    def test_monitor_cache_invalidation_coalescing_and_clear(self):
        import server_impl
        import setup_readiness
        handler = server_impl.ImplHandler.__new__(server_impl.ImplHandler)
        handler._monitor_condition = server_impl.threading.Condition()
        handler._monitors_paused = False
        handler._active_monitors = set()
        handler.root = Path.cwd()
        handler._setup_assessment_lock = threading.Lock()
        handler._setup_loaded_identity = {"launch": "original"}
        handler._setup_assessment_result = None
        handler._setup_assessment_signature = None
        handler._setup_notice_signature = None
        with patch.object(setup_readiness, "assessment_signature", return_value={"v": 1}) as signature, \
             patch.object(setup_readiness, "assess_setup", return_value=result("action_required")) as assess, \
             patch.object(setup_readiness, "format_text", return_value="setup status"), \
             contextlib.redirect_stderr(io.StringIO()) as stderr:
            handler.assess_setup()
            handler.assess_setup()
            self.assertEqual(assess.call_count, 1)
            self.assertEqual(stderr.getvalue().count("setup status"), 1)
            signature.return_value = {"v": 2}
            handler.assess_setup()
            self.assertEqual(assess.call_count, 2)
            self.assertEqual(stderr.getvalue().count("setup status"), 1)
            assess.return_value = result()
            handler.assess_setup(force=True)
            self.assertIsNone(handler._setup_notice_signature)
            assess.return_value = result("action_required")
            handler.assess_setup(force=True)
            self.assertEqual(stderr.getvalue().count("setup status"), 2)
            self.assertEqual(assess.call_args.kwargs["loaded_identity"], {"launch": "original"})
            assess.return_value = result("indeterminate")
            handler.assess_setup(force=True)
            count = assess.call_count
            handler.assess_setup()
            self.assertEqual(assess.call_count, count + 1, "transient unknown must retry without an input edit")
            notices = stderr.getvalue().count("setup status")
            assess.return_value = {**result("indeterminate"), "reasons": [{"code": "busy", "message": "busy"}]}
            handler.assess_setup()
            self.assertEqual(stderr.getvalue().count("setup status"), notices + 1)



class SetupNoticeWrapperTests(unittest.TestCase):
    """Wave 1z2mc: tool responses tell the agent once when setup needs the operator."""

    def setUp(self):
        import server_impl
        self.impl = server_impl
        self.handler = types.SimpleNamespace(_setup_assessment_result=None)

    def _wrap(self, **fns):
        tools = {name: types.SimpleNamespace(fn=fn) for name, fn in fns.items()}
        mcp = types.SimpleNamespace(_tool_manager=types.SimpleNamespace(_tools=tools))
        self.impl._wrap_setup_notice(mcp, lambda: self.handler)
        return tools

    @staticmethod
    def _needs(status="action_required", *, actions=None, code="dependencies_missing"):
        return {
            **result(status),
            "reasons": [{"code": code, "message": "fastembed is missing"}],
            "actions": [{"kind": "setup", "argv": ["wf", "setup"]}] if actions is None else actions,
        }

    @staticmethod
    def _codes(response):
        return [d["code"] for d in response.get("diagnostics") or []]

    def test_notice_once_per_result_and_again_for_a_new_result_or_handler(self):
        tools = self._wrap(code_read=lambda: {"status": "ok", "diagnostics": []})
        self.handler._setup_assessment_result = self._needs()
        first = tools["code_read"].fn()
        self.assertEqual(self._codes(first), ["setup_not_ready"])
        message = first["diagnostics"][0]["message"]
        self.assertIn("dependencies_missing", message)
        self.assertIn("wf setup", message)
        self.assertIn("ask before running", message)
        self.assertLessEqual(len(message), self.impl._SETUP_NOTICE_MAX_CHARS)
        self.assertEqual(self._codes(tools["code_read"].fn()), [])
        self.handler._setup_assessment_result = self._needs(code="index_missing")
        self.assertEqual(self._codes(tools["code_read"].fn()), ["setup_not_ready"])
        # A new handler (as after a reload) has not told the agent yet.
        self.handler = types.SimpleNamespace(_setup_assessment_result=self._needs(code="index_missing"))
        self.assertEqual(self._codes(tools["code_read"].fn()), ["setup_not_ready"])

    def test_required_manual_recovery_notifies_without_an_empty_retry_command(self):
        tools = self._wrap(code_read=lambda: {"status": "ok", "diagnostics": []})
        failure = self._needs(actions=[], code="recovery_pending")
        failure["reasons"][0]["message"] = "Recover a duplicate first. Remain paused without compatible inputs."
        self.handler._setup_assessment_result = failure
        notice = tools["code_read"].fn()["diagnostics"][0]
        self.assertEqual(notice["code"], "setup_not_ready")
        self.assertIn("Recover a duplicate first", notice["message"])
        self.assertNotIn("Recommended:", notice["message"])
        self.assertFalse(self.impl._setup_needs_agent_notice(self._needs(
            "indeterminate", actions=[], code="recovery_unproven")))

    def test_many_long_reasons_keep_the_command_and_the_ask_first_text(self):
        many = {**self._needs(), "reasons": [
            {"code": f"reason_{index}", "message": "x" * 150} for index in range(7)]}
        message = self.impl.setup_not_ready_diagnostic(many)["message"]
        self.assertLessEqual(len(message), self.impl._SETUP_NOTICE_MAX_CHARS)
        self.assertIn("Recommended: wf setup", message)
        self.assertTrue(message.endswith("ask before running any command."), message)

    def test_a_failed_notice_does_not_consume_the_result(self):
        tools = self._wrap(code_read=lambda: {"status": "ok", "diagnostics": []})
        self.handler._setup_assessment_result = self._needs()
        with patch.object(self.impl, "setup_not_ready_diagnostic", side_effect=ValueError("bad")):
            self.assertEqual(self._codes(tools["code_read"].fn()), [])
        self.assertEqual(self._codes(tools["code_read"].fn()), ["setup_not_ready"])

    def test_only_results_with_an_action_notify(self):
        tools = self._wrap(code_read=lambda: {"status": "ok", "diagnostics": []})
        for quiet in (result("ready"), {**result("indeterminate"), "reasons": [
                {"code": "observation_failed", "message": "index publication is in progress"}]}):
            with self.subTest(status=quiet["status"]):
                self.handler = types.SimpleNamespace(_setup_assessment_result=quiet)
                self.assertEqual(self._codes(tools["code_read"].fn()), [])
        # The post-upgrade restart assesses indeterminate but carries an action.
        self.handler = types.SimpleNamespace(_setup_assessment_result=self._needs(
            "indeterminate", actions=[{"kind": "restart", "argv": []}], code="loaded_code_stale"))
        response = tools["code_read"].fn()
        self.assertEqual(self._codes(response), ["setup_not_ready"])
        self.assertIn("Restart", response["diagnostics"][0]["message"])
        self.assertNotIn("..", response["diagnostics"][0]["message"])

    def test_skips_runner_async_and_index_health_tools_and_never_nests(self):
        async def wf_reload_mcp():
            return {}

        async def some_async():
            return {}

        def index_health():
            return {"status": "ok", "diagnostics": []}

        def code_read():
            return {"status": "ok", "diagnostics": []}

        tools = self._wrap(wf_reload_mcp=wf_reload_mcp, some_async=some_async,
                           index_health=index_health, code_read=code_read)
        self.assertIs(tools["wf_reload_mcp"].fn, wf_reload_mcp)
        self.assertIs(tools["some_async"].fn, some_async)
        self.assertIs(tools["index_health"].fn, index_health)
        wrapped = tools["code_read"].fn
        mcp = types.SimpleNamespace(_tool_manager=types.SimpleNamespace(_tools=tools))
        self.impl._wrap_setup_notice(mcp, lambda: self.handler)  # as on a reload
        self.assertIs(tools["code_read"].fn, wrapped)

    def test_never_changes_the_call_outcome(self):
        original = {"status": "ok", "diagnostics": [{"code": "existing"}]}
        tools = self._wrap(
            code_read=lambda: original,
            code_text=lambda: "plain text",
            code_odd=lambda: {"status": "ok", "diagnostics": "not a list"},
        )
        self.handler._setup_assessment_result = self._needs()
        response = tools["code_read"].fn()
        self.assertEqual(self._codes(response), ["existing", "setup_not_ready"])
        self.assertEqual(original["diagnostics"], [{"code": "existing"}])  # not mutated
        self.assertEqual(tools["code_text"].fn(), "plain text")
        self.assertEqual(tools["code_odd"].fn()["diagnostics"], "not a list")
        # A handler without setup state, or one that cannot be reached, is harmless.
        self.handler = types.SimpleNamespace()
        self.assertEqual(self._codes(tools["code_read"].fn()), ["existing"])
        broken = self._wrap(code_read=lambda: {"status": "ok"})
        with patch.object(self, "handler", None):
            self.assertEqual(broken["code_read"].fn(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
