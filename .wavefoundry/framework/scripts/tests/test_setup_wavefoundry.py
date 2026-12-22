from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch


SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
SETUP_WF_PATH = SCRIPTS_ROOT / "setup_wavefoundry.py"
for _p in (str(SCRIPTS_ROOT), str(SCRIPTS_ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from record_layout_support import waves_dir  # noqa: E402
import vocabulary_profile  # noqa: E402
REVIEW_PROTOCOL_SEEDS = (
    "209-agent-harness-core.prompt.md",
    "221-code-reviewer.prompt.md",
    "239-qa-reviewer.prompt.md",
)


def _stage_review_protocol_seeds(root: Path) -> Path:
    target_seeds = root / ".wavefoundry" / "framework" / "seeds"
    target_seeds.mkdir(parents=True, exist_ok=True)
    for name in REVIEW_PROTOCOL_SEEDS:
        target_seeds.joinpath(name).write_bytes(
            (SCRIPTS_ROOT.parent / "seeds" / name).read_bytes()
        )
    shutil.copytree(
        SCRIPTS_ROOT.parent / "install" / "lifecycle-prompts",
        root
        / ".wavefoundry"
        / "framework"
        / "install"
        / "lifecycle-prompts",
        dirs_exist_ok=True,
    )
    return target_seeds


def load_setup_wavefoundry(*, real_uv_step: bool = False):
    spec = importlib.util.spec_from_file_location("setup_wavefoundry", SETUP_WF_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["setup_wavefoundry"] = mod
    spec.loader.exec_module(mod)
    if not real_uv_step:
        # Wave 22upa (22ube): the uv check probes the machine's real uv, and these tests fake
        # setup_index; the step is tested through the real module in test_setup_uv_advisory.py.
        mod._run_uv_tls_step = lambda *_args: (0, None)
    return mod


def _make_completed_process(returncode: int):
    """Build a minimal CompletedProcess-like object for subprocess.run mocking."""
    class _CP:
        def __init__(self, rc: int):
            self.returncode = rc
    return _CP(returncode)


class SetupWavefoundryTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_setup_wavefoundry()
        import setup_readiness
        stamp = patch.object(setup_readiness, "write_setup_stamp")
        self.write_setup_stamp_mock = stamp.start()
        self.addCleanup(stamp.stop)
        import memory_backfill
        gate = patch.object(
            memory_backfill,
            "sync_inventory",
            return_value={
                "run_id": "test-run",
                "state": "ready_for_index",
                "eligible_waves": 0,
            },
        )
        gate.start()
        self.addCleanup(gate.stop)
        mark = patch.object(memory_backfill, "mark_indexed", return_value=None)
        mark.start()
        self.addCleanup(mark.stop)
        # Wave 1t3ek (1t231): `ensure_run` was the one unmocked gate call — it
        # creates .wavefoundry/index/memory-state.sqlite for REAL, and the
        # `main([])` tests run against cwd, littering the working tree when the
        # suite runs from the scripts directory. Patch it, and sandbox cwd so
        # any future unmocked cwd-relative write lands in a tempdir instead of
        # the repository.
        run_gate = patch.object(memory_backfill, "ensure_run", return_value="test-run")
        run_gate.start()
        self.addCleanup(run_gate.stop)
        self._sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(self._sandbox.cleanup)
        _prev_cwd = os.getcwd()
        os.chdir(self._sandbox.name)
        self.addCleanup(os.chdir, _prev_cwd)
        # Setup refuses a root without the framework copy; the sandbox cwd
        # stands in for a repository root.
        Path(self._sandbox.name, ".wavefoundry", "framework").mkdir(parents=True)
        # Wave 1p7pm: setup `main` calls venv_bootstrap.ensure_python_resolves() after Step 1, which
        # is SIDE-EFFECTING (creates ~/.local/bin/python3 + may append to the shell rc). These tests
        # mock Step 1 to succeed, so they would reach that heal against the REAL machine — patch it to
        # a no-op so the suite never mutates the operator's box. (The real heal is exercised, safely
        # isolated into a tempdir, only in test_venv_bootstrap.py.)
        import venv_bootstrap
        heal = patch.object(venv_bootstrap, "ensure_python_resolves", return_value="ok")
        self.ensure_python_resolves_mock = heal.start()
        self.addCleanup(heal.stop)

    # --- Step 2: setup_index delegation ----------------------------------

    def test_denied_install_lock_replays_outer_setup_without_internal_flags(self):
        import errno
        import setup_commands
        import setup_requirements
        import setup_index

        target = Path("operator's checkout").resolve()
        (target / ".wavefoundry/framework").mkdir(parents=True)
        original = ["--root", str(target), "--install-host", "claude",
                    "--model-bundle=offline assets/models.zip", "--background-code"]
        stderr = io.StringIO()
        denied = PermissionError(errno.EACCES, "permission denied", "shared-install.lock")
        with patch.object(self.mod, "_load_setup_index", return_value=setup_index), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_report_setup_preflight"), \
             patch.object(self.mod, "_run_uv_tls_step", return_value=(0, None)), \
             patch.object(setup_index, "_satisfied_without_lock", return_value=False), \
             patch.object(setup_index, "_dependency_install_lock", side_effect=denied), \
             patch("model_bundle.materialize_source") as materialize, \
             redirect_stderr(stderr), self.assertRaises(SystemExit) as exit_status:
            self.mod.main(original)
        self.assertEqual(exit_status.exception.code, 2)
        materialize.assert_not_called()
        self.write_setup_stamp_mock.assert_not_called()
        message = stderr.getvalue()
        self.assertIn("shared-install.lock", message)
        self.assertIn("outside the sandbox", message)
        self.assertIn(setup_commands.setup_command(
            target, "--install-host", "claude", "--model-bundle",
            os.path.abspath("offline assets/models.zip"), "--background-code"), message)
        self.assertNotIn("--deps-only", message)
        self.assertEqual(setup_requirements.retry_command(target), setup_commands.setup_command(target))

    def test_step_1_delegates_args_to_setup_index_main(self):
        delegated: list[list[str] | None] = []

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                delegated.append(argv)
                return 0

        repo = Path(self._sandbox.name, "repo")
        (repo / ".wavefoundry" / "framework").mkdir(parents=True)
        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0):
            result = self.mod.main(["--root", str(repo), "--full"])

        self.assertEqual(result, 0)
        self.write_setup_stamp_mock.assert_called_once_with(repo.resolve())
        self.assertEqual(
            delegated,
            [
                ["--root", str(repo), "--full", "--deps-only"],
                ["--root", str(repo), "--full"],
            ],
        )

    def test_setup_consumes_host_confirmation_before_index_arguments(self):
        delegated = []

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                delegated.append(argv)
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0):
            self.assertEqual(self.mod.main(["--confirm-hosts-stopped"]), 0)
        self.assertEqual(delegated, [["--deps-only"], []])

    def test_repeated_root_uses_same_last_target_for_every_setup_stage(self):
        import setup_index
        import setup_reconciliation

        root = Path.cwd()
        first = root / "first"
        target = root / "last"
        (target / ".wavefoundry" / "framework").mkdir(parents=True)
        for args in (["--root", str(first), "--root", str(target)],
                     [f"--root={first}", "--root", str(target)],
                     ["--root", str(first), f"--root={target}"]):
            seen = []
            original_session = setup_reconciliation.session

            def session(bound_root, argv):
                seen.append(bound_root)
                return original_session(bound_root, argv)

            class FakeSetupIndex:
                @staticmethod
                def main(argv=None):
                    seen.append(Path(setup_index.parse_args(argv).root).resolve())
                    return 0

            with self.subTest(args=args), \
                 patch.object(setup_reconciliation, "session", side_effect=session), \
                 patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
                 patch.object(self.mod, "_run_render_platform_surfaces", side_effect=lambda path: seen.append(path) or 0), \
                 patch.object(self.mod, "_run_mcp_server_dry_run", side_effect=lambda path: seen.append(path) or 0):
                self.assertEqual(self.mod.main(args), 0)
            self.assertEqual(seen, [target.resolve()] * 5)
            self.assertFalse(first.exists())

    def test_foreign_upgrade_refuses_before_any_setup_write(self):
        import upgrade_lib

        root = Path.cwd()
        upgrade_lib.write_upgrade_lock(root, "old", "new", runner_protocol=2)
        upgrade_lib.update_upgrade_lock(root, current_phase="awaiting_memory_validation")
        checkpoint = root / ".wavefoundry" / upgrade_lib.UPGRADE_LOCK_FILENAME
        before = checkpoint.read_bytes()
        with patch.object(self.mod, "_provision_lifecycle_policy_if_absent") as provision, \
             patch.object(self.mod, "_run_render_platform_surfaces") as render, \
             patch.object(self.mod, "_load_setup_index") as load, redirect_stderr(io.StringIO()) as stderr:
            self.assertNotEqual(self.mod.main([]), 0)
        provision.assert_not_called()
        render.assert_not_called()
        load.assert_not_called()
        self.assertEqual(checkpoint.read_bytes(), before)
        self.assertIn("storage_setup_foreign_upgrade", stderr.getvalue())
        self.assertIn("finish the recorded upgrade", stderr.getvalue())
        self.assertNotIn("Operator-run", stderr.getvalue())
        self.assertNotIn("agents must not execute", stderr.getvalue())

    def test_abbreviated_or_unknown_options_refuse_before_setup_writes(self):
        for option in ("--graph", "--deps", "--code-o", "--docs-o", "--not-a-setup-option"):
            with self.subTest(option=option), \
                 patch.object(self.mod, "_provision_lifecycle_policy_if_absent") as provision, \
                 patch.object(self.mod, "_run_render_platform_surfaces") as render, \
                 patch.object(self.mod, "_load_setup_index") as load, \
                 redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                self.mod.main([option])
            self.assertEqual(raised.exception.code, 2)
            provision.assert_not_called()
            render.assert_not_called()
            load.assert_not_called()

    def test_partial_setup_does_not_claim_full_readiness(self):
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        for option in ("--deps-only", "--prewarm-only", "--graph-only", "--docs-only",
                       "--code-only", "--background-code", "--background-docs"):
            with self.subTest(option=option), \
                 patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
                 patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
                 patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
                 redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(self.mod.main([option]), 0)
            self.assertIn("full core readiness was not verified", stdout.getvalue())
            self.assertNotIn("harness setup complete", stdout.getvalue())
            self.assertNotIn("mark Phase 1 complete", stdout.getvalue())
            self.write_setup_stamp_mock.assert_not_called()

    def test_pending_memory_full_core_still_writes_advisory_stamp(self):
        import memory_backfill

        summary = {"run_id": "test-run", "state": "indexed", "eligible_waves": 1,
                   "remaining_waves": 0, "candidates_pending": 1}
        setup_index = Mock()
        setup_index.main.return_value = 0
        with patch.object(self.mod, "_load_setup_index", return_value=setup_index), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
             patch.object(memory_backfill, "sync_inventory", return_value=summary), \
             patch.object(memory_backfill, "reconcile_index_publication", return_value=summary), \
             redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("Historical memory:", stdout.getvalue())
        self.assertIn('"candidates_awaiting_validation": 1', stdout.getvalue())
        self.assertIn("Review memories", stdout.getvalue())
        self.write_setup_stamp_mock.assert_called_once_with(Path.cwd().resolve())

    def test_advisory_stamp_failure_does_not_fail_successful_setup(self):
        self.write_setup_stamp_mock.side_effect = OSError("read-only stamp directory")
        setup_index = Mock()
        setup_index.main.return_value = 0
        with patch.object(self.mod, "_load_setup_index", return_value=setup_index), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("advisory assessment stamp", stderr.getvalue())

    def test_reconciliation_precedes_smoke_and_completes_only_after_index_success(self):
        import setup_reconciliation

        events = []
        original_prepare = setup_reconciliation.session.prepare
        original_complete = setup_reconciliation.session.complete

        def prepare(session):
            events.append("prepare")
            original_prepare(session)

        def complete(session):
            events.append("complete")
            original_complete(session)

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                events.append("deps" if "--deps-only" in argv else "index")
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", side_effect=lambda root: events.append("smoke") or 0), \
             patch.object(setup_reconciliation.session, "prepare", prepare), \
             patch.object(setup_reconciliation.session, "complete", complete):
            self.assertEqual(self.mod.main([]), 0)
        self.assertEqual(events, ["deps", "prepare", "smoke", "index", "complete"])

    def test_storage_verification_requires_index_despite_recovered_memory_receipt(self):
        import memory_backfill
        import setup_reconciliation

        reconciliation = Mock(args=[], requires_index=True)
        reconciliation.index_args.return_value = []
        reconciliation.publication.return_value = nullcontext()
        index = Mock()
        index.main.return_value = 0
        recovered = {"state": "indexed", "eligible_waves": 1, "publication_recovered": True}
        with patch.object(setup_reconciliation, "session", return_value=nullcontext(reconciliation)), \
             patch.object(memory_backfill, "reconcile_index_publication", return_value=recovered), \
             patch.object(self.mod, "_load_setup_index", return_value=index), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0):
            self.assertEqual(self.mod.main([]), 0)
        self.assertEqual(index.main.call_count, 2)
        reconciliation.complete.assert_called_once()

    def test_index_failure_does_not_complete_storage_or_print_success(self):
        import setup_reconciliation

        reconciliation = Mock(args=[], requires_index=True)
        reconciliation.index_args.return_value = []
        reconciliation.publication.return_value = nullcontext()
        index = Mock()
        index.main.side_effect = [0, 9]
        with patch.object(setup_reconciliation, "session", return_value=nullcontext(reconciliation)), \
             patch.object(self.mod, "_load_setup_index", return_value=index), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
             redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(self.mod.main([]), 9)
        reconciliation.complete.assert_not_called()
        self.write_setup_stamp_mock.assert_not_called()
        self.assertNotIn("setup complete", stdout.getvalue())

    def test_step_2_failure_aborts_before_step_3(self):
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 5

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0) as render_mock, \
             patch.object(self.mod, "_run_mcp_server_dry_run") as dry_run_mock:
            result = self.mod.main([])

        self.assertEqual(result, 5)
        render_mock.assert_called_once_with(Path.cwd().resolve())
        dry_run_mock.assert_not_called()

    # --- Step 1: render_platform_surfaces orchestration ------------------

    def test_step_1_runs_render_platform_surfaces_before_setup_index(self):
        events: list[str] = []
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                events.append("index")
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", side_effect=lambda root: (events.append("render"), 0)[1]) as render_mock, \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0):
            result = self.mod.main([])

        self.assertEqual(result, 0)
        render_mock.assert_called_once_with(Path.cwd().resolve())
        self.assertEqual(events, ["render", "index", "index"])

    def test_step_1_failure_aborts_before_index_and_step_3(self):
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex) as index_mock, \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=3), \
             patch.object(self.mod, "_run_mcp_server_dry_run") as dry_run_mock:
            result = self.mod.main([])

        self.assertEqual(result, 3)
        index_mock.assert_not_called()
        dry_run_mock.assert_not_called()

    # --- Step 3: MCP server dry-run smoke test ---------------------------

    def test_step_3_runs_mcp_server_dry_run_after_render_succeeds(self):
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0) as dry_run_mock:
            result = self.mod.main([])

        self.assertEqual(result, 0)
        dry_run_mock.assert_called_once_with(Path.cwd().resolve())

    def test_step_3_failure_returns_non_zero(self):
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=7):
            result = self.mod.main([])

        self.assertEqual(result, 7)

    # --- Step 2b: `python` resolution heal (wave 1p7pm) ------------------

    def test_setup_calls_strict_python_preflight(self):
        """Strict canonical prerequisite validation is wired into ordinary setup."""
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0):
            result = self.mod.main([])

        self.assertEqual(result, 0)
        self.ensure_python_resolves_mock.assert_called_once_with(strict=True)

    def test_preflight_runs_even_when_later_dependency_step_fails(self):
        """Prerequisite validation precedes dependency provisioning."""
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 9

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run"):
            result = self.mod.main([])

        self.assertEqual(result, 9)
        self.ensure_python_resolves_mock.assert_called_once_with(strict=True)

    def test_step_1b_failure_aborts_before_step_2_and_3(self):
        """A missing or too-old command-line `python3` is a hard setup prerequisite failure."""
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0) as render_mock, \
             patch.object(self.mod, "_run_mcp_server_dry_run") as dry_run_mock:
            self.ensure_python_resolves_mock.side_effect = SystemExit(2)
            with self.assertRaises(SystemExit):
                self.mod.main([])

        self.ensure_python_resolves_mock.assert_called_once_with(strict=True)
        render_mock.assert_not_called()
        dry_run_mock.assert_not_called()

    def test_failed_preflight_never_enters_reconciliation_or_mutates_seeded_checkout(self):
        import setup_reconciliation
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".wavefoundry/framework").mkdir(parents=True)
            (root / ".wavefoundry/install-log.md").write_text("- [x] 2.9 complete\n")
            (root / ".mcp.json").write_text('{"command":"python3"}')
            (root / ".wavefoundry/index").mkdir()
            (root / ".wavefoundry/index/existing").write_bytes(b"keep index")
            before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with patch.object(setup_reconciliation, "session") as session, patch.object(
                self.mod.venv_bootstrap, "activate_tool_venv"
            ) as activate:
                self.ensure_python_resolves_mock.side_effect = SystemExit(2)
                with self.assertRaises(SystemExit):
                    self.mod.main(["--root", str(root)])
            session.assert_not_called()
            activate.assert_not_called()
            self.assertEqual(before, {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_setup_does_not_print_gui_fallback_guidance(self):
        """Setup must stop on the `python3 --version` prerequisite, not advertise a bypass stanza."""
        import tempfile

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        # A real (writable) root: Step 0 provisions the lifecycle policy here
        # instead of failing on the old nonexistent placeholder path.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        Path(tmp.name, ".wavefoundry", "framework").mkdir(parents=True)

        out = io.StringIO()
        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
             redirect_stdout(out):
            result = self.mod.main(["--root", tmp.name])

        self.assertEqual(result, 0)
        text = out.getvalue()
        self.assertNotIn("GUI-host note", text)
        self.assertNotIn("absolute-path form", text)
        self.assertNotIn("/.wavefoundry/venv/", text)

    # --- Helper subprocess invocations -----------------------------------

    def test_run_render_invokes_render_script_via_python(self):
        captured: list[list[str]] = []

        # Wave 1p8gu: spawns route through subprocess_util.isolated_run, which adds stdin/creationflags
        # kwargs — accept **kwargs so the fake tolerates the isolation kwargs.
        def fake_run(cmd, check=False, **kwargs):
            captured.append(list(cmd))
            return _make_completed_process(0)

        with patch.object(self.mod.subprocess, "run", side_effect=fake_run):
            root = (Path.cwd() / "public-setup-target").resolve()
            rc = self.mod._run_render_platform_surfaces(root)

        self.assertEqual(rc, 0)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0], sys.executable)
        self.assertTrue(captured[0][1].endswith("render_platform_surfaces.py"))
        # Wave 1u2az: install is an operator-run orchestration, one of the two
        # paths allowed to render the MCP permission allowlist.
        self.assertEqual(
            captured[0][2:], ["--repo-root", str(root), "--include-permissions"]
        )

    def test_run_mcp_dry_run_invokes_server_with_generated_mcp_python_shape(self):
        captured: list[list[str]] = []

        def fake_run(cmd, check=False, **kwargs):
            captured.append(list(cmd))
            return _make_completed_process(0)

        with patch.object(self.mod.subprocess, "run", side_effect=fake_run):
            root = (Path.cwd() / "external-target").resolve()
            rc = self.mod._run_mcp_server_dry_run(root)

        self.assertEqual(rc, 0)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0], "python3")
        self.assertTrue(captured[0][1].endswith("server.py"))
        self.assertIn("--root", captured[0])
        self.assertEqual(captured[0][captured[0].index("--root") + 1], str(root))
        self.assertIn("--dry-run", captured[0])

    def test_success_message_requires_fresh_agent_session(self):
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        out = io.StringIO()
        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
             redirect_stdout(out):
            result = self.mod.main([])

        self.assertEqual(result, 0)
        text = out.getvalue()
        self.assertIn("fully quit and reopen your AI agent", text)
        self.assertIn("start a fresh conversation", text)
        self.assertIn("Do not resume an old session", text)

    def _closing_text(self, log_text=None):
        """Wave 1zuq3: run a full setup in the sandboxed cwd with an optional install log."""
        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                return 0

        if log_text is not None:
            (Path.cwd() / ".wavefoundry").mkdir(exist_ok=True)
            (Path.cwd() / ".wavefoundry/install-log.md").write_bytes(log_text)
        out = io.StringIO()
        with patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
             redirect_stdout(out):
            self.assertEqual(self.mod.main([]), 0)
        return out.getvalue()

    INSTALL_TEXT = ("install-log.md", "Phase 2", "wf_audit_install")
    PHASE_ONE_PENDING = (
        b"## Phase 1 \xe2\x80\x94 Harness (no MCP required)\n\n"
        b"- [x] 1.1 \xe2\x80\x94 Bootstrap harness (setup_wavefoundry.py) \xe2\x80\x94 artifact: `x`\n"
        b"- [ ] 1.3 \xe2\x80\x94 STOP: instruct operator to restart agent for MCP availability (instruction)\n"
    )

    def test_rerun_without_an_install_log_gets_rerun_text(self):
        """Field report: an installed repository with no log got first-install text."""
        text = self._closing_text()
        self.assertIn("index_health()", text)
        self.assertIn("Do not resume an old session", text)
        for phrase in self.INSTALL_TEXT:
            self.assertNotIn(phrase, text)

    def test_first_install_with_phase_one_pending_keeps_install_text(self):
        text = self._closing_text(self.PHASE_ONE_PENDING)
        self.assertIn("mark Phase 1 complete in .wavefoundry/install-log.md", text)
        self.assertIn("wf_audit_install()", text)

    def test_finished_phase_one_gets_rerun_text(self):
        done = self.PHASE_ONE_PENDING.replace(b"- [ ] 1.3", b"- [x] 1.3") + (
            b"\n## Phase 2 \xe2\x80\x94 Project discovery (MCP required)\n\n"
            b"- [ ] 2.1 \xe2\x80\x94 Audit Phase 1 outputs (verify) \xe2\x80\x94 expects: ok\n"
        )
        text = self._closing_text(done)
        self.assertIn("index_health()", text)
        for phrase in self.INSTALL_TEXT:
            self.assertNotIn(phrase, text)

    def test_unparseable_or_unreadable_log_keeps_install_text(self):
        # UTF-16 with a BOM: install-log shaped, but no row survives decoding.
        utf16 = self.PHASE_ONE_PENDING.decode("utf-8").encode("utf-16")
        self.assertIn("wf_audit_install()", self._closing_text(utf16))
        import install_log_lib

        with patch.object(install_log_lib, "read_install_log", side_effect=PermissionError("denied")):
            self.assertIn("wf_audit_install()", self._closing_text())


class PublicSetupReviewProtocolIntegrationTests(unittest.TestCase):
    """Fresh public setup reconciles review carriers in the requested target."""

    def test_setup_refuses_claude_ancestor_escape_before_indexing_or_external_write(self):
        mod = load_setup_wavefoundry()
        index_called = False

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                nonlocal index_called
                index_called = True
                return 0

        with tempfile.TemporaryDirectory() as temp_dir:
            outer = Path(temp_dir)
            root = (outer / "repo").resolve()
            outside = outer / "outside"
            (root / ".wavefoundry" / "framework").mkdir(parents=True)
            outside.mkdir()
            try:
                (root / ".claude").symlink_to(outside, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"directory symlinks unavailable: {exc}")

            import memory_backfill
            with patch.object(mod, "_load_setup_index", return_value=FakeSetupIndex), \
                 patch.object(mod, "_run_mcp_server_dry_run", return_value=0), \
                 patch.object(mod.venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.object(memory_backfill, "sync_inventory", return_value={
                     "run_id": "test-run", "state": "ready_for_index", "eligible_waves": 0,
                 }), \
                 patch.object(memory_backfill, "mark_indexed", return_value=None), \
                 patch.dict(os.environ, {"WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"}, clear=False), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertNotEqual(mod.main(["--root", str(root)]), 0)

            self.assertFalse(index_called)
            self.assertEqual(list(outside.rglob("*")), [])

    def test_setup_refuses_parent_symlink_escape_before_indexing(self):
        mod = load_setup_wavefoundry()
        index_called = False

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                nonlocal index_called
                index_called = True
                return 0

        with tempfile.TemporaryDirectory() as temp_dir:
            outer = Path(temp_dir)
            root = (outer / "repo").resolve()
            outside = outer / "outside"
            (root / ".wavefoundry" / "framework").mkdir(parents=True)
            (root / "docs").mkdir()
            outside.mkdir()
            sentinel = outside / "qa-reviewer.md"
            sentinel.write_text("external sentinel\n", encoding="utf-8")
            (root / "docs" / "agents").symlink_to(outside, target_is_directory=True)

            with patch.object(mod, "_load_setup_index", return_value=FakeSetupIndex), \
                 patch.object(mod, "_run_mcp_server_dry_run", return_value=0), \
                 patch.object(mod.venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.dict(os.environ, {"WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"}, clear=False), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertNotEqual(mod.main(["--root", str(root)]), 0)

            self.assertFalse(index_called)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "external sentinel\n")

    def test_setup_refuses_dangling_native_wrapper_parent_before_indexing(self):
        mod = load_setup_wavefoundry()
        index_called = False

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                nonlocal index_called
                index_called = True
                return 0

        with tempfile.TemporaryDirectory() as temp_dir:
            outer = Path(temp_dir)
            root = (outer / "repo").resolve()
            outside = outer / "outside"
            (root / ".wavefoundry" / "framework").mkdir(parents=True)
            (root / "docs" / "agents").mkdir(parents=True)
            (root / "docs" / "agents" / "investigator.md").write_text("# Investigator\n", encoding="utf-8")
            wrapper = root / ".codex" / "skills" / "auto-guru"
            wrapper.parent.mkdir(parents=True)
            outside.mkdir()
            wrapper.symlink_to(outside, target_is_directory=True)

            with patch.object(mod, "_load_setup_index", return_value=FakeSetupIndex), \
                 patch.object(mod, "_run_mcp_server_dry_run", return_value=0), \
                 patch.object(mod.venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.dict(os.environ, {"WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"}, clear=False), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertNotEqual(mod.main(["--root", str(root)]), 0)

            self.assertFalse(index_called)
            self.assertFalse((outside / "SKILL.md").exists())

    def test_setup_root_adds_missing_protocol_preserves_extensions_and_is_idempotent(self):
        mod = load_setup_wavefoundry()
        import render_agent_surfaces as ras
        import memory_records
        observed: list[bool] = []
        historical_snapshot: bytes | None = None

        class FakeSetupIndex:
            @staticmethod
            def main(argv=None):
                observed.append((root / "docs" / "agents" / "qa-reviewer.md").is_file())
                self.assertEqual(historical.read_bytes(), historical_snapshot)
                return 0

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            (root / ".wavefoundry" / "framework").mkdir(parents=True)
            target_seeds = _stage_review_protocol_seeds(root)
            config = root / "docs" / "workflow-config.json"
            config.parent.mkdir(parents=True)
            config.write_text(
                json.dumps({"lifecycle_id_policy": {"scheme_version": "v2"}}),
                encoding="utf-8",
            )
            historical = waves_dir(root) / "abcde historical" / vocabulary_profile.RECORD_FILENAME
            historical.parent.mkdir(parents=True)
            historical.write_bytes(
                b"# Historical target wave\n\nproject-authored bytes: do not parse or rewrite\n"
            )
            historical_snapshot = historical.read_bytes()
            historical_events = historical.parent / "events.jsonl"
            historical_events.write_bytes(b'{"historical":true,"opaque":"keep"}\n')
            historical_events_snapshot = historical_events.read_bytes()
            memory_archive = root / "docs" / "agents" / "memory" / "archive" / "historic.md"
            memory_archive.parent.mkdir(parents=True)
            memory_archive.write_bytes(b"historical memory body\n")
            memory_register = root / "docs" / "agents" / "memory-archive.md"
            memory_register.write_bytes(b"# Memory Archive\n\nproject history\n")
            purge_dispositions = root / ".wavefoundry" / "memory-purge-dispositions.json"
            purge_dispositions.write_bytes(
                b'{"schema_version":1,"source_event_sha256":["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"]}\n'
            )
            memory_snapshot = {
                memory_archive: memory_archive.read_bytes(),
                memory_register: memory_register.read_bytes(),
                purge_dispositions: purge_dispositions.read_bytes(),
            }
            prompt_root = root / "docs" / "prompts"
            target = root / "docs" / "agents" / "code-reviewer.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            prefix = "# Project Code Reviewer\n\nproject-prefix\n\n"
            suffix = "\n\n## Project extension\n\n- preserve this exactly\n"
            target.write_text(
                prefix + suffix,
                encoding="utf-8",
            )
            original = target.read_bytes()
            # Under a renamed profile an install carries the manifest record the
            # render needs for the renamed paths; a no-op otherwise (2134q).
            from prompt_vocabulary_support import prime_profile_render

            prime_profile_render(root)

            with patch.object(mod, "_load_setup_index", return_value=FakeSetupIndex), \
                 patch.object(mod, "_run_mcp_server_dry_run", return_value=0), \
                 patch.object(mod.venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.object(
                     memory_records,
                     "migrate_legacy_memory_pointers",
                     wraps=memory_records.migrate_legacy_memory_pointers,
                 ) as pointer_migration, \
                 patch.dict(os.environ, {"WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"}, clear=False), \
                 redirect_stdout(io.StringIO()):
                self.assertEqual(mod.main(["--root", str(root)]), 0)
                first = target.read_bytes()
                self.assertEqual(mod.main(["--root", str(root)]), 0)

            self.assertEqual(pointer_migration.call_count, 2)

            text = first.decode("utf-8")
            self.assertTrue(first.startswith(original), "project-authored bytes must remain an exact prefix")
            self.assertEqual(
                observed,
                [True, True, True, True],
                "dependency and index passes must both see rendered carriers",
            )
            self.assertTrue(text.startswith(prefix))
            self.assertIn(suffix.strip(), text)
            self.assertIn(ras.REVIEW_PROTOCOL_MARKER_BEGIN, text)
            self.assertIn("wf_review_wave(wave_id=wave_id, phase='implementation')", text)
            self.assertIn("Independent-reference verification", text)
            self.assertIn("`independent: false`", text)
            canonical_text = target_seeds.joinpath(
                "209-agent-harness-core.prompt.md"
            ).read_text(encoding="utf-8")
            self.assertIn(
                "Independent-reference verification",
                canonical_text,
            )
            self.assertIn(
                "Implementer-authored evidence remains `independent: false`",
                canonical_text,
            )
            for name in REVIEW_PROTOCOL_SEEDS:
                self.assertEqual(
                    target_seeds.joinpath(name).read_bytes(),
                    (SCRIPTS_ROOT.parent / "seeds" / name).read_bytes(),
                )
            for rel in (
                "docs/agents/qa-reviewer.md",
                vocabulary_profile.prompt_doc("review-wave"),
                vocabulary_profile.prompt_doc("create-wave"),
                "docs/contributing/review-and-evals.md",
            ):
                created = root / rel
                self.assertTrue(created.is_file(), rel)
                created_text = created.read_text(encoding="utf-8")
                self.assertIn(ras.REVIEW_PROTOCOL_MARKER_BEGIN, created_text)
                self.assertNotIn("waveframework:", created_text)
                self.assertNotIn("wavefoundry:context-efficiency", created_text)
            self.assertIn(
                "zero unintended skips",
                (root / "docs" / "agents" / "qa-reviewer.md").read_text(encoding="utf-8"),
            )
            self.assertIn(
                "assertion that would falsify",
                (root / "docs" / "agents" / "qa-reviewer.md").read_text(encoding="utf-8"),
            )
            # Wave 1tmb2: fresh install stages the chain-aware independence
            # contract in the canonical seed and both rendered carriers.
            self.assertIn("Enforced versus declared independence", canonical_text)
            self.assertIn("`reverification_context_not_fresh`", canonical_text)
            self.assertIn("`reverification_actor_not_distinct`", canonical_text)
            for rel in (
                "docs/agents/qa-reviewer.md",
                "docs/contributing/review-and-evals.md",
            ):
                carrier_text = (root / rel).read_text(encoding="utf-8")
                self.assertIn("`reverification_context_not_fresh`", carrier_text)
                self.assertIn("`reverification_actor_not_distinct`", carrier_text)
            self.assertIn(
                "must not reverify its own",
                (root / "docs" / "agents" / "qa-reviewer.md").read_text(encoding="utf-8"),
            )
            self.assertEqual(target.read_bytes(), first)
            self.assertEqual(historical.read_bytes(), historical_snapshot)
            self.assertEqual(historical_events.read_bytes(), historical_events_snapshot)
            self.assertEqual(
                {path: path.read_bytes() for path in memory_snapshot},
                memory_snapshot,
            )
            create_text = (
                root / vocabulary_profile.prompt_doc("create-wave")
            ).read_text(encoding="utf-8")
            # declaration-check: asserts the declaration contract; creates no lifecycle state
            self.assertIn("review-evidence-source: events.jsonl", create_text)
            self.assertEqual(
                create_text.count(ras.CONTEXT_EFFICIENCY_CARRIER_MARKER_BEGIN), 1
            )
            self.assertEqual(
                create_text.count(ras.CONTEXT_EFFICIENCY_CARRIER_MARKER_END), 1
            )
            self.assertIn(ras._context_efficiency_carrier_block(), create_text)
            self.assertNotIn("review-evidence-protocol: 1", create_text)
            self.assertNotIn("```jsonl", create_text)
            for prompt_rel in (
                *(vocabulary_profile.prompt_doc(key)
                  for key in ("create-wave", "prepare-wave", "implement-wave", "review-wave", "close-wave")),
                "docs/prompts/memory-review.prompt.md",
            ):
                self.assertTrue((root / prompt_rel).is_file())
                self.assertGreater(
                    (root / prompt_rel).stat().st_size,
                    500,
                )
            self.assertIn(
                "memory_validate",
                (root / vocabulary_profile.prompt_doc("review-wave")).read_text(encoding="utf-8"),
            )
            self.assertIn(
                "memory_validate",
                (root / vocabulary_profile.prompt_doc("close-wave")).read_text(encoding="utf-8"),
            )
            self.assertIn(
                "Review memories",
                prompt_root.joinpath("memory-review.prompt.md").read_text(encoding="utf-8"),
            )
            self.assertIn(
                ".wavefoundry/logs/",
                (root / ".gitignore").read_text(encoding="utf-8"),
            )
            self.assertFalse(
                (
                    root
                    / ".wavefoundry"
                    / "locks"
                    / "producers"
                ).exists()
            )
            self.assertFalse(
                (root / ".wavefoundry" / "logs" / "context-efficiency.sqlite").exists()
            )
            self.assertFalse(
                (root / "docs" / "agents" / "investigator.md").exists(),
                "review reconciliation must run before the Investigator-availability guard",
            )
            codex_config = root / ".codex" / "config.toml"
            self.assertTrue(
                codex_config.is_file(),
                "fresh setup must render Codex MCP registration without Investigator opt-in",
            )
            self.assertIn(
                "generated by render_platform_surfaces.py",
                codex_config.read_text(encoding="utf-8"),
            )

    def test_public_setup_known_bad_unwired_renderer_is_detected_at_index_boundary(self):
        """The public-path fixture fails against the old renderer-unwired setup ordering."""

        mod = load_setup_wavefoundry()
        observed: list[bool] = []

        class DetectMissingCarrierSetupIndex:
            @staticmethod
            def main(argv=None):
                present = (root / "docs" / "agents" / "qa-reviewer.md").is_file()
                observed.append(present)
                return 0 if present else 29

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            (root / ".wavefoundry" / "framework").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / "docs" / "workflow-config.json").write_text("{}\n", encoding="utf-8")
            with patch.object(mod, "_run_render_platform_surfaces", return_value=0), \
                 patch.object(mod, "_load_setup_index", return_value=DetectMissingCarrierSetupIndex), \
                 patch.object(mod, "_run_mcp_server_dry_run", return_value=0), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                result = mod.main(["--root", str(root)])

        self.assertEqual(result, 29)
        self.assertEqual(observed, [False])


class GpuDoctorCheckTests(unittest.TestCase):
    """1p6et: `setup_wavefoundry --check` prints the GPU/provider diagnostic and skips setup;
    provider_policy.diagnostic_report() runs the bounded model-loading provider probe when one is
    supplied (not pure introspection — wave 1p9lj docstring correction) and reflects the probes."""

    def setUp(self):
        self.mod = load_setup_wavefoundry()

    def test_check_gpu_flag_short_circuits_setup(self):
        # `--check-gpu` routes to _run_gpu_check and runs NONE of the 3 setup steps. (_run_gpu_check
        # is mocked here so the test doesn't load a model; its probe behaviour is covered by
        # test_diagnostic_report_with_probe_selects_probed_provider + the live smoke.)
        flags = {"gpu": False}
        steps: list[str] = []

        def fake_gpu_check():
            flags["gpu"] = True
            return 0

        with patch.object(self.mod, "_run_gpu_check", side_effect=fake_gpu_check), \
             patch.object(self.mod, "_load_setup_index", side_effect=lambda: steps.append("setup_index")), \
             patch.object(self.mod, "_run_render_platform_surfaces", side_effect=lambda _root: (steps.append("render"), 0)[1]), \
             patch.object(self.mod, "_run_mcp_server_dry_run", side_effect=lambda _root: (steps.append("dryrun"), 0)[1]):
            rc = self.mod.main(["--check-gpu"])
        self.assertEqual(rc, 0)
        self.assertTrue(flags["gpu"])
        self.assertEqual(steps, [])  # no setup step ran — short-circuited

    def test_diagnostic_report_with_probe_selects_probed_provider(self):
        # 1p6et accuracy fix: with a probe, a probe-required provider (CoreML on Apple Silicon) is
        # CONFIRMED and selected — matching runtime — rather than falling back to CPU (the no-probe view).
        import os
        pp = self.mod._load_provider_policy()

        def fake_probe(provider, **_kw):
            return pp.ProviderProbeResult(provider, True, "probe ok")

        # Clear any setup-cached / requested provider env (can leak from other test files in the
        # shared run_tests process — select_embedding_providers short-circuits to a cached provider
        # before probing) so this test deterministically exercises the probe path.
        with patch.dict(os.environ, clear=False):
            os.environ.pop(pp.SETUP_SELECTED_ENV, None)
            os.environ.pop(pp.REQUESTED_PROVIDER_ENV, None)
            with patch.object(pp, "nvidia_gpu_present", return_value=False), \
                 patch.object(pp, "apple_silicon_present", return_value=True), \
                 patch.object(pp, "available_onnx_providers", return_value=("CoreMLExecutionProvider", "CPUExecutionProvider")), \
                 patch.object(pp, "detect_cuda12_abi_gap", return_value=None):
                report = pp.diagnostic_report(provider_probe=fake_probe)
        self.assertEqual(report["selected_provider"], "CoreMLExecutionProvider")

    def test_diagnostic_report_shape_and_reflects_probes(self):
        pp = self.mod._load_provider_policy()
        fake = pp.ProviderDecision(
            selected_provider="CUDAExecutionProvider",
            providers=("CUDAExecutionProvider", "CPUExecutionProvider"),
            available_providers=("CUDAExecutionProvider", "CPUExecutionProvider"),
            reason="cuda available",
            remediation=None,
        )
        with patch.object(pp, "nvidia_gpu_present", return_value=True), \
             patch.object(pp, "apple_silicon_present", return_value=False), \
             patch.object(pp, "available_onnx_providers", return_value=("CUDAExecutionProvider", "CPUExecutionProvider")), \
             patch.object(pp, "select_embedding_providers", return_value=fake), \
             patch.object(pp, "detect_cuda12_abi_gap", return_value=None):
            report = pp.diagnostic_report()
        self.assertTrue(report["nvidia_gpu_present"])
        self.assertFalse(report["apple_silicon_present"])
        self.assertIn("CUDAExecutionProvider", report["available_onnx_providers"])
        self.assertEqual(report["selected_provider"], "CUDAExecutionProvider")
        self.assertIsNone(report["cuda12_abi_gap"])
        self.assertIn("platform", report)
        text = pp.format_diagnostic_report(report)
        self.assertIn("would select", text)
        self.assertIn("CUDAExecutionProvider", text)

    def test_diagnostic_report_filters_remote_azure_provider(self):
        # 1p6et follow-up: AzureExecutionProvider is a remote/inert EP Wavefoundry never selects;
        # it must not appear in the diagnostic's available_onnx_providers (local backends only).
        pp = self.mod._load_provider_policy()
        with patch.object(pp, "nvidia_gpu_present", return_value=False), \
             patch.object(pp, "apple_silicon_present", return_value=True), \
             patch.object(pp, "available_onnx_providers",
                          return_value=("CoreMLExecutionProvider", "AzureExecutionProvider", "CPUExecutionProvider")), \
             patch.object(pp, "detect_cuda12_abi_gap", return_value=None):
            report = pp.diagnostic_report()
        self.assertNotIn("AzureExecutionProvider", report["available_onnx_providers"])
        self.assertIn("CoreMLExecutionProvider", report["available_onnx_providers"])
        self.assertIn("CPUExecutionProvider", report["available_onnx_providers"])


class LifecyclePolicyStepZeroTests(unittest.TestCase):
    """Wave 1p9q0 — setup Step 0 auto-provisions the lifecycle-ID policy on
    fresh repos and never touches an existing (configured) policy block."""

    def setUp(self):
        import tempfile
        self.mod = load_setup_wavefoundry()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "proj"
        (self.root / "docs").mkdir(parents=True)
        # Anchor: provisioning requires the extracted framework dir (repo-root guard).
        (self.root / ".wavefoundry" / "framework").mkdir(parents=True)
        self.cfg = self.root / "docs" / "workflow-config.json"
        self.addCleanup(self._tmp.cleanup)

    def test_absent_policy_block_is_provisioned_v2(self):
        import json
        self.cfg.write_text("{}", encoding="utf-8")
        rc = self.mod._provision_lifecycle_policy_if_absent(self.root)
        self.assertEqual(rc, 0)
        pol = json.loads(self.cfg.read_text(encoding="utf-8"))["lifecycle_id_policy"]
        self.assertEqual(pol["scheme_version"], "v2")

    def test_missing_config_file_is_provisioned_v2(self):
        import json
        rc = self.mod._provision_lifecycle_policy_if_absent(self.root)
        self.assertEqual(rc, 0)
        pol = json.loads(self.cfg.read_text(encoding="utf-8"))["lifecycle_id_policy"]
        self.assertEqual(pol["scheme_version"], "v2")

    def test_workflow_defaults_cover_required_sections_and_review_authority(self):
        import json
        import review_policy
        from wave_lint_lib.constants import WORKFLOW_REQUIRED_KEYS
        from wave_lint_lib.core_validators import check_workflow_config

        self.assertEqual(self.mod._provision_lifecycle_policy_if_absent(self.root), 0)
        self.assertEqual(self.mod._provision_workflow_defaults_if_absent(self.root), 0)
        data = json.loads(self.cfg.read_text(encoding="utf-8"))
        required = {item if isinstance(item, str) else item[0] for item in WORKFLOW_REQUIRED_KEYS}
        self.assertTrue(required.issubset(data))
        self.assertEqual(data["wave_review"], review_policy.migrate_wave_review_policy(None))
        self.assertEqual(data["factor_review_policy"]["applicable_factors"], [])
        self.assertNotIn("sensitivity", data["agent_memory"])
        self.assertEqual(check_workflow_config(self.root), [])

    def test_workflow_defaults_are_absent_only(self):
        import json

        operator_review = {"enabled": False, "delivery_mode": "universal", "custom": "keep"}
        self.cfg.write_text(json.dumps({"wave_review": operator_review}), encoding="utf-8")
        self.assertEqual(self.mod._provision_workflow_defaults_if_absent(self.root), 0)
        data = json.loads(self.cfg.read_text(encoding="utf-8"))
        self.assertEqual(data["wave_review"], operator_review)
        self.assertIn("agent_memory", data)

    def test_review_policy_carriers_are_clean_before_and_after_prompt_render(self):
        import render_agent_surfaces
        from wave_lint_lib.core_validators import check_review_policy_carriers

        self.assertEqual(self.mod._provision_lifecycle_policy_if_absent(self.root), 0)
        self.assertEqual(self.mod._provision_workflow_defaults_if_absent(self.root), 0)
        self.assertEqual(check_review_policy_carriers(self.root), [])
        prompt = self.root / "docs/prompts/upgrade-wavefoundry.prompt.md"
        prompt.parent.mkdir(parents=True, exist_ok=True)
        prompt.write_text("# Upgrade Wavefoundry\n", encoding="utf-8")
        render_agent_surfaces.render_agent_surfaces(self.root)
        self.assertEqual(check_review_policy_carriers(self.root), [])

    def test_render_repairs_overview_rewritten_after_setup(self):
        from review_policy import REVIEW_POLICY_OBLIGATION_ANCHORS
        from wave_lint_lib.core_validators import check_review_policy_carriers

        self.assertEqual(self.mod._provision_workflow_defaults_if_absent(self.root), 0)
        _stage_review_protocol_seeds(self.root)
        overview = self.root / "docs/references/project-overview.md"
        overview.parent.mkdir(parents=True)
        prose = "# Project overview\n\nProject orientation.\n"
        overview.write_text(prose, encoding="utf-8")
        command = [sys.executable, "-B", str(SCRIPTS_ROOT / "wf_cli.py"),
                   "render-surfaces", "--repo-root", str(self.root)]

        def render():
            result = subprocess.run(command, capture_output=True, text=True,
                                    env={**os.environ, "WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        render()
        self.assertIn("delivery_mode", overview.read_text(encoding="utf-8"))
        overview.write_text(prose, encoding="utf-8")
        failures = check_review_policy_carriers(self.root)
        diagnostic, = [line for line in failures if line.startswith("docs/references/project-overview.md:")]
        for anchor in REVIEW_POLICY_OBLIGATION_ANCHORS["policy"]:
            self.assertIn(repr(anchor), diagnostic)
        self.assertIn("wf render-surfaces", diagnostic)
        render()
        self.assertFalse(any(line.startswith("docs/references/project-overview.md:")
                             for line in check_review_policy_carriers(self.root)))
        self.assertIn(prose.strip(), overview.read_text(encoding="utf-8"))

    def test_workflow_defaults_refuse_corrupt_config_without_write(self):
        self.cfg.write_text("{corrupt", encoding="utf-8")
        before = self.cfg.read_bytes()
        with redirect_stdout(io.StringIO()), patch("sys.stderr", new=io.StringIO()):
            rc = self.mod._provision_workflow_defaults_if_absent(self.root)
        self.assertEqual(rc, 1)
        self.assertEqual(self.cfg.read_bytes(), before)
    def test_existing_policy_block_left_untouched(self):
        import json
        original = json.dumps({"lifecycle_id_policy": {
            "epoch_utc": "2021-03-04T00:00:00Z", "hour_offset": 0}})
        self.cfg.write_text(original, encoding="utf-8")
        rc = self.mod._provision_lifecycle_policy_if_absent(self.root)
        self.assertEqual(rc, 0)
        # Byte-identical: configured repos migrate via the upgrade pipeline, not setup.
        self.assertEqual(self.cfg.read_text(encoding="utf-8"), original)

    def test_corrupt_config_aborts_setup_before_step_one(self):
        self.cfg.write_text("{corrupt", encoding="utf-8")
        err = io.StringIO()
        import contextlib
        with contextlib.redirect_stderr(err):
            rc = self.mod._provision_lifecycle_policy_if_absent(self.root)
        self.assertEqual(rc, 1)
        self.assertEqual(self.cfg.read_text(encoding="utf-8"), "{corrupt")
        # And through main(): step 0 failure aborts before setup_index runs.
        with patch.object(self.mod, "_load_setup_index") as load_mock, \
             contextlib.redirect_stderr(io.StringIO()), \
             redirect_stdout(io.StringIO()):
            main_rc = self.mod.main(["--root", str(self.root)])
        self.assertEqual(main_rc, 1)
        load_mock.assert_not_called()

    def test_non_repo_root_is_skipped_not_provisioned(self):
        import shutil
        shutil.rmtree(self.root / ".wavefoundry")
        rc = self.mod._provision_lifecycle_policy_if_absent(self.root)
        self.assertEqual(rc, 0)
        self.assertFalse(self.cfg.exists(),
                         "must not provision a directory that is not a repo root")

    def test_resolve_setup_root_parses_both_flag_forms(self):
        self.assertEqual(self.mod._resolve_setup_root(["--root", str(self.root)]),
                         self.root.resolve())
        self.assertEqual(self.mod._resolve_setup_root([f"--root={self.root}"]),
                         self.root.resolve())

    def test_main_runs_step_zero_before_setup_index(self):
        import json
        self.cfg.write_text("{}", encoding="utf-8")
        order: list[str] = []

        class FakeSetupIndex:
            @staticmethod
            def main(argv):
                order.append(
                    "setup_deps"
                    if "--deps-only" in (argv or [])
                    else "setup_index"
                )
                return 0

        real = self.mod._provision_lifecycle_policy_if_absent
        real_defaults = self.mod._provision_workflow_defaults_if_absent

        def traced(root):
            order.append("provision")
            return real(root)

        def traced_defaults(root):
            order.append("defaults")
            return real_defaults(root)

        with patch.object(self.mod, "_provision_lifecycle_policy_if_absent", traced), \
             patch.object(self.mod, "_provision_workflow_defaults_if_absent", traced_defaults), \
             patch.object(self.mod, "_load_setup_index", return_value=FakeSetupIndex), \
             patch.object(self.mod, "_run_render_platform_surfaces", return_value=0), \
             patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0), \
             redirect_stdout(io.StringIO()):
            rc = self.mod.main(["--root", str(self.root)])
        self.assertEqual(rc, 0)
        self.assertEqual(order, ["provision", "defaults", "setup_deps", "setup_index"])
        pol = json.loads(self.cfg.read_text(encoding="utf-8"))["lifecycle_id_policy"]
        self.assertEqual(pol["scheme_version"], "v2")


class SetupRootWithoutFrameworkTests(unittest.TestCase):
    """Setup refuses a root without the framework copy before any check or write."""

    def setUp(self):
        self.mod = load_setup_wavefoundry()
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.sandbox = Path(sandbox.name).resolve()
        # Scratch HOME so no real host settings are reachable from any step.
        self.home = self.sandbox / "home"
        self.home.mkdir()
        env = patch.dict(os.environ, {"HOME": str(self.home), "USERPROFILE": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        prev_cwd = os.getcwd()
        os.chdir(self.sandbox)
        self.addCleanup(os.chdir, prev_cwd)
        import setup_readiness
        import setup_reconciliation
        import venv_bootstrap
        self.spies = {}
        for name, target, attr in (
            ("python_check", venv_bootstrap, "ensure_python_resolves"),
            ("activate", venv_bootstrap, "activate_tool_venv"),
            ("reconciliation", setup_reconciliation, "session"),
            ("stamp", setup_readiness, "write_setup_stamp"),
            ("render", self.mod, "_run_render_platform_surfaces"),
            ("server_dry_run", self.mod, "_run_mcp_server_dry_run"),
            ("setup_index", self.mod, "_load_setup_index"),
        ):
            patcher = patch.object(target, attr)
            self.spies[name] = patcher.start()
            self.addCleanup(patcher.stop)
        self.spies["render"].return_value = 0
        self.spies["server_dry_run"].return_value = 0

    @staticmethod
    def _snapshot(root: Path) -> dict[str, bytes | None]:
        return {
            str(p.relative_to(root)): (p.read_bytes() if p.is_file() else None)
            for p in sorted(root.rglob("*"))
        }

    def _run(self, root: Path) -> tuple[int, str]:
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            rc = self.mod.main(["--root", str(root)])
        return rc, err.getvalue()

    def _assert_nothing_reached(self) -> None:
        for name in ("python_check", "activate", "reconciliation", "render", "setup_index", "stamp"):
            self.spies[name].assert_not_called()

    def test_setup_refuses_an_empty_folder(self):
        root = self.sandbox / "empty"
        root.mkdir()
        rc, err = self._run(root)
        self.assertNotEqual(rc, 0)
        self.assertIn("--root", err)
        self.assertIn("not a Wavefoundry repository root", err)
        self.assertEqual(list(root.iterdir()), [])
        self._assert_nothing_reached()

    def test_setup_leaves_a_home_like_folder_unchanged(self):
        root = self.home
        (root / ".claude").mkdir()
        (root / ".claude" / "settings.json").write_text('{"permissions": {"allow": []}}\n')
        (root / ".codex").mkdir()
        (root / ".codex" / "config.toml").write_text('model = "example"\n')
        before = self._snapshot(root)
        rc, err = self._run(root)
        self.assertNotEqual(rc, 0)
        self.assertIn("--root", err)
        self.assertEqual(self._snapshot(root), before)
        self._assert_nothing_reached()

    def test_setup_refuses_a_framework_entry_that_is_a_file(self):
        root = self.sandbox / "file-entry"
        (root / ".wavefoundry").mkdir(parents=True)
        (root / ".wavefoundry" / "framework").write_text("not a directory\n")
        before = self._snapshot(root)
        rc, err = self._run(root)
        self.assertNotEqual(rc, 0)
        self.assertIn("--root", err)
        self.assertEqual(self._snapshot(root), before)
        self._assert_nothing_reached()

    def test_setup_accepts_a_linked_framework_directory(self):
        real = self.sandbox / "framework-real"
        real.mkdir()
        root = self.sandbox / "linked"
        (root / ".wavefoundry").mkdir(parents=True)
        try:
            (root / ".wavefoundry" / "framework").symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"directory links unavailable: {exc}")
        self.assertTrue(self.mod._root_has_framework(["--root", str(root)]))

    def test_check_mode_still_reports_on_a_folder_without_the_framework(self):
        import setup_readiness
        root = self.sandbox / "check-only"
        root.mkdir()
        out = io.StringIO()
        with patch("time.sleep"), redirect_stdout(out), redirect_stderr(io.StringIO()):
            rc = self.mod.main(["--check", "--json", "--root", str(root)])
        report = json.loads(out.getvalue())
        self.assertEqual(rc, setup_readiness.exit_code(report))
        self.assertEqual(report["status"], "action_required")
        self.assertIn("framework_missing", [reason["code"] for reason in report["reasons"]])
        self.assertEqual(list(root.iterdir()), [])
        self.assertEqual(list(self.home.iterdir()), [])
        self._assert_nothing_reached()


class StrayArtifactGuardTests(unittest.TestCase):
    """Wave 1t3ek (1t231): the runner-level guard turns cwd-relative test
    artifacts into a run failure instead of a working-tree surprise."""

    def _load_run_tests(self):
        scripts = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location(
            "run_tests_under_test", scripts / "run_tests.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_guard_reports_seeded_artifact(self):
        mod = self._load_run_tests()
        with tempfile.TemporaryDirectory() as tmp:
            scripts_dir = Path(tmp)
            self.assertEqual(mod.stray_artifact_paths(scripts_dir), [])
            stray = scripts_dir / ".wavefoundry" / "index" / "memory-state.sqlite"
            stray.parent.mkdir(parents=True)
            stray.write_bytes(b"seeded")
            found = mod.stray_artifact_paths(scripts_dir)
            self.assertEqual(found, [".wavefoundry/index/memory-state.sqlite"])

    def test_guard_failure_message_only_flags_new_artifacts(self):
        mod = self._load_run_tests()
        with tempfile.TemporaryDirectory() as tmp:
            scripts_dir = Path(tmp)
            stray = scripts_dir / ".wavefoundry" / "index" / "memory-state.sqlite"
            stray.parent.mkdir(parents=True)
            stray.write_bytes(b"seeded")
            with patch.object(mod, "_SCRIPT_DIR", scripts_dir):
                # Everything pre-existing: no failure.
                self.assertIsNone(
                    mod._stray_artifact_failure(mod.stray_artifact_paths(scripts_dir))
                )
                # Nothing pre-existing: the seeded artifact fails the run.
                message = mod._stray_artifact_failure([])
                self.assertIsNotNone(message)
                self.assertIn("memory-state.sqlite", message)
                self.assertIn("STRAY TEST ARTIFACTS", message)


class SetupCurrentIndexOwnerTests(unittest.TestCase):
    """Real setup completion/stamp ownership with controlled native leaves."""

    def setUp(self):
        import setup_index
        import venv_bootstrap
        from test_setup_provider_preflight import SetupProviderPreflightTests
        real_build = setup_index.build_index
        self.provider = SetupProviderPreflightTests("runTest")
        self.provider.setUp()
        self.addCleanup(self.provider.doCleanups)
        self.mod = load_setup_wavefoundry()
        self.root = self.provider.root
        (self.root / ".wavefoundry/framework").mkdir(parents=True, exist_ok=True)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod._provision_lifecycle_policy_if_absent(self.root), 0)
            self.assertEqual(self.mod._provision_workflow_defaults_if_absent(self.root), 0)
        self.provider.fixture._seed("full")
        self.before = self.provider.fixture._snapshot()
        self.provider.covered = False
        self.results = []
        self.before_build = None

        def run_indexer(root, **kwargs):
            if self.before_build is not None:
                self.before_build()
            result = self.provider.indexer.build_index(root, **kwargs)
            self.results.append((kwargs["content"], result))
            if result.get("failed"):
                raise subprocess.CalledProcessError(2, "fixture indexer")

        self.enterContext(patch.object(self.mod, "_load_setup_index", return_value=setup_index))
        self.enterContext(patch.object(self.mod, "_run_render_platform_surfaces", return_value=0))
        self.enterContext(patch.object(self.mod, "_run_mcp_server_dry_run", return_value=0))
        self.enterContext(patch.object(venv_bootstrap, "ensure_python_resolves"))
        self.enterContext(patch.object(venv_bootstrap, "activate_tool_venv"))
        self.enterContext(patch.object(setup_index, "build_index", side_effect=real_build))
        self.enterContext(patch.object(setup_index, "_run_indexer", side_effect=run_indexer))
        self.embedder = self.enterContext(patch.object(
            self.provider.indexer, "_get_embedder",
            side_effect=AssertionError("no-op setup reached embedding")))

    def run_owner(self):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            rc = self.mod.main(["--root", str(self.root)])
        self.assertEqual(self.provider.fixture._snapshot(), self.before)
        return rc, output.getvalue()

    def test_current_all_content_refreshes_real_stamp_without_preparation(self):
        import setup_readiness
        stamp_path = self.root / setup_readiness.STAMP_PATH
        stamp_path.write_text('{"sentinel":"older setup stamp"}\n')
        self.assertEqual(self.run_owner()[0], 0)
        self.assertEqual(len(self.results), 1)
        content, result = self.results[0]
        self.assertEqual(content, "all")
        self.assertTrue(result["up_to_date"])
        self.assertEqual(result["files_indexed"], 0)
        self.assertEqual(self.provider.prepared(), [])
        self.embedder.assert_not_called()
        stamp = json.loads(stamp_path.read_text())
        self.assertEqual(stamp["provenance"], "setup")
        self.assertEqual(stamp["schema_version"], setup_readiness.SCHEMA_VERSION)
        self.assertNotIn("sentinel", stamp)

    def test_precision_refusal_preserves_existing_stamp(self):
        import setup_readiness
        stamp = self.root / setup_readiness.STAMP_PATH
        before = b'{"sentinel":"previous successful setup"}\n'
        stamp.write_bytes(before)
        self.provider.gpu = []
        rc, output = self.run_owner()
        self.assertEqual(rc, 2)
        self.assertEqual(stamp.read_bytes(), before)
        self.assertEqual(self.results, [])
        self.assertEqual(self.provider.prepared(), [])
        self.embedder.assert_not_called()
        self.assertNotIn("harness setup complete", output)

    def test_late_build_refusal_after_current_plan_preserves_stamp(self):
        import setup_readiness
        stamp = self.root / setup_readiness.STAMP_PATH
        before = b'{"sentinel":"previous successful setup"}\n'
        stamp.write_bytes(before)
        self.before_build = self.provider.gpu.clear
        rc, output = self.run_owner()
        self.assertEqual(rc, 2)
        self.assertEqual(stamp.read_bytes(), before)
        self.assertEqual(len(self.results), 1)
        self.assertTrue(self.results[0][1]["failed"])
        self.assertEqual(self.provider.prepared(), [])
        self.embedder.assert_not_called()
        self.assertIn("Implicit precision conversion refused", output)



class WorkflowDefaultsLineEndingTests(unittest.TestCase):
    """Wave 244in (change 244fj) AC-1 and AC-4: provisioning workflow defaults
    keeps an existing config's line endings and creates a missing one LF,
    natively and under the Windows-write simulation."""

    setUp = LifecyclePolicyStepZeroTests.setUp

    def _quiet(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod._provision_workflow_defaults_if_absent(self.root), 0)

    def test_missing_config_is_created_lf_under_simulation(self):
        import line_ending_support

        with line_ending_support.windows_text_writes():
            self._quiet()
        data = self.cfg.read_bytes()
        self.assertIn(b"\n", data)
        self.assertNotIn(b"\r", data)

    def test_existing_config_keeps_its_endings(self):
        import line_ending_support

        before = json.dumps({"wave_review": {"enabled": False, "custom": "keep"}}, indent=2) + "\n"
        self.cfg.write_text(before, encoding="utf-8")
        self._quiet()
        after = self.cfg.read_text(encoding="utf-8")
        self.assertNotEqual(after, before)
        line_ending_support.run_matrix(
            self, lambda text: self.cfg.write_bytes(text.encode("utf-8")), self._quiet,
            self.cfg.read_bytes, before, after,
        )

if __name__ == "__main__":
    unittest.main()
