from __future__ import annotations

import importlib.util
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import tomllib
import types
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import ANY, MagicMock, call, patch


SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
SETUP_INDEX_PATH = SCRIPTS_ROOT / "setup_index.py"

if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

# The RETIRED standalone graph state store's relative path. Wave 1xny6 lane L6b
# removed `index_state_store.GRAPH_STATE_STORE_RELPATH` with its last reader;
# the only code that still NAMES the file is the upgrade's pre-deletion
# inventory, so tests that stage one pin its name to that owner.
import sqlite_storage_migration as _ssm_for_retired_name  # noqa: E402
RETIRED_GRAPH_STATE_RELPATH = (
    f"{_ssm_for_retired_name.GRAPH_OUTPUT_DIRNAME}/project-graph-state.sqlite")
PYPROJECT_PATH = SCRIPTS_ROOT.parents[2] / "pyproject.toml"
READER_REQUIREMENT = f"lancedb=={_ssm_for_retired_name.LEGACY_READER_VERSION}"

FAKE_VENV_PYTHON = Path("/fake/venv/bin/python")
# Wave 1zls6: dependency installs run only through uv, so install tests name one explicitly.
FAKE_UV = Path("/fake/uv")


def load_setup_index():
    spec = importlib.util.spec_from_file_location("setup_index", SETUP_INDEX_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["setup_index"] = mod
    spec.loader.exec_module(mod)
    return mod


def load_indexer():
    indexer_path = SCRIPTS_ROOT / "indexer.py"
    spec = importlib.util.spec_from_file_location("wavefoundry_indexer", indexer_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wavefoundry_indexer"] = mod
    spec.loader.exec_module(mod)
    return mod


# Wave 1z8tr: the timed sites these tests fake now call run_with_tree_kill;
# route it back through isolated_run so the existing fakes still intercept.
_TREE_KILL_SHIM = None


def setUpModule():
    global _TREE_KILL_SHIM
    if str(SCRIPTS_ROOT) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_ROOT))
    if str(SCRIPTS_ROOT / "tests") not in sys.path:
        sys.path.insert(0, str(SCRIPTS_ROOT / "tests"))
    from tree_kill_support import ModuleShim

    _TREE_KILL_SHIM = ModuleShim()
    _TREE_KILL_SHIM.start()


def tearDownModule():
    if _TREE_KILL_SHIM is not None:
        _TREE_KILL_SHIM.stop()


class VersionAwareDependencyTests(unittest.TestCase):
    """Wave 1p95u — `_missing_in_venv` flags a dependency whose installed version violates its pin,
    not only an absent one, so a pinned version bump reaches existing installs on setup/upgrade.

    The version-logic cases run the REAL probe against the current interpreter (`sys.executable` — the
    tool venv under run_tests.py, which has `packaging` + the deps), so they exercise the actual
    subprocess probe rather than a mock. The degradation/install/chokepoint cases are mocked.
    """

    def setUp(self):
        self.mod = load_setup_index()
        self.interp = Path(sys.executable)

    def _installed(self, dist: str) -> str:
        import importlib.metadata as m
        return m.version(dist)

    def test_violated_exact_pin_flagged(self):
        # AC-1: an installed dep pinned to a version it does not match is flagged, with the full spec.
        result = self.mod._missing_in_venv(self.interp, {"apsw==999.0.0": "apsw"})
        self.assertIn("apsw==999.0.0", result)

    def test_satisfied_exact_pin_not_flagged(self):
        # AC-1/AC-2: an installed dep pinned to exactly its installed version is NOT flagged.
        spec = f"apsw=={self._installed('apsw')}"
        self.assertEqual(self.mod._missing_in_venv(self.interp, {spec: "apsw"}), [])

    def test_satisfied_range_pin_not_flagged(self):
        # AC-2: a range pin that the installed version satisfies is NOT flagged (no churn).
        self.assertEqual(
            self.mod._missing_in_venv(self.interp, {"apsw>=0.1,<9999": "apsw"}), []
        )

    def test_unpinned_present_not_flagged(self):
        # AC-2: an installed, unpinned dep keeps presence-only behavior (not flagged).
        self.assertEqual(self.mod._missing_in_venv(self.interp, {"numpy": "numpy"}), [])

    def test_unpinned_absent_flagged(self):
        # AC-2: an absent dep is still flagged (presence check preserved).
        result = self.mod._missing_in_venv(
            self.interp, {"totally-not-real-pkg-xyz": "totally_not_real_pkg_xyz"}
        )
        self.assertEqual(result, ["totally-not-real-pkg-xyz"])

    def test_unparseable_spec_degrades_to_presence_only(self):
        # AC-3: a spec `packaging` cannot parse falls back to presence-only for that dep — the present
        # package is NOT flagged and the probe never raises. This is the same fallback path taken when
        # `packaging` itself is unimportable in the venv.
        self.assertEqual(
            self.mod._missing_in_venv(self.interp, {"apsw ??? not a spec": "apsw"}), []
        )

    def test_real_required_imports_no_false_positives(self):
        # AC-5: with the REAL REQUIRED_IMPORTS and versions that satisfy every pin (incl. apsw==3.53.4.0),
        # the probe returns no false positives — guards against reinstall churn on the real dep set.
        self.assertEqual(self.mod._missing_in_venv(self.interp), [])

    def test_probe_failure_returns_all_required_keys(self):
        # AC-3: if the probe subprocess fails, degrade to "reinstall everything" rather than raise.
        with patch.object(self.mod.subprocess_util, "isolated_run",
                          return_value=MagicMock(returncode=1, stdout="")):
            result = self.mod._missing_in_venv(FAKE_VENV_PYTHON, {"apsw==3.53.4.0": "apsw"})
        self.assertEqual(result, ["apsw==3.53.4.0"])

    def test_install_deps_carries_pinned_spec(self):
        # AC-4: the flagged spec (e.g. apsw==3.53.4.0) reaches the installer command verbatim, so an
        # existing older apsw resolves to the pinned version.
        with patch("subprocess.run") as mock_run, \
                patch.object(self.mod, "_uv_bin", return_value=FAKE_UV):
            mock_run.return_value = MagicMock(returncode=0)
            with redirect_stdout(io.StringIO()):
                self.mod._install_deps(["apsw==3.53.4.0"], FAKE_VENV_PYTHON)
        cmds = [c[0][0] for c in mock_run.call_args_list]
        self.assertTrue(any("apsw==3.53.4.0" in cmd for cmd in cmds),
                        f"pinned spec not found in any install command: {cmds}")

    def test_main_calls_ensure_deps_chokepoint(self):
        # AC-6: setup_index.main runs ensure_deps on every invocation — the chokepoint the upgrade's
        # phase-4 setup_index calls ride on, so the version-aware check propagates on upgrade with no
        # upgrade wiring. Locked so a refactor can't silently drop it off the upgrade path.
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(self.mod, "ensure_deps") as mock_ensure, \
                 patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                 patch.object(self.mod, "_run_indexer"):
                with redirect_stdout(io.StringIO()):
                    rc = self.mod.main(["--root", tmp, "--graph-only"])
        self.assertEqual(rc, 0)
        mock_ensure.assert_called_once()

    def test_standard_package_surfaces_unmanaged_model_cache(self):
        """Pre-marker caches must still be told how to adopt the release-pinned model set."""
        model_bundle = types.SimpleNamespace(
            MODEL_SET_VERSION="1",
            find_local_bundle=lambda _dirs: None,
            unused_bundle_hint=lambda _root: None,
            manual_recovery_guidance=lambda **_kwargs: "Fixture manual recovery guidance",
            local_model_set_status=lambda: "unmanaged",
        )
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(sys.modules, {"model_bundle": model_bundle}), \
                 patch.object(self.mod, "ensure_deps"), \
                 patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                 patch.object(self.mod, "_run_indexer"):
                output = io.StringIO()
                with redirect_stdout(output):
                    rc = self.mod.main(["--root", tmp, "--graph-only"])
        self.assertEqual(rc, 0)
        self.assertIn("not release-pinned", output.getvalue())
        self.assertIn("wavefoundry-models asset", output.getvalue())

    def test_new_setup_materializes_discovered_model_set_for_first_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp) / "wavefoundry-models-1.zip"
            model_bundle = types.SimpleNamespace(
                MODEL_SET_VERSION="1",
                find_local_bundle=MagicMock(return_value=asset),
                materialize_source=MagicMock(
                    return_value={"model_set_version": "1", "published_components": 5}
                ),
            )
            with patch.dict(sys.modules, {"model_bundle": model_bundle}), \
                 patch.object(self.mod, "ensure_deps"), \
                 patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                 patch.object(self.mod, "_run_indexer"):
                self.assertEqual(self.mod.main(["--root", tmp, "--graph-only"]), 0)
        model_bundle.materialize_source.assert_called_once_with(
            asset, expected_model_set_version="1"
        )


class VenvBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_setup_index()

    def test_bootstrap_venv_creates_venv_when_absent(self):
        """_bootstrap_venv creates the venv when the directory does not exist.

        Wave 1p8gu: venv creation now routes through subprocess_util.isolated_run (stdin+no-window),
        which delegates to subprocess.run — so patch subprocess.run and assert on it."""
        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            with patch("pathlib.Path.exists", return_value=False):
                with patch("subprocess.run") as run:
                    run.return_value = subprocess.CompletedProcess([], 0)
                    with redirect_stdout(io.StringIO()):
                        result = self.mod._bootstrap_venv()

        run.assert_called_once()
        cmd = run.call_args[0][0]
        self.assertIn("-m", cmd)
        self.assertIn("venv", cmd)
        self.assertEqual(result, FAKE_VENV_PYTHON)

    def test_bootstrap_venv_skips_creation_when_python_exists(self):
        """_bootstrap_venv does not call venv when the Python binary already exists."""
        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            with patch("pathlib.Path.exists", return_value=True):
                with patch("subprocess.run") as run:
                    with redirect_stdout(io.StringIO()):
                        result = self.mod._bootstrap_venv()

        run.assert_not_called()
        self.assertEqual(result, FAKE_VENV_PYTHON)

    def test_bootstrap_venv_recreates_partial_venv(self):
        """_bootstrap_venv deletes and recreates a partial venv (dir exists but Python binary absent).

        Wave 1p9hk: removal now routes through _rmtree_clearing_readonly (read-only-safe) instead of
        shutil.rmtree(ignore_errors=True); after a successful removal the recreate proceeds. Uses a real
        temp dir so exists() reflects the actual removal (the new post-removal guard checks exists())."""
        with tempfile.TemporaryDirectory() as tmp:
            venv_dir = Path(tmp) / "venv"
            venv_python = venv_dir / "bin" / "python"
            venv_dir.mkdir(parents=True)  # dir exists, python binary absent → partial

            with patch.object(self.mod, "_tool_venv_python", return_value=venv_python):
                with patch("subprocess.run") as run:
                    run.return_value = subprocess.CompletedProcess([], 0)
                    with redirect_stdout(io.StringIO()):
                        result = self.mod._bootstrap_venv()

        self.assertEqual(result, venv_python)
        self.assertFalse(venv_dir.exists(), "partial venv should be removed before recreation")
        self.assertEqual(run.call_args[0][0], [sys.executable, "-m", "venv", str(venv_dir)])

    def test_bootstrap_venv_surfaces_error_when_removal_fails(self):
        """Wave 1p9hk (AC-2/AC-3): when the recreate-triggering rmtree cannot fully remove the venv
        (Windows: a .pyd/.dll held open by a running MCP host / IDE extension), _bootstrap_venv must
        raise an actionable error naming `wf setup` — NOT silently return a half-gutted venv_python
        (the old ignore_errors=True + `if not exists` gate dead-ended silently)."""
        with tempfile.TemporaryDirectory() as tmp:
            venv_dir = Path(tmp) / "venv"
            venv_python = venv_dir / "bin" / "python"
            venv_dir.mkdir(parents=True)  # partial venv: dir present, python absent

            with patch.object(self.mod, "_tool_venv_python", return_value=venv_python):
                # Simulate held-open files: the robust rmtree runs but cannot remove the directory.
                with patch.object(self.mod, "_rmtree_clearing_readonly"):  # no-op
                    with patch("subprocess.run") as run:
                        with redirect_stdout(io.StringIO()):
                            with self.assertRaises(RuntimeError) as ctx:
                                self.mod._bootstrap_venv()
        msg = str(ctx.exception)
        self.assertIn("local Wavefoundry setup launcher", msg)
        self.assertIn(str(venv_dir), msg)
        run.assert_not_called()  # never proceeds to venv creation with a broken venv

    def test_rmtree_clearing_readonly_removes_readonly_tree(self):
        """Wave 1p9hk (AC-1/AC-4): _rmtree_clearing_readonly removes a tree containing a read-only file
        (the Windows failure mode) without raising."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "tree"
            (tree / "sub").mkdir(parents=True)
            ro_file = tree / "sub" / "readonly.pyd"
            ro_file.write_text("x", encoding="utf-8")
            os.chmod(ro_file, 0o444)  # read-only
            try:
                self.mod._rmtree_clearing_readonly(tree)
            finally:
                # Best-effort restore if the removal did not complete (POSIX removes it fine).
                if ro_file.exists():
                    os.chmod(ro_file, 0o644)
            self.assertFalse(tree.exists(), "read-only tree must be fully removed")

    def test_bootstrap_venv_recreates_python_version_mismatch(self):
        """A stale tool venv built for another Python minor is deleted and recreated."""
        with tempfile.TemporaryDirectory() as tmp:
            venv_dir = Path(tmp) / "venv"
            venv_python = venv_dir / "bin" / "python"
            venv_python.parent.mkdir(parents=True)
            venv_python.write_text("", encoding="utf-8")
            other = f"{sys.version_info[0]}.{sys.version_info[1] + 1}.0"
            (venv_dir / "pyvenv.cfg").write_text(f"version = {other}\n", encoding="utf-8")

            with patch.object(self.mod, "_tool_venv_python", return_value=venv_python):
                with patch("subprocess.run") as run:
                    run.return_value = subprocess.CompletedProcess([], 0)
                    with redirect_stdout(io.StringIO()) as out:
                        result = self.mod._bootstrap_venv()

            self.assertEqual(result, venv_python)
            self.assertFalse(venv_dir.exists(), "stale venv should be removed before recreation")
            self.assertEqual(run.call_args[0][0], [sys.executable, "-m", "venv", str(venv_dir)])
            self.assertIn("was built for Python", out.getvalue())
            self.assertIn("recreating", out.getvalue())


class SetupIndexTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_setup_index()
        # Wave 1p52p: never run the REAL GPU-accel prewarm inside unit tests — it downloads the
        # Xenova FP16 reranker, pays the CoreML compile, and imports the heavy `onnx` package
        # (slow + real-hardware + protobuf/onnx import surface). `main()` calls it; the orchestration
        # tests assert on prewarm_models/build_index, not the GPU prewarm.
        _gpu = patch.object(self.mod, "_prewarm_gpu_accel")
        _gpu.start()
        self.addCleanup(_gpu.stop)
        self._real_prewarm_gpu_accel = _gpu.temp_original
        # Local setup orchestration controls must never discover a real service
        # in the operator's home. Service-qualified main/child controls live in
        # test_tensorwell_integration with a private, synthetic service fixture.
        _resident = patch.object(self.mod, "_resident_setup_embedder", return_value=None)
        _resident.start()
        self.addCleanup(_resident.stop)

    def test_fastembed_cache_dir_defaults_under_wavefoundry_cache(self):
        default_cache = Path("/tmp/home/.wavefoundry/cache/fastembed")
        with patch.object(self.mod, "FASTEMBED_CACHE_DEFAULT", default_cache):
            with patch.dict(os.environ, {}, clear=True):
                cache_dir = self.mod._fastembed_cache_dir()
        self.assertEqual(cache_dir, default_cache)

    def test_arctic_docs_model_cache_alias_resolves_lowercase_dir(self):
        # Arctic S (DOCS_MODEL/CODE_MODEL) — fastembed downloads to the lowercase
        # ``models--snowflake--…`` dir, so the offline cache resolution must include it.
        default_cache = Path("/tmp/home/.wavefoundry/cache/fastembed")
        with patch.object(self.mod, "FASTEMBED_CACHE_DEFAULT", default_cache):
            with patch.dict(os.environ, {}, clear=True):
                names = {
                    p.name
                    for p in self.mod._model_cache_dir_candidates("Snowflake/snowflake-arctic-embed-s")
                }
        self.assertIn("models--snowflake--snowflake-arctic-embed-s", names)

    def test_ensure_deps_installs_missing_packages(self):
        """ensure_deps calls _install_deps for missing packages then rechecks."""
        with patch.object(self.mod, "_bootstrap_venv", return_value=FAKE_VENV_PYTHON):
            with patch.object(self.mod, "_missing_in_venv", return_value=["fastembed", "numpy"]), \
                    patch.object(self.mod, "_held_install_lock", return_value=contextlib.nullcontext()):
                with patch.object(self.mod, "_install_deps"):
                    with self.assertRaises(SystemExit) as raised:
                        # Second call to _missing_in_venv still returns packages → exits 2
                        self.mod.ensure_deps()
        self.assertEqual(raised.exception.code, 2)

    def test_ensure_deps_succeeds_when_all_installed(self):
        with patch.object(self.mod, "_bootstrap_venv", return_value=FAKE_VENV_PYTHON):
            with patch.object(self.mod, "_missing_in_venv", return_value=[]), \
                    patch.object(self.mod, "_held_install_lock", return_value=contextlib.nullcontext()):
                with redirect_stdout(io.StringIO()):
                    self.mod.ensure_deps()  # must not raise

    def test_ensure_deps_calls_install_with_missing_list(self):
        """ensure_deps passes the missing list from _missing_in_venv to _install_deps."""
        missing = ["fastembed", "lancedb"]
        call_count = [0]

        def missing_side_effect(venv_python, required_imports=None):
            call_count[0] += 1
            # The check under the install lock, then the check after installing (wave 1zfd9).
            return missing if call_count[0] == 1 else []

        with patch.object(self.mod, "_bootstrap_venv", return_value=FAKE_VENV_PYTHON), \
                patch.object(self.mod, "_venv_needs_bootstrap", return_value=True):
            with patch.object(self.mod, "_missing_in_venv", side_effect=missing_side_effect):
                with patch.object(self.mod, "_held_install_lock", return_value=contextlib.nullcontext()):
                    with patch.object(self.mod, "_install_deps") as mock_install:
                        with redirect_stdout(io.StringIO()):
                            self.mod.ensure_deps()

        # Wave 1p9it: ensure_deps threads root through to _install_deps (root=None here — direct call).
        mock_install.assert_called_once_with(missing, FAKE_VENV_PYTHON, None, lock=None)

    def test_install_deps_invokes_pip_via_venv_python(self):
        """_install_deps targets the venv Python (uv pip install --python), not sys.executable."""
        uv_env = {"WF_TEST_UV_INSTALL_ENV": "1"}
        with patch("subprocess.run") as mock_run, patch.object(self.mod, "_uv_bin", return_value=FAKE_UV), \
                patch.object(self.mod, "_uv_install_env", return_value=uv_env):
            mock_run.return_value = MagicMock(returncode=0)
            with redirect_stdout(io.StringIO()):
                self.mod._install_deps(["fastembed", "mcp[cli]", "tree-sitter>=0.24,<0.26"], FAKE_VENV_PYTHON)

        cmd = mock_run.call_args[0][0]
        self.assertEqual(cmd[:3], [str(FAKE_UV), "pip", "install"])
        # The 21-day package-age guard is on the setup install (wave 1zls6): a date-shaped cutoff.
        self.assertIn("--exclude-newer", cmd)
        self.assertRegex(cmd[cmd.index("--exclude-newer") + 1], r"^\d{4}-\d{2}-\d{2}")
        # The uv child gets uv's TLS environment, not pip's.
        self.assertEqual(mock_run.call_args.kwargs["env"].get("WF_TEST_UV_INSTALL_ENV"), "1")
        # Absolute (wave 1zicq): installs run from the tool-venv base.
        self.assertEqual(cmd[cmd.index("--python") + 1], os.path.abspath(FAKE_VENV_PYTHON))
        # Raw dep strings passed to subprocess — no shell quoting
        self.assertIn("fastembed", cmd)
        self.assertIn("mcp[cli]", cmd)
        self.assertIn("tree-sitter>=0.24,<0.26", cmd)
        # Shell-quoted forms must NOT appear in the subprocess cmd
        self.assertNotIn('"mcp[cli]"', cmd)
        self.assertNotIn('"tree-sitter>=0.24,<0.26"', cmd)
        # Must not use sys.executable
        self.assertNotEqual(cmd[cmd.index("--python") + 1], sys.executable)

    def test_install_deps_does_not_use_break_system_packages(self):
        """_install_deps never passes --break-system-packages."""
        with patch("subprocess.run") as mock_run, patch.object(self.mod, "_uv_bin", return_value=FAKE_UV):
            mock_run.return_value = MagicMock(returncode=1)
            with redirect_stderr(io.StringIO()):
                with redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        self.mod._install_deps(["fastembed"], FAKE_VENV_PYTHON)

        all_calls = mock_run.call_args_list
        self.assertEqual(len(all_calls), 1)
        self.assertEqual(all_calls[0][0][0][0], str(FAKE_UV))
        for c in all_calls:
            cmd = c[0][0]
            self.assertNotIn("--break-system-packages", cmd)

    def test_install_deps_exits_on_pip_failure(self):
        err = io.StringIO()
        with patch("subprocess.run") as mock_run, patch.object(self.mod, "_uv_bin", return_value=FAKE_UV):
            mock_run.return_value = MagicMock(returncode=1)
            with redirect_stderr(err):
                with redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as raised:
                        self.mod._install_deps(["fastembed"], FAKE_VENV_PYTHON)
        self.assertEqual(raised.exception.code, 2)
        mock_run.assert_called_once()
        self.assertEqual(mock_run.call_args[0][0][0], str(FAKE_UV))
        # Wave 1zls6: uv is the only dependency installer, so the failure names it.
        self.assertIn("uv install failed (exit 1)", err.getvalue())
        self.assertIn("do not install the dependencies with pip by hand", err.getvalue())
        self.assertNotIn("install manually", err.getvalue())

    def _make_popen_mock(self, returncode: int = 0, lines: list[str] | None = None) -> MagicMock:
        proc = MagicMock()
        proc.returncode = returncode
        proc.stdout = iter(lines or [])
        proc.wait.return_value = None
        return proc

    def test_build_index_uses_venv_python(self):
        root = Path("/tmp/wavefoundry-test-root")

        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            with patch("subprocess.Popen", return_value=self._make_popen_mock()) as popen_mock:
                with redirect_stdout(io.StringIO()):
                    self.mod.build_index(
                        root,
                        full=True,
                        include_code=True,
                        verbose=True,
                        include_tests=True,
                        include_generated=True,
                    )

        calls = [c.args[0] for c in popen_mock.call_args_list]
        self.assertEqual(len(calls), 1)
        cmd = calls[0]
        self.assertEqual(cmd[0], str(FAKE_VENV_PYTHON))
        self.assertNotEqual(cmd[0], sys.executable)
        self.assertIn(str(SCRIPTS_ROOT / "indexer.py"), cmd)
        self.assertIn("--content", cmd)
        self.assertIn("all", cmd)
        self.assertIn("--include-tests", cmd)
        self.assertIn("--include-generated", cmd)
        self.assertIn("--full", cmd)
        self.assertIn("--verbose", cmd)
        self.assertNotIn("--project-include-prefix", cmd)

    def test_main_never_forwards_project_include_prefixes_in_any_mode(self):
        """Change 2038p AC-1: setup launches the indexer bare on every path, so the
        indexer resolves include prefixes from workflow config exactly as the
        incremental launchers do. A forwarded override made framework tests
        docs-eligible under setup only. The detached background child argv is
        checked too (it re-enters setup with --code-only or --docs-only)."""
        model_bundle = types.SimpleNamespace(
            find_local_bundle=lambda _dirs: None,
            unused_bundle_hint=lambda _root: None,
            manual_recovery_guidance=lambda **_kwargs: "Fixture manual recovery guidance",
            local_model_set_status=lambda: "current",
            attest_online_cache=lambda: False,
        )
        modes = {
            "default": [],
            "docs-only": ["--docs-only"],
            "code-only": ["--code-only"],
            "graph-only": ["--graph-only"],
            "background-code": ["--background-code"],
            "background-docs": ["--background-docs"],
        }
        for label, flags in modes.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "docs").mkdir()
                (root / "docs" / "workflow-config.json").write_text(json.dumps({"indexing": {
                    "project_include_prefixes": {
                        "docs": ["docs/external"],
                        "code": [".wavefoundry/framework/scripts", "vendor/docs"],
                    }}}), encoding="utf-8")
                background = MagicMock(pid=4242)
                out = io.StringIO()
                with patch.dict(sys.modules, {"model_bundle": model_bundle}), \
                     patch.object(self.mod, "ensure_deps"), \
                     patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                     patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON), \
                     patch.object(self.mod, "_indexer_models", return_value=[]), \
                     patch.object(self.mod, "prewarm_models"), \
                     patch.object(self.mod, "report_embedding_provider_decision"), \
                     patch.object(self.mod, "_prewarm_gpu_accel", return_value=[]), \
                     patch.object(self.mod, "_optimize_after_build"), \
                     patch.object(self.mod.subprocess_util, "isolated_popen",
                                  return_value=background) as spawn, \
                     patch("subprocess.Popen", return_value=self._make_popen_mock()) as popen_mock, \
                     redirect_stdout(out), redirect_stderr(io.StringIO()):
                    rc = self.mod.main(["--root", tmp, *flags])
                self.assertEqual(rc, 0)
                indexer_argvs = [c.args[0] for c in popen_mock.call_args_list]
                child_argvs = [c.args[0] for c in spawn.call_args_list]
                self.assertEqual(len(indexer_argvs), 1, indexer_argvs)
                self.assertEqual(len(child_argvs), 1 if label.startswith("background") else 0)
                for cmd in indexer_argvs + child_argvs:
                    self.assertNotIn("--project-include-prefix", cmd)
                    self.assertNotIn(".wavefoundry/framework/scripts", cmd)
                    self.assertNotIn("docs/external", cmd)
                # The informational policy line stays, read through the shared reader.
                self.assertIn("Workflow policy: project include-prefixes enabled", out.getvalue())

    def test_run_indexer_lock_busy_prints_friendly_message(self):
        root = Path("/tmp/wavefoundry-test-root")
        lock_line = (
            "build_index: Another index build is already running for /tmp/wavefoundry-test-root/.wavefoundry/index; "
            "lock file busy: /tmp/wavefoundry-test-root/.wavefoundry/index/index-build.lock\n"
        )
        proc = self._make_popen_mock(returncode=1, lines=[lock_line])

        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            with patch("subprocess.Popen", return_value=proc) as popen_mock:
                stdout = io.StringIO()
                stderr = io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    self.mod._run_indexer(
                        root,
                        full=False,
                        content="docs",
                        verbose=False,
                        include_tests=False,
                        include_generated=False,
                    )

        popen_mock.assert_called_once()
        self.assertIn("Index update skipped:", stderr.getvalue())
        self.assertIn("lock file busy", stderr.getvalue())

    def test_tool_venv_python_default_path(self):
        """Default venv path is ~/.wavefoundry/venv."""
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_TOOL_VENV", None)
            result = self.mod._tool_venv_python()
        expected_dir = Path("~/.wavefoundry/venv").expanduser()
        self.assertEqual(result.parent.parent, expected_dir)

    def test_tool_venv_python_env_override(self):
        """WAVEFOUNDRY_TOOL_VENV overrides the default venv path."""
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": tmp}):
                result = self.mod._tool_venv_python()
        self.assertTrue(str(result).startswith(tmp))

    def test_required_imports_include_sql_tree_sitter(self):
        self.assertIn("tree-sitter-sql<0.3.12", self.mod.REQUIRED_IMPORTS)
        self.assertEqual(self.mod.REQUIRED_IMPORTS["tree-sitter-sql<0.3.12"], "tree_sitter_sql")

    def test_required_imports_pin_native_sqlite_without_lance(self):
        self.assertEqual(self.mod.REQUIRED_IMPORTS['apsw==3.53.4.0'],'apsw')
        self.assertEqual(self.mod.REQUIRED_IMPORTS['sqlite-vec==0.1.9'],'sqlite_vec')
        self.assertNotIn('lancedb',self.mod.REQUIRED_IMPORTS.values())
        self.assertNotIn('pyarrow',self.mod.REQUIRED_IMPORTS.values())
        with PYPROJECT_PATH.open('rb') as handle:
            deps=tomllib.load(handle)['project']['dependencies']
        self.assertIn('apsw==3.53.4.0',deps)
        self.assertIn('sqlite-vec==0.1.9',deps)
        self.assertNotIn('lancedb',deps)

    def test_required_imports_include_httpx_socks(self):
        self.assertIn("httpx[socks]", self.mod.REQUIRED_IMPORTS)
        self.assertEqual(self.mod.REQUIRED_IMPORTS["httpx[socks]"], "socksio")

    def test_mcp_is_pinned_below_2_in_every_declaration(self):
        # Wave 1z822: mcp 2.x removed mcp.server.fastmcp, which server.py imports.
        self.assertEqual(self.mod.REQUIRED_IMPORTS.get("mcp[cli]<2"), "mcp")

    def test_source_pyproject_mcp_pin(self):
        from upstream_fixture_support import source_repository_fixture
        source_repository_fixture(PYPROJECT_PATH, root=PYPROJECT_PATH.parent)
        with PYPROJECT_PATH.open("rb") as fh:
            deps = tomllib.load(fh)["project"]["dependencies"]
        self.assertEqual([dep for dep in deps if dep.startswith("mcp")], ["mcp[cli]<2"])

    def test_psutil_is_pinned_in_every_declaration(self):
        # Wave 1zc7n (ADR 1z9df): psutil is required, floored and capped below 8.
        import setup_requirements as req
        self.assertEqual(self.mod.REQUIRED_IMPORTS.get(req.PSUTIL_REQUIREMENT), "psutil")
        self.assertEqual(req.PSUTIL_REQUIREMENT, "psutil>=6.1,<8")
        self.assertEqual(tuple(req.PSUTIL_MIN_VERSION), (6, 1))

    def test_source_pyproject_psutil_pin(self):
        from upstream_fixture_support import source_repository_fixture
        source_repository_fixture(PYPROJECT_PATH, root=PYPROJECT_PATH.parent)
        with PYPROJECT_PATH.open("rb") as fh:
            deps = tomllib.load(fh)["project"]["dependencies"]
        self.assertEqual([dep for dep in deps if dep.startswith("psutil")], ["psutil>=6.1,<8"])

    def test_required_imports_and_pyproject_agree(self):
        # Wave 1zc7n: the two declarations may differ only by the known entries.
        known_only_required = {"networkx>=3.0"}
        known_only_pyproject = {"packaging>=24"}
        from upstream_fixture_support import source_repository_fixture
        source_repository_fixture(PYPROJECT_PATH, root=PYPROJECT_PATH.parent)
        with PYPROJECT_PATH.open("rb") as fh:
            deps = set(tomllib.load(fh)["project"]["dependencies"])
        required = set(self.mod.REQUIRED_IMPORTS)
        self.assertEqual(required - deps, known_only_required)
        self.assertEqual(deps - required, known_only_pyproject)

    def test_setup_probe_flags_an_mcp_outside_the_pin(self):
        try:
            import importlib.metadata as metadata
            installed = metadata.version("mcp")
        except Exception:
            self.skipTest("mcp is not installed in the test interpreter")
        major = int(installed.split(".")[0])
        python = Path(sys.executable)
        self.assertEqual(self.mod._missing_in_venv(python, {f"mcp[cli]<{major + 1}": "mcp"}), [])
        self.assertEqual(self.mod._missing_in_venv(python, {f"mcp[cli]<{major}": "mcp"}), [f"mcp[cli]<{major}"])

    def test_pyproject_includes_httpx_socks(self):
        from upstream_fixture_support import source_repository_fixture
        source_repository_fixture(PYPROJECT_PATH, root=PYPROJECT_PATH.parent)
        with PYPROJECT_PATH.open("rb") as fh:
            metadata = tomllib.load(fh)
        self.assertIn("httpx[socks]", metadata["project"]["dependencies"])

    def test_pyproject_builds_a_metadata_only_wheel(self):
        # 21ij7: the backend must exist, the SPDX license string needs
        # setuptools 77 and forbids the classifier, and no code ships.
        from upstream_fixture_support import source_repository_fixture
        source_repository_fixture(PYPROJECT_PATH, root=PYPROJECT_PATH.parent)
        with PYPROJECT_PATH.open("rb") as fh:
            metadata = tomllib.load(fh)
        self.assertEqual(metadata["build-system"]["build-backend"], "setuptools.build_meta")
        self.assertEqual(metadata["build-system"]["requires"], ["setuptools>=77"])
        self.assertEqual(metadata["project"]["license"], "Apache-2.0")
        self.assertFalse([c for c in metadata["project"]["classifiers"] if c.startswith("License ::")])
        self.assertEqual(metadata["tool"]["setuptools"]["packages"], [])

    def test_custom_consumer_manifest_keeps_runtime_pin_checks(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/workflow-config.json").write_text(json.dumps({"testing": {"upstream_fixtures_required": False}}))
            manifest = root / "pyproject.toml"
            manifest.write_text('[project]\nname = "consumer-product"\n')
            with patch.dict(self.test_pyproject_builds_a_metadata_only_wheel.__func__.__globals__, PYPROJECT_PATH=manifest):
                with self.assertRaises(unittest.SkipTest):
                    self.test_pyproject_builds_a_metadata_only_wheel()
                self.test_mcp_is_pinned_below_2_in_every_declaration()
                self.test_psutil_is_pinned_in_every_declaration()

    def test_required_imports_include_leiden(self):
        self.assertIn("igraph>=0.11", self.mod.REQUIRED_IMPORTS)
        self.assertEqual(self.mod.REQUIRED_IMPORTS["igraph>=0.11"], "igraph")
        self.assertIn("leidenalg>=0.10", self.mod.REQUIRED_IMPORTS)
        self.assertEqual(self.mod.REQUIRED_IMPORTS["leidenalg>=0.10"], "leidenalg")

    def test_planned_required_imports_adds_cuda_package_for_nvidia(self):
        with patch.object(self.mod.provider_policy, "nvidia_gpu_present", return_value=True):
            with patch.dict(os.environ, {"WAVEFOUNDRY_EMBED_PROVIDER": "auto"}, clear=False):
                required = self.mod._planned_required_imports()
        self.assertIn("fastembed-gpu", required)
        self.assertEqual(required["fastembed-gpu"], "fastembed")

    def test_planned_required_imports_respects_forced_cpu(self):
        with patch.object(self.mod.provider_policy, "nvidia_gpu_present", return_value=True):
            with patch.dict(os.environ, {"WAVEFOUNDRY_EMBED_PROVIDER": "cpu", "WAVEFOUNDRY_DISABLE_RERANKER": ""}, clear=False):
                required = self.mod._planned_required_imports()
        self.assertNotIn("fastembed-gpu", required)
        self.assertIn("onnx", required, "CPU INT8 reranker still needs onnx for the static-shape graph")

    def test_planned_required_imports_omits_onnx_only_when_reranker_disabled_and_no_gpu(self):
        with patch.object(self.mod.provider_policy, "nvidia_gpu_present", return_value=False), \
             patch.object(self.mod.provider_policy, "apple_silicon_present", return_value=False):
            with patch.dict(os.environ, {
                "WAVEFOUNDRY_EMBED_PROVIDER": "cpu",
                "WAVEFOUNDRY_DISABLE_RERANKER": "1",
            }, clear=False):
                required = self.mod._planned_required_imports()
        self.assertNotIn("fastembed-gpu", required)
        self.assertNotIn("onnx", required)

    def test_report_embedding_provider_decision_selects_cuda(self):
        result = self.mod.provider_policy.ProviderProbeResult(
            "CUDAExecutionProvider",
            True,
            "CUDA probe ok",
        )
        with patch.object(
            self.mod.provider_policy,
            "available_onnx_providers",
            return_value=("CUDAExecutionProvider", "CPUExecutionProvider"),
        ):
            with patch.object(self.mod, "_probe_embedding_provider", return_value=result) as probe:
                with patch.dict(os.environ, {}, clear=True):
                    stdout = io.StringIO()
                    with redirect_stdout(stdout):
                        decision = self.mod.report_embedding_provider_decision()
        self.assertEqual(decision.selected_provider, "CUDAExecutionProvider")
        probe.assert_not_called()
        self.assertIn("selected=CUDAExecutionProvider", stdout.getvalue())

    def test_report_embedding_provider_decision_selects_coreml_after_passing_probe(self):
        result = self.mod.provider_policy.ProviderProbeResult(
            "CoreMLExecutionProvider",
            True,
            "CoreML passed benchmark",
            candidate_seconds=0.5,
            cpu_seconds=1.0,
        )
        with patch.object(
            self.mod.provider_policy,
            "available_onnx_providers",
            return_value=("CoreMLExecutionProvider", "CPUExecutionProvider"),
        ):
            with patch.object(self.mod, "_probe_embedding_provider", return_value=result):
                with patch.dict(os.environ, {}, clear=True):
                    decision = self.mod.report_embedding_provider_decision()
        self.assertEqual(decision.selected_provider, "CoreMLExecutionProvider")
        self.assertEqual(decision.providers, ("CoreMLExecutionProvider", "CPUExecutionProvider"))

    def test_report_embedding_provider_decision_falls_back_when_coreml_probe_fails(self):
        result = self.mod.provider_policy.ProviderProbeResult(
            "CoreMLExecutionProvider",
            False,
            "candidate did not beat CPU by 1.25x",
        )
        with patch.object(
            self.mod.provider_policy,
            "available_onnx_providers",
            return_value=("CoreMLExecutionProvider", "CPUExecutionProvider"),
        ):
            with patch.object(self.mod, "_probe_embedding_provider", return_value=result):
                with patch.dict(os.environ, {}, clear=True):
                    stdout = io.StringIO()
                    with redirect_stdout(stdout):
                        decision = self.mod.report_embedding_provider_decision()
        self.assertEqual(decision.selected_provider, "CPUExecutionProvider")
        self.assertIn("candidate did not beat CPU", stdout.getvalue())

    def test_provider_policy_selects_named_secondary_provider_after_probe(self):
        def probe(provider: str):
            return self.mod.provider_policy.ProviderProbeResult(provider, True, f"{provider} ok")

        with patch.dict(os.environ, {}, clear=True):
            decision = self.mod.provider_policy.select_embedding_providers(
                available_providers=("OpenVINOExecutionProvider", "CPUExecutionProvider"),
                provider_probe=probe,
            )
        self.assertEqual(decision.selected_provider, "OpenVINOExecutionProvider")
        self.assertNotIn("Generic", decision.reason)

    def test_provider_policy_reports_nvidia_remediation_when_cuda_missing(self):
        with patch.object(self.mod.provider_policy, "nvidia_gpu_present", return_value=True):
            with patch.dict(os.environ, {}, clear=True):
                decision = self.mod.provider_policy.select_embedding_providers(
                    available_providers=("CPUExecutionProvider",),
                    provider_probe=lambda provider: self.mod.provider_policy.ProviderProbeResult(provider, False, "nope"),
                )
        self.assertEqual(decision.selected_provider, "CPUExecutionProvider")
        self.assertIsNotNone(decision.remediation)
        assert decision.remediation is not None
        self.assertIn("NVIDIA GPU detected", decision.remediation)

    def test_coreml_probe_accepts_on_correctness_without_speedup_gate(self):
        """Wave 1p4u1: CoreML passes the embedding probe on correctness alone — it is NOT required to
        beat CPU by the 1.25x speedup margin (CoreML partitions unsupported ops to CPU; a tiny probe
        is unrepresentative). Other probed providers (e.g. OpenVINO) STILL require the speedup gate."""
        import time as _t
        import fastembed

        class _FakeEmbed:
            def __init__(self, *a, **k):
                pass

            def embed(self, texts):
                return [[0.1, 0.2] for _ in texts]

        # 4 perf_counter calls per probe: cpu(start,end)=0.0,0.9 → 0.9s; candidate(start,end)=0.0,1.0
        # → 1.0s (SLOWER than CPU, ratio 0.9 < 1.25). Two probes → 8 values.
        seq = [0.0, 0.9, 0.0, 1.0, 0.0, 0.9, 0.0, 1.0]
        with patch.object(fastembed, "TextEmbedding", _FakeEmbed), \
                patch.object(_t, "perf_counter", side_effect=seq), \
                patch.dict(os.environ, {}, clear=True):
            coreml = self.mod._measure_embedding_provider(
                self.mod.provider_policy.COREML_PROVIDER, model_name="m")
            other = self.mod._measure_embedding_provider("OpenVINOExecutionProvider", model_name="m")
        self.assertTrue(coreml.ok, coreml.reason)
        self.assertIn("not a speedup gate", coreml.reason)
        self.assertIn("micro-benchmark", coreml.reason)  # 1p6et: timing labelled non-representative
        self.assertFalse(other.ok, other.reason)
        self.assertIn("did not beat CPU", other.reason)

    def test_prewarm_models_uses_warm_cache_offline_only(self):
        # Wave 1p52p: prewarm_models warms only the embedding models. The reranker is the GPU-only
        # FP16 accel reranker, prewarmed in _prewarm_gpu_accel (not via fastembed _warm_reranker,
        # which was removed) — so it is NOT warmed here.
        with patch.object(self.mod, "_indexer_models", return_value=["model-a", "model-b"]):
            with patch.object(self.mod, "_warm_model") as warm:
                with redirect_stdout(io.StringIO()):
                    self.mod.prewarm_models(include_code=True)

        self.assertEqual(
            warm.call_args_list,
            [
                call("model-a", local_files_only=True),
                call("model-b", local_files_only=True),
            ],
        )

    def test_prewarm_models_restores_offline_env(self):
        os.environ.pop("HF_HUB_OFFLINE", None)
        with patch.object(self.mod, "_indexer_models", return_value=["model-a"]):
            with patch.object(self.mod, "_warm_model"):
                with redirect_stdout(io.StringIO()):
                    self.mod.prewarm_models(include_code=False)
        self.assertNotIn("HF_HUB_OFFLINE", os.environ)

    def test_prewarm_cold_cache_downloads_then_requires_offline_verification(self):
        for failure in (None, RuntimeError("verification failed")):
            calls = []

            def warm(model_name, *, local_files_only):
                calls.append((local_files_only, os.environ.get("HF_HUB_OFFLINE")))
                if len(calls) == 1:
                    raise FileNotFoundError(model_name)
                if local_files_only and failure:
                    raise failure

            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"HF_HUB_OFFLINE": "0", "FASTEMBED_CACHE_PATH": tmp}
            ):
                expected = self.assertRaises(self.mod.ModelPrewarmError) if failure else contextlib.nullcontext()
                with expected as raised:
                    self.mod._prewarm_required_model(
                        "org/model", model_kind="embedding", action="setup", warm_fn=warm,
                    )
                if failure:
                    self.assertIs(raised.exception.__cause__, failure)
                self.assertEqual(calls, [(True, "1"), (False, "0"), (True, "1")])
                self.assertEqual(os.environ["HF_HUB_OFFLINE"], "0")

    def test_prewarm_access_error_stops_before_repair_or_further_download(self):
        for phase in ("offline", "download", "verify"):
            denied = PermissionError("cache denied")
            wrapped = RuntimeError("model unavailable")
            wrapped.__cause__ = denied
            attempts = [FileNotFoundError(), None, wrapped]
            if phase == "offline":
                attempts = [wrapped]
            elif phase == "download":
                attempts = [FileNotFoundError(), wrapped]
            warm = MagicMock(side_effect=attempts)
            with self.subTest(phase=phase), patch.object(
                self.mod, "_find_cache_damage", return_value=None
            ) as check, patch.object(self.mod, "_quarantine_model_cache") as quarantine:
                with self.assertRaises(self.mod.ModelPrewarmError) as raised:
                    self.mod._prewarm_required_model(
                        "org/model", model_kind="embedding", action="setup", warm_fn=warm,
                    )
                self.assertEqual(warm.call_count, len(attempts))
                self.assertEqual(check.call_count, 0 if phase == "offline" else 1)
                quarantine.assert_not_called()
                self.assertIs(raised.exception.__cause__, denied)

    def test_prewarm_denied_cache_stat_or_scan_never_quarantines_or_downloads(self):
        for operation, entry in (("stat", "model"), ("stat", "onnx"), ("stat", "artifact"), ("iterdir", "onnx")):
            with self.subTest(operation=operation, entry=entry), tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"FASTEMBED_CACHE_PATH": tmp}
            ):
                model = Path(tmp) / "models--org--model"
                onnx = model / "snapshots" / "rev" / "onnx"
                onnx.mkdir(parents=True)
                artifact = onnx / "model.onnx"
                artifact.write_bytes(b"healthy")
                blocked = {"model": model, "onnx": onnx, "artifact": artifact}[entry]
                original = getattr(Path, operation)
                denied = PermissionError(13, "permission denied", str(blocked))

                def guarded(path, *args, **kwargs):
                    if path == blocked and kwargs.get("follow_symlinks", True):
                        raise denied
                    return original(path, *args, **kwargs)

                warm = MagicMock(side_effect=RuntimeError("local load failed"))
                with patch.object(Path, operation, guarded):
                    with self.assertRaises(self.mod.ModelPrewarmError) as raised:
                        self.mod._prewarm_required_model(
                            "org/model", model_kind="embedding", action="setup", warm_fn=warm,
                        )
                    warm.assert_called_once_with("org/model", local_files_only=True)
                    self.assertIs(raised.exception.__cause__, denied)
                self.assertEqual(artifact.read_bytes(), b"healthy")

    def test_prewarm_denied_quarantine_keeps_original_cache_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": tmp}):
            model = Path(tmp) / "models--org--model"
            model.mkdir()
            (model / "good").write_bytes(b"keep")
            (model / "partial.incomplete").touch()
            denied = PermissionError("rename denied")
            warm = MagicMock(side_effect=RuntimeError("local load failed"))
            with patch.object(os, "rename", side_effect=denied), self.assertRaises(self.mod.ModelPrewarmError) as raised:
                self.mod._prewarm_required_model(
                    "org/model", model_kind="embedding", action="setup", warm_fn=warm,
                )
            self.assertIs(raised.exception.__cause__, denied)
            warm.assert_called_once_with("org/model", local_files_only=True)
            self.assertEqual({entry.name for entry in Path(tmp).iterdir()},
                             {model.name, ".wavefoundry-models.lock"})
            self.assertEqual((model / "good").read_bytes(), b"keep")

    def test_prewarm_cold_timeout_skips_second_inspection_and_quarantine(self):
        timeout = self.mod.ModelPrewarmTimeout("download timed out")
        warm = MagicMock(side_effect=[FileNotFoundError(), timeout])
        with patch.object(self.mod, "_find_cache_damage", return_value=None) as check, patch.object(
            self.mod, "_quarantine_model_cache"
        ) as quarantine:
            with self.assertRaises(self.mod.ModelPrewarmTimeout) as raised:
                self.mod._prewarm_required_model(
                    "org/model", model_kind="embedding", action="setup", warm_fn=warm,
                )
        self.assertIs(raised.exception, timeout)
        self.assertEqual(warm.call_args_list, [
            call("org/model", local_files_only=True), call("org/model", local_files_only=False),
        ])
        check.assert_called_once()
        quarantine.assert_not_called()

    def test_prewarm_required_model_quarantines_corrupt_cache_and_retries_once(self):
        calls: list[tuple[str, bool]] = []

        def warm(model_name, *, local_files_only):
            calls.append((model_name, local_files_only))
            if len(calls) == 1:
                raise RuntimeError("broken cache")

        damage = self.mod._CacheDamage(Path("damaged"), Path.cwd().stat(), "broken symlink")
        with patch.object(self.mod, "_find_cache_damage", side_effect=[damage, None]):
            with patch.object(self.mod, "_quarantine_model_cache", return_value=Path("/tmp/cache.broken")) as quarantine:
                with redirect_stdout(io.StringIO()):
                    self.mod._prewarm_required_model(
                        "model-a",
                        model_kind="embedding",
                        action="semantic index setup",
                        warm_fn=warm,
                    )

        quarantine.assert_called_once_with(damage)
        self.assertEqual(
            calls,
            [
                ("model-a", True),
                ("model-a", False),
                ("model-a", True),
            ],
        )

    def test_prewarm_persistent_corruption_stops_after_one_repair(self):
        warm = MagicMock(side_effect=RuntimeError("broken cache"))
        damage = self.mod._CacheDamage(Path("damaged"), Path.cwd().stat(), "broken symlink")
        with patch.object(self.mod, "_find_cache_damage", return_value=damage), patch.object(
            self.mod, "_quarantine_model_cache", return_value=Path("cache.broken")
        ) as quarantine, redirect_stdout(io.StringIO()):
            with self.assertRaises(self.mod.ModelPrewarmError):
                self.mod._prewarm_required_model(
                    "org/model", model_kind="embedding", action="setup", warm_fn=warm,
                )
        quarantine.assert_called_once_with(damage)
        self.assertEqual(warm.call_args_list, [
            call("org/model", local_files_only=True), call("org/model", local_files_only=False),
        ])

    def test_prewarm_required_model_raises_clean_error_on_network_failure(self):
        def warm(model_name, *, local_files_only):
            raise RuntimeError("httpx.ConnectError: nodename nor servname provided, or not known")

        with patch.object(self.mod, "_find_cache_damage", return_value=None):
            with self.assertRaises(self.mod.ModelPrewarmError) as raised:
                self.mod._prewarm_required_model(
                    "model-a",
                    model_kind="embedding",
                    action="semantic index setup",
                    warm_fn=warm,
                )

        message = str(raised.exception)
        self.assertIn("Required embedding model 'model-a' could not be prepared", message)
        self.assertIn("network or download host unavailable", message)
        self.assertIn("Underlying error:", message)
        spec = importlib.util.spec_from_file_location("model_bundle", SCRIPTS_ROOT / "model_bundle.py")
        model_bundle = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(model_bundle)
        # the recovery guidance must name the CURRENT model-set asset, not a pinned literal
        self.assertIn(model_bundle.bundle_name(), message)
        self.assertIn("target repository root, ~/, ~/.wavefoundry/, ~/.wavefoundry/dist/, or ~/Downloads/", message)
        self.assertIn("leave it zipped", message)
        self.assertIn("leaves the verified cache unchanged", message)

    def test_main_model_failure_guidance_keeps_selected_root_from_other_cwd(self):
        import model_bundle
        import ntpath
        import setup_readiness
        import setup_commands
        import shlex

        for windows in (False, True):
            for prewarm_only in (False, True):
                with self.subTest(windows=windows, prewarm_only=prewarm_only), tempfile.TemporaryDirectory() as tmp:
                    target = (Path(tmp) / "selected repo's data").resolve()
                    caller = (Path(tmp) / "caller").resolve()
                    target.mkdir()
                    caller.mkdir()
                    stderr = io.StringIO()
                    platform = {name: (lambda *args, _original=getattr(setup_commands, name), **kw:
                                         _original(*args, **{**kw, "windows": windows}))
                                for name in ("repository_launcher_argv", "format_command", "command_shell")}
                    with ExitStack() as stack:
                        stack.enter_context(patch.multiple(setup_commands, **platform))
                        stack.enter_context(patch.object(self.mod, "_reexec_with_venv_if_needed"))
                        stack.enter_context(patch.object(self.mod, "ensure_deps"))
                        stack.enter_context(patch.object(model_bundle, "find_local_bundle", return_value=None))
                        stack.enter_context(patch.object(model_bundle, "unused_bundle_hint", return_value=None))
                        stack.enter_context(patch.object(model_bundle, "local_model_set_status", return_value="current"))
                        stack.enter_context(patch.object(self.mod, "_setup_semantic_work_is_current", return_value=False))
                        stack.enter_context(patch.object(self.mod, "_indexer_models", return_value=["fixture-model"]))
                        stack.enter_context(patch.object(self.mod, "_check_setup_precision"))
                        stack.enter_context(patch.object(self.mod, "_warm_model", side_effect=RuntimeError("controlled offline failure")))
                        stack.enter_context(patch.object(self.mod, "_find_cache_damage", return_value=None))
                        build = stack.enter_context(patch.object(self.mod, "build_index"))
                        stack.enter_context(contextlib.chdir(caller))
                        stack.enter_context(redirect_stdout(io.StringIO()))
                        stack.enter_context(redirect_stderr(stderr))
                        argv = ["--root", str(target)] + (["--prewarm-only"] if prewarm_only else [])
                        result = self.mod.main(argv)
                    self.assertEqual(result, 1 if prewarm_only else 2)
                    build.assert_not_called()
                    if windows:
                        launcher = ntpath.join(ntpath.abspath(str(target)), ".wavefoundry", "bin", "wf.cmd")
                        expected = "& " + " ".join("'" + value.replace("'", "''") + "'" for value in (launcher, "setup"))
                    else:
                        expected = shlex.join([str(target / ".wavefoundry/bin/wf"), "setup"])
                    # Check failure stderr, not the earlier status preamble.
                    self.assertEqual(stderr.getvalue().count(expected), 1)
                    self.assertIn(setup_commands.setup_command(target, *argv[2:], windows=windows), stderr.getvalue())
                    self.assertNotIn(str(caller / ".wavefoundry/bin/wf"), stderr.getvalue())
                    self.assertIn("--model-bundle PATH", stderr.getvalue())
                    self.assertIn("WAVEFOUNDRY_MODEL_BUNDLE=PATH", stderr.getvalue())

    def test_main_returns_2_on_model_prewarm_error(self):
        with patch.object(self.mod, "_reexec_with_venv_if_needed"):
            with patch.object(self.mod, "ensure_deps"):
                with patch.object(self.mod, "prewarm_models", side_effect=self.mod.ModelPrewarmError("boom")):
                    with patch.object(self.mod, "build_index") as build_index:
                        with redirect_stdout(io.StringIO()):
                            with redirect_stderr(io.StringIO()):
                                rc = self.mod.main(["--root", "/tmp/repo"])
        self.assertEqual(rc, 2)
        build_index.assert_not_called()

    def test_main_attests_after_accel_prewarm_before_build(self):
        events: list[str] = []
        model_bundle = types.SimpleNamespace(
            find_local_bundle=lambda _dirs: None,
            unused_bundle_hint=lambda _root: None,
            manual_recovery_guidance=lambda **_kwargs: "Fixture manual recovery guidance",
            local_model_set_status=lambda: "unmanaged",
            attest_online_cache=lambda: events.append("attest") or True,
        )
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(sys.modules, {"model_bundle": model_bundle}), \
                 patch.object(self.mod, "ensure_deps"), \
                 patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                 patch.object(self.mod, "_indexer_models", return_value=["model-a"]), \
                 patch.object(self.mod, "_load_indexer_module", return_value=types.SimpleNamespace(
                     _implicit_precision_changes=lambda directory: [], accel_embedder=None)), \
                 patch.object(self.mod, "prewarm_models", side_effect=lambda **_kwargs: events.append("models")), \
                 patch.object(self.mod, "report_embedding_provider_decision"), \
                 patch.object(self.mod, "_prewarm_gpu_accel", side_effect=lambda _models, **_kwargs: events.append("accel")), \
                 patch.object(self.mod, "build_index", side_effect=lambda *_args, **_kwargs: events.append("build")):
                self.assertEqual(self.mod.main(["--root", tmp]), 0)
        self.assertEqual(events, ["models", "accel", "attest", "build"])

    def test_model_cache_corruption_reason_detects_incomplete_blob_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp)
            model_dir = cache_root / "models--org--model"
            onnx_dir = model_dir / "snapshots" / "rev1" / "onnx"
            blobs_dir = model_dir / "blobs"
            onnx_dir.mkdir(parents=True, exist_ok=True)
            blobs_dir.mkdir(parents=True, exist_ok=True)
            target = blobs_dir / "abc123.incomplete"
            target.write_bytes(b"")
            (onnx_dir / "model.onnx").symlink_to(Path("../../../blobs/abc123.incomplete"))

            with patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": str(cache_root)}):
                reason = self.mod._model_cache_corruption_reason("org/model")

        self.assertIsNotNone(reason)
        self.assertIn("incomplete", reason)

    def test_model_cache_corruption_reason_detects_embedding_alias_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp)
            model_dir = cache_root / "models--snowflake--snowflake-arctic-embed-s"
            onnx_dir = model_dir / "snapshots" / "rev1" / "onnx"
            blobs_dir = model_dir / "blobs"
            onnx_dir.mkdir(parents=True, exist_ok=True)
            blobs_dir.mkdir(parents=True, exist_ok=True)
            target = blobs_dir / "abc123.incomplete"
            target.write_bytes(b"")
            (onnx_dir / "model.onnx").symlink_to(Path("../../../blobs/abc123.incomplete"))

            with patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": str(cache_root)}):
                reason = self.mod._model_cache_corruption_reason("Snowflake/snowflake-arctic-embed-s")

        self.assertIsNotNone(reason)
        self.assertIn("incomplete", reason)

    def test_prewarm_quarantines_only_the_damaged_alias(self):
        # Distinct names also exercise the two-directory case on macOS.
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp) / "canonical", Path(tmp) / "alias"
            good.mkdir()
            bad.mkdir()
            (good / "weights").write_bytes(b"keep")
            (bad / "partial.incomplete").touch()
            warm = MagicMock(side_effect=[FileNotFoundError(), PermissionError("denied")])
            with patch.object(self.mod, "_model_cache_dir_candidates", return_value=(good, bad)), self.assertRaises(
                self.mod.ModelPrewarmError
            ):
                self.mod._prewarm_required_model("Snowflake/snowflake-arctic-embed-s",
                                                model_kind="embedding", action="setup", warm_fn=warm)
            self.assertEqual((good / "weights").read_bytes(), b"keep")
            self.assertFalse(bad.exists())
            self.assertEqual(len(list(Path(tmp).glob("alias.broken.*"))), 1)

    def test_quarantine_restores_uncooperative_replacement_at_rename(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": tmp}):
            model = Path(tmp) / "models--org--model"
            model.mkdir()
            (model / "partial.incomplete").touch()
            damage = self.mod._find_cache_damage("org/model")
            original = Path.rename

            def swap(path, target):
                if path == model:
                    original(path, Path(tmp) / "old")
                    model.mkdir()
                    (model / "weights").write_bytes(b"healthy")
                return original(path, target)

            with patch.object(Path, "rename", swap), self.assertRaisesRegex(OSError, "changed during quarantine"):
                self.mod._quarantine_model_cache(damage)
            self.assertEqual((model / "weights").read_bytes(), b"healthy")

    def test_quarantine_refuses_repaired_or_replaced_model_cache(self):
        for replace in (False, True):
            with self.subTest(replace=replace), tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"FASTEMBED_CACHE_PATH": tmp}
            ):
                model = Path(tmp) / "models--org--model"
                model.mkdir()
                (model / "partial.incomplete").touch()
                damage = self.mod._find_cache_damage("org/model")
                if replace:
                    model.rename(Path(tmp) / "old")
                    model.mkdir()
                    (model / "partial.incomplete").touch()
                else:
                    (model / "partial.incomplete").unlink()
                with self.assertRaisesRegex(OSError, "changed during inspection"):
                    self.mod._quarantine_model_cache(damage)
                self.assertTrue(model.is_dir())
                self.assertEqual(list(Path(tmp).glob("*.broken.*")), [])

    def test_quarantine_model_cache_uses_existing_embedding_alias_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp)
            model_dir = cache_root / "models--snowflake--snowflake-arctic-embed-s"
            model_dir.mkdir(parents=True, exist_ok=True)
            (model_dir / "partial.incomplete").touch()

            with patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": str(cache_root)}):
                damage = self.mod._find_cache_damage("Snowflake/snowflake-arctic-embed-s")
                self.assertTrue(damage.path.samefile(model_dir))
                quarantined = self.mod._quarantine_model_cache(damage)
                self.assertIsNotNone(quarantined)
                self.assertFalse(model_dir.exists())
                assert quarantined is not None
                self.assertTrue(quarantined.exists())
                self.assertTrue(
                    quarantined.name.lower().startswith(
                        "models--snowflake--snowflake-arctic-embed-s.broken."
                    )
                )

    def test_model_cache_corruption_reason_ignores_missing_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "absent"
            with patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": str(cache)}):
                reason = self.mod._model_cache_corruption_reason("org/model")
            self.assertFalse(cache.exists())
        self.assertIsNone(reason)

    def test_model_cache_corruption_reason_detects_missing_onnx_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp)
            model_dir = cache_root / "models--org--model"
            (model_dir / "snapshots" / "rev1" / "onnx").mkdir(parents=True, exist_ok=True)
            with patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": str(cache_root)}):
                reason = self.mod._model_cache_corruption_reason("org/model")
        self.assertIsNotNone(reason)
        self.assertIn("missing onnx model artifact", reason)

    def test_model_cache_corruption_reason_detects_zero_byte_plain_onnx(self):
        # 1p6d6: Windows COPIES the HF cache (symlinks need Developer Mode / admin), so a truncated
        # artifact is a PLAIN zero-byte .onnx — the symlink-gated zero-byte checks never fire. The
        # snapshot check must validate plain files too, else a corrupt cache passes on Windows.
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp)
            onnx_dir = cache_root / "models--org--model" / "snapshots" / "rev1" / "onnx"
            onnx_dir.mkdir(parents=True, exist_ok=True)
            (onnx_dir / "model.onnx").write_bytes(b"")  # plain zero-byte file, NOT a symlink
            with patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": str(cache_root)}):
                reason = self.mod._model_cache_corruption_reason("org/model")
        self.assertIsNotNone(reason)
        self.assertIn("zero-byte onnx model artifact", reason)

    def test_model_cache_corruption_reason_accepts_nonempty_plain_onnx(self):
        # No false positive: a real (non-empty) plain-file .onnx cache is clean.
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp)
            onnx_dir = cache_root / "models--org--model" / "snapshots" / "rev1" / "onnx"
            onnx_dir.mkdir(parents=True, exist_ok=True)
            (onnx_dir / "model.onnx").write_bytes(b"onnxdata")
            with patch.dict(os.environ, {"FASTEMBED_CACHE_PATH": str(cache_root)}):
                reason = self.mod._model_cache_corruption_reason("org/model")
        self.assertIsNone(reason)

    def test_prewarm_required_model_quarantines_and_retries_once(self):
        calls = {"count": 0}

        def warm_fn(model_name, local_files_only):
            calls["count"] += 1
            if calls["count"] == 1:
                raise FileNotFoundError(model_name)
            if calls["count"] == 2 and not local_files_only:
                raise RuntimeError("missing onnx model.onnx")

        damage = self.mod._CacheDamage(Path("damaged"), Path.cwd().stat(), "missing onnx model artifact")
        with patch.object(self.mod, "_find_cache_damage", side_effect=[None, damage]):
            with patch.object(self.mod, "_quarantine_model_cache", return_value=Path("/tmp/quarantine")) as quarantine:
                self.mod._prewarm_required_model(
                    "Snowflake/snowflake-arctic-embed-s",
                    model_kind="embedding",
                    action="semantic index setup",
                    warm_fn=warm_fn,
                )

        quarantine.assert_called_once_with(damage)
        self.assertEqual(calls["count"], 4)

    def test_main_prewarms_before_building_index(self):
        with patch.object(self.mod, "_reexec_with_venv_if_needed"):
            with patch.object(self.mod, "ensure_deps") as ensure_deps:
                with patch.object(self.mod, "prewarm_models") as prewarm:
                    with patch.object(self.mod, "build_index") as build_index:
                        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
                            stdout = io.StringIO()
                            with redirect_stdout(stdout):
                                rc = self.mod.main(["--root", "/tmp/repo", "--include-code"])

        self.assertEqual(rc, 0)
        ensure_deps.assert_called_once()
        prewarm.assert_called_once_with(include_code=True, code_only=False, precision_check=ANY, root=Path("/tmp/repo").resolve())
        build_index.assert_called_once()
        self.assertIn("Done. Project index update complete.", stdout.getvalue())
        self.assertIn("MCP handoff:", stdout.getvalue())
        # Wave 1p7tz: the bin/mcp-server wrapper was retired; the handoff now points at the committed
        # config (`python3 .wavefoundry/framework/scripts/server.py`).
        self.assertIn(".wavefoundry/framework/scripts/server.py", stdout.getvalue())
        self.assertNotIn("bin/mcp-server", stdout.getvalue())
        self.assertNotIn("python3 ", stdout.getvalue())
        # Wave 1zu53: the default test double returns a MagicMock, which is not a fallback.
        self.assertNotIn("GPU acceleration NOT used", stdout.getvalue())

    def _main_output(self, fallbacks):
        with patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                patch.object(self.mod, "ensure_deps"), \
                patch.object(self.mod, "prewarm_models"), \
                patch.object(self.mod, "build_index"), \
                patch.object(self.mod, "_prewarm_gpu_accel", return_value=fallbacks), \
                patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                rc = self.mod.main(["--root", "/tmp/repo", "--include-code"])
        self.assertEqual(rc, 0)
        return stdout.getvalue()

    def test_main_names_a_gpu_fallback_before_done(self):
        """Wave 1zu53: a failed isolated CoreML probe is named at the end of setup."""
        out = self._main_output([("embedder", "Snowflake/snowflake-arctic-embed-s")])
        notice = out.index("GPU acceleration NOT used for the embedder (Snowflake/snowflake-arctic-embed-s)")
        self.assertLess(notice, out.index("Done. Project index update complete."))
        self.assertIn("--check-gpu", out)
        self.assertIn("/.wavefoundry/bin/wf setup --root /private/tmp/repo", out)

    def test_main_prints_no_fallback_line_without_a_failed_probe(self):
        for fallbacks in ([], None):
            with self.subTest(fallbacks=fallbacks):
                self.assertNotIn("GPU acceleration NOT used", self._main_output(fallbacks))

    def test_prewarm_reports_only_failed_probes_not_the_cpu_int8_path(self):
        """Wave 1zu53: the probe cache is the failure signal; a CPU provider alone is not.

        A CPU-only machine runs INT8 on the CPU provider with no probe at all,
        and that must not read as a fallback.
        """
        import types

        cpu = types.SimpleNamespace(provider="CPUExecutionProvider")
        fake = types.SimpleNamespace(
            make_reranker=lambda model, providers: cpu,
            make_embedder=lambda model, providers: cpu,
            _coreml_static_probe_cache={},
        )
        reranker = "reranker-model"
        with patch.dict(sys.modules, {"accel_embedder": fake}), \
                patch.object(self.mod, "_indexer_reranker_model", return_value=reranker), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(self._real_prewarm_gpu_accel(["docs-model", "code-model"]), [])
            fake._coreml_static_probe_cache.update({
                ("embedder", "code-model"): False,
                ("embedder", "docs-model"): True,
                ("reranker", reranker): False,
            })
            self.assertEqual(
                self._real_prewarm_gpu_accel(["docs-model", "code-model"]),
                [("reranker", reranker), ("embedder", "code-model")],
            )

    def test_storage_prewarm_never_opens_or_publishes_legacy_index(self):
        import sqlite_runtime
        with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
            root = Path(temp)
            index = root / '.wavefoundry/index'
            index.mkdir(parents=True)
            sentinel = index / 'index-state.sqlite'
            sentinel.write_bytes(b'legacy source must remain unopened')
            stack.enter_context(patch.object(self.mod, '_reexec_with_venv_if_needed'))
            stack.enter_context(patch.object(self.mod, 'ensure_deps'))
            warm = stack.enter_context(patch.object(self.mod, 'prewarm_models'))
            build = stack.enter_context(patch.object(self.mod, 'build_index'))
            native = stack.enter_context(patch.object(sqlite_runtime, 'preflight'))
            stack.enter_context(redirect_stdout(io.StringIO()))
            stack.enter_context(redirect_stderr(io.StringIO()))
            self.assertEqual(self.mod.main(['--root', str(root), '--prewarm-only']), 0)
            warm.assert_called_once_with(include_code=True, root=root.resolve())
            warm.side_effect = self.mod.ModelPrewarmError('missing required model')
            self.assertEqual(self.mod.main(['--root', str(root), '--prewarm-only']), 1)
            build.assert_not_called()
            native.assert_not_called()
            self.assertEqual(sentinel.read_bytes(), b'legacy source must remain unopened')


class OptimizeAfterBuildAccountingTests(unittest.TestCase):
    """AC-8 (wave 1xny6): the post-build pass reports ONE accounting entry.

    Semantic and graph state share one database, so an operator must see one
    store line — a second line would double-count the same reclaimed bytes.
    """

    def _store_module(self):
        spec = importlib.util.spec_from_file_location(
            "index_state_store", SCRIPTS_ROOT / "index_state_store.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["index_state_store"] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_optimize_after_build_prints_one_store_line(self):
        setup_index = load_setup_index()
        indexer = load_indexer()
        iss = self._store_module()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index_dir = root / ".wavefoundry" / "index"
            attempt = iss.begin_build_epoch(index_dir, "fixture")
            self.assertTrue(iss.finalize_build_epoch(index_dir, attempt))
            # A retired standalone graph database still on disk must not add a
            # second accounting line before the upgrade's cleanup removes it.
            retired = index_dir / RETIRED_GRAPH_STATE_RELPATH
            retired.parent.mkdir(parents=True)
            conn = iss.sqlite_runtime.connect(retired)
            conn.execute("CREATE TABLE files(path TEXT PRIMARY KEY)")
            conn.close()
            out = io.StringIO()
            with patch.object(setup_index, "_load_indexer_module", return_value=indexer), \
                 patch.object(indexer, "_get_index_state_store", return_value=iss), \
                 redirect_stdout(out):
                setup_index._optimize_after_build(root)
        lines = [line for line in out.getvalue().splitlines()
                 if line.startswith("index optimize: store")]
        self.assertEqual(len(lines), 1, out.getvalue())
        self.assertIn("'index-state'", lines[0])
        self.assertNotIn("graph", out.getvalue())


class MigrationReaderDependencyTests(unittest.TestCase):
    def setUp(self): self.mod=load_setup_index()
    def test_reader_is_installed_only_by_explicit_migration_path(self):
        root=Path('/test/root')
        with patch.object(self.mod,'_bootstrap_venv',return_value=FAKE_VENV_PYTHON), \
             patch.object(self.mod,'_venv_needs_bootstrap',return_value=True), \
             patch.object(self.mod,'_missing_in_venv',side_effect=[[READER_REQUIREMENT],[]]), \
             patch.object(self.mod,'_held_install_lock',return_value=contextlib.nullcontext()), \
             patch.object(self.mod,'_install_deps') as install:
            self.mod.ensure_migration_deps(root)
        install.assert_called_once_with([READER_REQUIREMENT],FAKE_VENV_PYTHON,root,lock=None)
        self.assertNotIn('lancedb',self.mod.REQUIRED_IMPORTS.values())
    def test_reader_install_failure_is_not_success(self):
        with patch.object(self.mod,'_bootstrap_venv',return_value=FAKE_VENV_PYTHON), \
             patch.object(self.mod,'_missing_in_venv',return_value=[READER_REQUIREMENT]), \
             patch.object(self.mod,'_held_install_lock',return_value=contextlib.nullcontext()), \
             patch.object(self.mod,'_install_deps'):
            with self.assertRaises(SystemExit): self.mod.ensure_migration_deps(Path('/test/root'))


class SetupLayerSchedulingTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_setup_index()

    def _runtime_patches(self):
        stack = ExitStack()
        stack.enter_context(patch.object(self.mod, "ensure_deps"))
        stack.enter_context(patch.object(self.mod, "_reexec_with_venv_if_needed"))
        stack.enter_context(patch.object(self.mod, "report_embedding_provider_decision"))
        stack.enter_context(patch.object(self.mod, "_prewarm_gpu_accel"))
        return stack

    def test_semantic_filesystem_preflight_stops_before_models_and_index(self):
        import sqlite_runtime
        for error in (sqlite_runtime.RuntimeUnavailable('missing native runtime'),
                      sqlite_runtime.StorageRecoveryRequired('WAL refused; local filesystem required')):
            with self.subTest(error=type(error).__name__), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                directory = root / '.wavefoundry' / 'index'
                directory.mkdir(parents=True)
                original = directory / 'index-state.sqlite'
                original.write_bytes(b'untouched legacy source')
                with self._runtime_patches(), patch.object(sqlite_runtime, 'preflight', side_effect=error) as preflight, \
                     patch.object(self.mod, 'prewarm_models') as warm, \
                     patch.object(self.mod, 'build_index') as build, redirect_stdout(io.StringIO()), \
                     redirect_stderr(io.StringIO()) as stderr:
                    result = self.mod.main(['--root', str(root)])
                self.assertEqual(result, 2)
                preflight.assert_called_once_with(directory.resolve())
                warm.assert_not_called()
                build.assert_not_called()
                self.assertIn(str(error), stderr.getvalue())
                self.assertEqual(original.read_bytes(), b'untouched legacy source')

    def test_pinned_wheel_install_failure_explains_unavailable_platforms(self):
        import sqlite_runtime
        with patch.object(self.mod, '_uv_bin', return_value=Path('/fake/uv')), \
             patch.object(self.mod.subprocess_util, 'isolated_run', return_value=MagicMock(returncode=1)), \
             patch.object(self.mod, '_uv_install_env', return_value=None), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as exit_result:
                self.mod._install_deps([self.mod.SQLITE_VEC_REQUIREMENT], Path(sys.executable))
        self.assertEqual(exit_result.exception.code, 2)
        self.assertIn(sqlite_runtime.BINARY_SUPPORT_GUIDANCE, stderr.getvalue())
        self.assertIn('Windows ARM64', stderr.getvalue())
        self.assertIn('no sdist', stderr.getvalue())

    def test_default_setup_builds_docs_and_code_synchronously(self):
        """Default setup must treat docs and code the same: one foreground docs+code build."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models") as prewarm:
                with patch.object(self.mod, "build_index") as build_index:
                    with patch.object(self.mod, "_spawn_background_code_build") as spawn:
                        with patch.object(self.mod, "_spawn_background_docs_build") as docs_spawn:
                            with redirect_stdout(io.StringIO()):
                                self.mod.main(["--root", "/tmp/repo"])
        prewarm.assert_called_once_with(include_code=True, code_only=False, precision_check=ANY, root=Path("/tmp/repo").resolve())
        _, kwargs = build_index.call_args
        self.assertTrue(kwargs.get("include_code", False))
        self.assertFalse(kwargs.get("code_only", False))
        spawn.assert_not_called()
        docs_spawn.assert_not_called()

    def test_background_code_prewarms_docs_only(self):
        """--background-code must not prewarm the code model in the foreground."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models") as prewarm:
                with patch.object(self.mod, "build_index"):
                    with patch.object(self.mod, "_spawn_background_code_build"):
                        with redirect_stdout(io.StringIO()):
                            self.mod.main(["--root", "/tmp/repo", "--background-code"])
        prewarm.assert_called_once_with(include_code=False, code_only=False, precision_check=ANY, root=Path("/tmp/repo").resolve())

    def test_background_code_builds_docs_only_in_foreground(self):
        """--background-code must call build_index with include_code=False and code_only=False."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models"):
                with patch.object(self.mod, "build_index") as build_index:
                    with patch.object(self.mod, "_spawn_background_code_build"):
                        with redirect_stdout(io.StringIO()):
                            self.mod.main(["--root", "/tmp/repo", "--background-code"])
        _, kwargs = build_index.call_args
        self.assertFalse(kwargs.get("include_code", True))
        self.assertFalse(kwargs.get("code_only", True))

    def test_background_code_spawns_background_process(self):
        """--background-code must call _spawn_background_code_build after docs build."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models"):
                with patch.object(self.mod, "build_index"):
                    with patch.object(self.mod, "_spawn_background_code_build") as spawn:
                        with redirect_stdout(io.StringIO()):
                            self.mod.main(["--root", "/tmp/repo", "--background-code"])
        spawn.assert_called_once()

    def test_detached_layer_leaves_retired_memory_variable_inert(self):
        args = MagicMock(
            full=False,
            rechunk=False,
            include_tests=False,
            include_generated=False,
            verbose=False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            root.joinpath(".wavefoundry", "index").mkdir(parents=True)
            with patch.dict(
                os.environ,
                {"WAVEFOUNDRY_MEMORY_BACKFILL_RUN_ID": "run-receipt"},
            ), patch.object(
            self.mod.subprocess_util,
            "windowless_pythonw",
            return_value=None,
            ), patch.object(
            self.mod,
            "_tool_venv_python",
            return_value=Path(sys.executable),
            ), patch.object(
            self.mod.subprocess_util,
            "isolated_popen",
            return_value=MagicMock(pid=123),
            ) as popen:
                self.mod._spawn_background_semantic_build(root, args, "code")
        child_env = popen.call_args.kwargs["env"]
        self.assertEqual(child_env.get("WAVEFOUNDRY_MEMORY_BACKFILL_RUN_ID"), "run-receipt")

    def test_include_code_takes_precedence_over_background_code(self):
        """--include-code with --background-code should behave as --include-code (synchronous)."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models") as prewarm:
                with patch.object(self.mod, "build_index") as build_index:
                    with patch.object(self.mod, "_spawn_background_code_build") as spawn:
                        with redirect_stdout(io.StringIO()):
                            self.mod.main(["--root", "/tmp/repo", "--include-code", "--background-code"])
        prewarm.assert_called_once_with(include_code=True, code_only=False, precision_check=ANY, root=Path("/tmp/repo").resolve())
        _, kwargs = build_index.call_args
        self.assertTrue(kwargs.get("include_code", False))
        self.assertFalse(kwargs.get("code_only", False))
        spawn.assert_not_called()

    def test_background_docs_prewarms_code_model_only(self):
        """--background-docs must not prewarm the docs model in the foreground."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models") as prewarm:
                with patch.object(self.mod, "build_index"):
                    with patch.object(self.mod, "_spawn_background_docs_build"):
                        with redirect_stdout(io.StringIO()):
                            self.mod.main(["--root", "/tmp/repo", "--background-docs"])
        prewarm.assert_called_once_with(include_code=True, code_only=True, precision_check=ANY, root=Path("/tmp/repo").resolve())

    def test_background_docs_builds_code_only_in_foreground(self):
        """--background-docs must build only the code layer before spawning docs."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models"):
                with patch.object(self.mod, "build_index") as build_index:
                    with patch.object(self.mod, "_spawn_background_docs_build"):
                        with redirect_stdout(io.StringIO()):
                            self.mod.main(["--root", "/tmp/repo", "--background-docs"])
        _, kwargs = build_index.call_args
        self.assertTrue(kwargs.get("include_code", False))
        self.assertTrue(kwargs.get("code_only", False))

    def test_background_docs_spawns_background_process(self):
        """--background-docs must call _spawn_background_docs_build after the code build."""
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models"):
                with patch.object(self.mod, "build_index"):
                    with patch.object(self.mod, "_spawn_background_docs_build") as spawn:
                        with redirect_stdout(io.StringIO()):
                            self.mod.main(["--root", "/tmp/repo", "--background-docs"])
        spawn.assert_called_once()

    def test_docs_and_code_only_flags_are_mutually_exclusive(self):
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models") as prewarm:
                with patch.object(self.mod, "build_index") as build_index:
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        rc = self.mod.main(["--root", "/tmp/repo", "--docs-only", "--code-only"])
        self.assertEqual(rc, 2)
        self.assertIn("mutually exclusive", stderr.getvalue())
        prewarm.assert_not_called()
        build_index.assert_not_called()

    def test_background_layer_flags_are_mutually_exclusive(self):
        with self._runtime_patches():
            with patch.object(self.mod, "prewarm_models") as prewarm:
                with patch.object(self.mod, "build_index") as build_index:
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        rc = self.mod.main(["--root", "/tmp/repo", "--background-code", "--background-docs"])
        self.assertEqual(rc, 2)
        self.assertIn("cannot be combined", stderr.getvalue())
        prewarm.assert_not_called()
        build_index.assert_not_called()


class PublicTrustBundleTests(unittest.TestCase):
    def test_order_matches_setup_and_filters_duplicate_and_missing_paths(self):
        import trust_bundles

        setup = load_setup_index()
        with tempfile.TemporaryDirectory() as tmp:
            expected = [str(Path(tmp) / name) for name in
                        ("codex", "claude", "node", "ssl", "requests", "os-a", "os-b", "certifi")]
            for name in expected:
                Path(name).touch()
            settings = dict(zip(
                ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS",
                 "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"), expected[:5], strict=True))
            platform = [expected[4], str(Path(tmp) / "missing"), expected[5], expected[6]]
            with patch.dict(os.environ, settings), \
                 patch.object(trust_bundles, "_OS_CA_BUNDLE_CANDIDATES", platform), \
                 patch.object(trust_bundles, "_certifi_default_bundle", return_value=expected[-1]):
                self.assertEqual(trust_bundles.trust_bundle_candidates(), expected)
                self.assertEqual(setup._os_trust_store_candidates(), expected)
                self.assertEqual(setup._os_trust_store_bundle(), expected[0])

    def test_fresh_import_and_verifying_context_preserve_environment(self):
        # Self-signed, public test CA. The private key was discarded at generation.
        certificate = """-----BEGIN CERTIFICATE-----
MIIBoTCCAUegAwIBAgIUUHQ0f24nEeDMXuiUd6Z31kytTTQwCgYIKoZIzj0EAwIw
JjEkMCIGA1UEAwwbV2F2ZWZvdW5kcnkgb2ZmbGluZSB0ZXN0IENBMB4XDTI2MTEy
NDIxMzMyMVoXDTM2MTEyMTIxMzMyMVowJjEkMCIGA1UEAwwbV2F2ZWZvdW5kcnkg
b2ZmbGluZSB0ZXN0IENBMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEgdwlHUVM
T57BokD0o6rISVAlcLo0uzsadDraTGfRc2reGodsP+LSRu6Aa8Fl63wdGbGUi9Uz
4fnckC3Ez7f7tqNTMFEwHQYDVR0OBBYEFGRjfgc+6NnRe8WHv4MfVS7FeMa6MB8G
A1UdIwQYMBaAFGRjfgc+6NnRe8WHv4MfVS7FeMa6MA8GA1UdEwEB/wQFMAMBAf8w
CgYIKoZIzj0EAwIDSAAwRQIga+mxfueCIDBQswsZD7zZh3KYPDIm0yewegwxzEnj
JW4CIQC2Pxkmytg1YsTfQKIY+mw28XsuSRzvLNFSa1YrNdiKRA==
-----END CERTIFICATE-----
"""
        child = textwrap.dedent("""
            import os
            import ssl
            import sys

            sys.path.insert(0, sys.argv[1])
            before = dict(os.environ)
            from trust_bundles import trust_bundle_candidates
            assert dict(os.environ) == before
            paths = trust_bundle_candidates()
            assert dict(os.environ) == before
            assert paths[0] == sys.argv[2]
            assert "setup_index" not in sys.modules
            context = ssl.create_default_context(cafile=paths[0])
            assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
            assert context.cert_store_stats()["x509_ca"] == 1
            assert dict(os.environ) == before
        """)
        with tempfile.TemporaryDirectory() as tmp:
            ca = Path(tmp) / "ca.pem"
            ca.write_text(certificate, encoding="ascii")
            env = os.environ.copy()
            for var in ("HF_HUB_DISABLE_XET", "FASTEMBED_CACHE_PATH", "ORT_DISABLE_TELEMETRY",
                        "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE",
                        "REQUESTS_CA_BUNDLE"):
                env.pop(var, None)
            env["CODEX_CA_CERTIFICATE"] = str(ca)
            result = subprocess.run([sys.executable, "-IB", "-c", child, str(SCRIPTS_ROOT), str(ca)],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)


class TlsTrustStoreFallbackTests(unittest.TestCase):
    """1p7iu: model-fetch OS-trust-store fallback on CERTIFICATE_VERIFY_FAILED (verification stays ON)."""

    def setUp(self):
        self.mod = load_setup_index()

    def test_is_cert_verify_error_detects_chain(self):
        inner = Exception("certificate verify failed: unable to get local issuer certificate")
        outer = RuntimeError("model download failed")
        outer.__cause__ = inner
        self.assertTrue(self.mod._is_cert_verify_error(outer))
        self.assertFalse(self.mod._is_cert_verify_error(RuntimeError("connection reset by peer")))

    def test_os_trust_store_bundle_honors_preset_env(self):
        with tempfile.NamedTemporaryFile(suffix=".crt") as f:
            with patch.dict(os.environ, {"SSL_CERT_FILE": f.name}, clear=False):
                for var in ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE"):
                    os.environ.pop(var, None)
                self.assertEqual(self.mod._os_trust_store_bundle(), f.name)

    # ── Wave 1p7s6: host-agent CA-bundle discovery ─────────────────────────────

    def _clear_ca_env(self):
        for var in ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
            os.environ.pop(var, None)

    def test_each_ca_env_var_honored(self):
        # 1p7s6 AC-1/AC-4: every CA env var is a recognized candidate when it points at a real file.
        for var in ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
            with self.subTest(var=var), tempfile.NamedTemporaryFile(suffix=".crt") as f:
                with patch.dict(os.environ, {}, clear=False):
                    self._clear_ca_env()
                    os.environ[var] = f.name
                    self.assertIn(f.name, self.mod._os_trust_store_candidates(),
                                  f"{var} should be a recognized CA candidate")

    def test_codex_var_takes_precedence_over_ssl_cert_file(self):
        # 1p7s6 AC-1/AC-4: CODEX_CA_CERTIFICATE beats a set SSL_CERT_FILE; SSL_CERT_FILE is PRESERVED
        # as a later candidate (operator's value is never silently discarded).
        with tempfile.NamedTemporaryFile(suffix=".crt") as codex, tempfile.NamedTemporaryFile(suffix=".crt") as ssl_:
            with patch.dict(os.environ, {}, clear=False):
                self._clear_ca_env()
                os.environ["CODEX_CA_CERTIFICATE"] = codex.name
                os.environ["SSL_CERT_FILE"] = ssl_.name
                candidates = self.mod._os_trust_store_candidates()
                self.assertEqual(self.mod._os_trust_store_bundle(), codex.name)  # codex wins
                self.assertLess(candidates.index(codex.name), candidates.index(ssl_.name))  # codex first
                self.assertIn(ssl_.name, candidates)  # operator SSL_CERT_FILE preserved as a candidate

    def test_node_extra_ca_certs_is_host_candidate_before_generic_ca_vars(self):
        with tempfile.NamedTemporaryFile(suffix=".crt") as node, tempfile.NamedTemporaryFile(suffix=".crt") as ssl_:
            with patch.dict(os.environ, {}, clear=False):
                self._clear_ca_env()
                os.environ["NODE_EXTRA_CA_CERTS"] = node.name
                os.environ["SSL_CERT_FILE"] = ssl_.name
                candidates = self.mod._os_trust_store_candidates()
                self.assertEqual(self.mod._os_trust_store_bundle(), node.name)
                self.assertLess(candidates.index(node.name), candidates.index(ssl_.name))

    def test_candidates_end_with_certifi_default(self):
        # 1p7s6 Req 5: certifi default is the LAST resort.
        with patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            certifi_default = self.mod._certifi_default_bundle()
            candidates = self.mod._os_trust_store_candidates()
            if certifi_default is not None:
                self.assertIn(certifi_default, candidates)
                self.assertEqual(candidates[-1], certifi_default, "certifi default must be the last candidate")

    def test_warm_model_proactive_preconfig_skips_failed_first_attempt(self):
        # 1p7s6 AC-2: a host-agent var set + stack CA unset → the bundle is configured BEFORE the first
        # attempt, so the first _build() succeeds (no guaranteed-fail certifi round-trip).
        good = MagicMock()
        good.embed.return_value = iter([[0.1, 0.2]])
        te = MagicMock(return_value=good)  # first attempt succeeds (proactive bundle already applied)
        hf = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".crt") as codex, \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te), "huggingface_hub": hf}):
            self._clear_ca_env()
            os.environ["CODEX_CA_CERTIFICATE"] = codex.name
            self.mod._warm_model("Snowflake/snowflake-arctic-embed-s", local_files_only=False)
            self.assertEqual(te.call_count, 1, "proactive pre-config must make the first attempt succeed")
            # Configured from the host-agent bundle BEFORE the first attempt.
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), codex.name)
            self.assertEqual(os.environ.get("REQUESTS_CA_BUNDLE"), codex.name)
            hf.close_session.assert_called()  # session rebuilt for the proactive bundle

    def test_warm_model_iterates_to_platform_store_when_host_bundle_fails(self):
        # 1p7s6 AC-2/Req 5: a host-agent bundle that ITSELF fails cert-verify degrades to the next
        # candidate (the platform store) rather than hard-failing.
        cert_exc = Exception("SSLError: certificate verify failed: unable to get local issuer certificate")
        good = MagicMock()
        good.embed.return_value = iter([[0.1, 0.2]])
        # proactive attempt (host bundle) fails cert; iteration to platform store succeeds.
        te = MagicMock(side_effect=[cert_exc, good])
        hf = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".crt") as codex, \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(self.mod, "_os_trust_store_candidates",
                          return_value=[codex.name, "/etc/ssl/certs/platform.crt"]), \
             patch.object(self.mod, "_host_agent_ca_bundle", return_value=codex.name), \
             patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te), "huggingface_hub": hf}):
            self._clear_ca_env()
            os.environ["CODEX_CA_CERTIFICATE"] = codex.name
            self.mod._warm_model("Snowflake/snowflake-arctic-embed-s", local_files_only=False)
            self.assertEqual(te.call_count, 2, "host bundle fails → iterate to platform store")
            # Winning (platform) bundle left in place (operator stack env was unset).
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), "/etc/ssl/certs/platform.crt")

    def test_warm_model_iterates_to_certifi_default_last(self):
        # 1p7s6 Req 5/AC-4: when host + platform candidates fail, the certifi default is the last resort.
        cert_exc = Exception("SSLError: certificate verify failed: unable to get local issuer certificate")
        good = MagicMock()
        good.embed.return_value = iter([[0.1, 0.2]])
        # certifi-default is the last candidate; host + platform fail, certifi succeeds.
        te = MagicMock(side_effect=[cert_exc, cert_exc, good])
        hf = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".crt") as codex, \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(self.mod, "_os_trust_store_candidates",
                          return_value=[codex.name, "/etc/ssl/certs/platform.crt", "/certifi/cacert.pem"]), \
             patch.object(self.mod, "_host_agent_ca_bundle", return_value=codex.name), \
             patch.object(self.mod, "_certifi_default_bundle", return_value="/certifi/cacert.pem"), \
             patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te), "huggingface_hub": hf}):
            self._clear_ca_env()
            os.environ["CODEX_CA_CERTIFICATE"] = codex.name
            self.mod._warm_model("Snowflake/snowflake-arctic-embed-s", local_files_only=False)
            self.assertEqual(te.call_count, 3, "iterate host → platform → certifi default last")
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), "/certifi/cacert.pem")

    def test_warm_model_retries_with_os_bundle_on_cert_failure(self):
        # 1p7s6: reactive path (no host-agent var) — first attempt (certifi) fails, candidate iteration
        # tries the resolved OS bundle and succeeds.
        cert_exc = Exception("SSLError: certificate verify failed: unable to get local issuer certificate")
        good = MagicMock()
        good.embed.return_value = iter([[0.1, 0.2]])
        te = MagicMock(side_effect=[cert_exc, good])  # first ctor raises cert error, retry returns good
        hf = MagicMock()
        with patch.dict(os.environ, {}, clear=False), \
             patch.object(self.mod, "_os_trust_store_candidates", return_value=["/os/ca.crt"]), \
             patch.object(self.mod, "_certifi_default_bundle", return_value=None), \
             patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te), "huggingface_hub": hf}):
            self._clear_ca_env()
            self.mod._warm_model("Snowflake/snowflake-arctic-embed-s", local_files_only=False)
            self.assertEqual(te.call_count, 2, "should retry once after the cert failure")
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), "/os/ca.crt")
            self.assertEqual(os.environ.get("REQUESTS_CA_BUNDLE"), "/os/ca.crt")
            # CRITICAL: hf_hub caches a global httpx.Client whose SSL context is built once against
            # certifi — without resetting it, the env change is a no-op and the retry fails identically.
            hf.close_session.assert_called()

    def test_warm_model_restores_operator_env_after_run(self):
        # 1p7s6 Req 2/3: a set operator SSL_CERT_FILE is never silently discarded — per-attempt env
        # mutation is scoped and the operator's original value survives the function.
        cert_exc = Exception("SSLError: certificate verify failed: unable to get local issuer certificate")
        good = MagicMock()
        good.embed.return_value = iter([[0.1, 0.2]])
        te = MagicMock(side_effect=[cert_exc, good])
        hf = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".crt") as operator_ca, \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(self.mod, "_os_trust_store_candidates",
                          return_value=[operator_ca.name, "/etc/ssl/certs/platform.crt"]), \
             patch.object(self.mod, "_certifi_default_bundle", return_value=None), \
             patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te), "huggingface_hub": hf}):
            self._clear_ca_env()
            os.environ["SSL_CERT_FILE"] = operator_ca.name  # operator's explicit setting
            self.mod._warm_model("Snowflake/snowflake-arctic-embed-s", local_files_only=False)
            # Operator's original SSL_CERT_FILE survives (restored after the iteration swapped it).
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), operator_ca.name)

    def test_warm_model_restores_operator_env_on_all_candidates_fail(self):
        # 1p7s6 pre-close (security): operator sets SSL_CERT_FILE; EVERY candidate fails cert-verify →
        # ModelPrewarmError, AND the operator's original SSL_CERT_FILE must be restored (never left
        # clobbered with a last-tried bundle — a leaked trust anchor).
        cert_exc = Exception("SSLError: certificate verify failed: unable to get local issuer certificate")
        te = MagicMock(side_effect=cert_exc)  # every attempt fails cert-verify
        hf = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".crt") as operator_ca, \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(self.mod, "_os_trust_store_candidates",
                          return_value=[operator_ca.name, "/etc/ssl/certs/platform.crt", "/certifi/cacert.pem"]), \
             patch.object(self.mod, "_certifi_default_bundle", return_value=None), \
             patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te), "huggingface_hub": hf}):
            self._clear_ca_env()
            os.environ["SSL_CERT_FILE"] = operator_ca.name
            with self.assertRaises(self.mod.ModelPrewarmError):
                self.mod._warm_model("Snowflake/snowflake-arctic-embed-s", local_files_only=False)
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), operator_ca.name,
                             "operator SSL_CERT_FILE must survive an all-candidates-fail exit")

    def test_warm_model_restores_operator_env_on_non_cert_error_mid_retry(self):
        # 1p7s6 pre-close (security): operator sets SSL_CERT_FILE; first attempt cert-fails, a retry
        # candidate raises a NON-cert error (re-raised) → the operator's original env is still restored.
        cert_exc = Exception("SSLError: certificate verify failed: unable to get local issuer certificate")
        non_cert = RuntimeError("disk full")
        te = MagicMock(side_effect=[cert_exc, non_cert])  # first cert-fails, retry hits a non-cert error
        hf = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".crt") as operator_ca, \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(self.mod, "_os_trust_store_candidates",
                          return_value=[operator_ca.name, "/etc/ssl/certs/platform.crt"]), \
             patch.object(self.mod, "_certifi_default_bundle", return_value=None), \
             patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te), "huggingface_hub": hf}):
            self._clear_ca_env()
            os.environ["SSL_CERT_FILE"] = operator_ca.name
            with self.assertRaises(RuntimeError):
                self.mod._warm_model("Snowflake/snowflake-arctic-embed-s", local_files_only=False)
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), operator_ca.name,
                             "operator SSL_CERT_FILE must survive a non-cert-error retry exit")

    def test_warm_model_does_not_retry_non_cert_error(self):
        te = MagicMock(side_effect=RuntimeError("disk full"))
        with patch.object(self.mod, "_embedding_providers_for_setup", return_value=["CPUExecutionProvider"]), \
             patch.dict(sys.modules, {"fastembed": MagicMock(TextEmbedding=te)}):
            with self.assertRaises(RuntimeError):
                self.mod._warm_model("m", local_files_only=False)
            self.assertEqual(te.call_count, 1, "non-cert errors must not trigger the OS-bundle retry")

    def test_no_path_disables_tls_verification(self):
        # 1p7iu AC-3: the fallback only swaps the CA bundle — it must NEVER disable verification.
        src = SETUP_INDEX_PATH.read_text(encoding="utf-8")
        self.assertNotIn("_create_unverified_context", src)
        self.assertNotIn("CERT_NONE", src)
        self.assertNotIn("verify=False", src)


class UvSslCertFileIsolationTests(unittest.TestCase):
    """Wave 1p8tf: uv must not inherit SSL_CERT_FILE (its exclusive trust anchor); pip consumers
    get a merged superset; a plain environment is unchanged; the per-store ladder is untouched."""

    def setUp(self):
        self.mod = load_setup_index()

    def _clear_ca_env(self):
        for var in ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS",
                    "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "SSL_CERT_DIR", "UV_NATIVE_TLS"):
            os.environ.pop(var, None)

    def test_uv_env_scrubs_cert_vars_and_sets_native_tls(self):
        # AC-1: uv child env drops the exclusive-anchor vars and sets UV_NATIVE_TLS; os.environ intact.
        with patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            os.environ["SSL_CERT_FILE"] = "/corp/root.pem"
            os.environ["REQUESTS_CA_BUNDLE"] = "/corp/root.pem"
            os.environ["SSL_CERT_DIR"] = "/corp/certs"
            env = self.mod._uv_install_env()
            self.assertIsNotNone(env)
            self.assertNotIn("SSL_CERT_FILE", env)
            self.assertNotIn("REQUESTS_CA_BUNDLE", env)
            self.assertNotIn("SSL_CERT_DIR", env)
            self.assertEqual(env.get("UV_NATIVE_TLS"), "1")
            # os.environ is not mutated by building the scoped env
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), "/corp/root.pem")

    def test_uv_env_none_when_no_cert_vars(self):
        # AC-2/AC-5: a plain environment is left untouched (inherit), not forced through native-TLS.
        with patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            self.assertIsNone(self.mod._uv_install_env())

    def test_merged_bundle_is_superset_and_dedupes(self):
        # AC-3: union of multiple stores, deduped by certificate block.
        cert_a = "-----BEGIN CERTIFICATE-----\nAAAAcorp\n-----END CERTIFICATE-----"
        cert_b = "-----BEGIN CERTIFICATE-----\nBBBBpublic\n-----END CERTIFICATE-----"
        with tempfile.TemporaryDirectory() as d:
            fa = Path(d) / "a.pem"; fa.write_text(cert_a + "\n", encoding="utf-8")
            fb = Path(d) / "b.pem"; fb.write_text(cert_b + "\n", encoding="utf-8")
            fdup = Path(d) / "dup.pem"; fdup.write_text(cert_a + "\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=False):
                self._clear_ca_env()
                os.environ["SSL_CERT_FILE"] = str(fa)  # signals a corp/proxy trust setup
                with patch.object(self.mod, "_os_trust_store_candidates",
                                  return_value=[str(fa), str(fb), str(fdup)]):
                    merged = self.mod._merged_trust_bundle()
                    self.assertIsNotNone(merged)
                    text = Path(merged).read_text(encoding="utf-8")
                    self.assertIn("AAAAcorp", text)
                    self.assertIn("BBBBpublic", text)
                    self.assertEqual(text.count("AAAAcorp"), 1, "duplicate cert must be deduped")

    def test_merged_bundle_tolerates_unreadable_candidate(self):
        # AC-3: an unreadable/missing candidate is skipped, not fatal.
        cert_a = "-----BEGIN CERTIFICATE-----\nAAAA1\n-----END CERTIFICATE-----"
        cert_b = "-----BEGIN CERTIFICATE-----\nBBBB1\n-----END CERTIFICATE-----"
        with tempfile.TemporaryDirectory() as d:
            fa = Path(d) / "a.pem"; fa.write_text(cert_a + "\n", encoding="utf-8")
            fb = Path(d) / "b.pem"; fb.write_text(cert_b + "\n", encoding="utf-8")
            missing = str(Path(d) / "does-not-exist.pem")
            with patch.dict(os.environ, {}, clear=False):
                self._clear_ca_env()
                os.environ["CODEX_CA_CERTIFICATE"] = str(fa)
                with patch.object(self.mod, "_os_trust_store_candidates",
                                  return_value=[str(fa), missing, str(fb)]):
                    merged = self.mod._merged_trust_bundle()
                    self.assertIsNotNone(merged)
                    text = Path(merged).read_text(encoding="utf-8")
                    self.assertIn("AAAA1", text)
                    self.assertIn("BBBB1", text)

    def test_merged_bundle_none_in_plain_env(self):
        # AC-5: no corp/host-agent material → no merged bundle (default certifi/OS path unchanged).
        with patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            self.assertIsNone(self.mod._merged_trust_bundle())

    def test_pip_env_points_at_merged_superset(self):
        # AC-3/Req 1: pip is pointed at the merged superset so it reaches PyPI in either topology.
        with patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            os.environ["SSL_CERT_FILE"] = "/corp/root.pem"
            with patch.object(self.mod, "_merged_trust_bundle", return_value="/cache/merged.pem"):
                env = self.mod._pip_tls_env()
                self.assertIsNotNone(env)
                self.assertEqual(env.get("SSL_CERT_FILE"), "/cache/merged.pem")
                self.assertEqual(env.get("REQUESTS_CA_BUNDLE"), "/cache/merged.pem")

    def test_pip_env_none_in_plain_env(self):
        # AC-5: plain env → pip inherits unchanged.
        with patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            with patch.object(self.mod, "_merged_trust_bundle", return_value=None):
                self.assertIsNone(self.mod._pip_tls_env())

    def test_warm_model_ladder_functions_unchanged(self):
        # AC-4: the prior per-store ladder accessors are preserved (not reworked by this change).
        src = SETUP_INDEX_PATH.read_text(encoding="utf-8")
        self.assertIn("def _os_trust_store_candidates(", src)
        self.assertIn("def _os_trust_store_bundle(", src)
        self.assertIn("def _warm_model(", src)


class CaBundleProactiveApplyTests(unittest.TestCase):
    """Wave 1p939: ``ensure_ca_bundle_applied`` / ``raise_with_ca_bundle_diagnostic`` — the
    proactive CA-bundle path used by non-setup launchers (accel_embedder, server_impl) that don't
    go through ``_warm_model``'s full retry ladder."""

    def setUp(self):
        self.mod = load_setup_index()
        self.mod._ca_bundle_apply_attempted = False

    def _clear_ca_env(self):
        for var in ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
            os.environ.pop(var, None)

    def test_applies_host_agent_bundle_when_stack_env_unset(self):
        # AC-1: a host-agent CA var present + no operator stack env → applied.
        with tempfile.NamedTemporaryFile(suffix=".crt") as codex, \
             patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            os.environ["CODEX_CA_CERTIFICATE"] = codex.name
            self.mod.ensure_ca_bundle_applied()
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), codex.name)
            self.assertEqual(os.environ.get("REQUESTS_CA_BUNDLE"), codex.name)

    def test_no_op_in_plain_env(self):
        # AC-3: no host-agent/operator CA var set → no mutation, no candidate resolution attempted.
        with patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            with patch.object(self.mod, "_apply_ca_bundle") as apply_mock:
                self.mod.ensure_ca_bundle_applied()
                apply_mock.assert_not_called()
            self.assertNotIn("SSL_CERT_FILE", os.environ)

    def test_idempotent_single_application_per_process(self):
        # AC-3: only the first call does real work; later calls in the same process are no-ops,
        # even if the env changes between calls.
        with tempfile.NamedTemporaryFile(suffix=".crt") as codex, \
             patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            os.environ["CODEX_CA_CERTIFICATE"] = codex.name
            with patch.object(self.mod, "_apply_ca_bundle") as apply_mock:
                self.mod.ensure_ca_bundle_applied()
                self.mod.ensure_ca_bundle_applied()
                self.mod.ensure_ca_bundle_applied()
                apply_mock.assert_called_once()

    def test_operator_stack_env_always_wins(self):
        # Operator-set SSL_CERT_FILE must never be overridden by a host-agent var.
        with tempfile.NamedTemporaryFile(suffix=".crt") as codex, \
             tempfile.NamedTemporaryFile(suffix=".crt") as operator, \
             patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            os.environ["CODEX_CA_CERTIFICATE"] = codex.name
            os.environ["SSL_CERT_FILE"] = operator.name
            self.mod.ensure_ca_bundle_applied()
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), operator.name)

    def test_raise_with_ca_bundle_diagnostic_wraps_cert_verify_error(self):
        # AC-4: a persisting CERTIFICATE_VERIFY_FAILED is wrapped with operator CA-var guidance.
        exc = Exception("SSLError: certificate verify failed: unable to get local issuer certificate")
        with self.assertRaises(self.mod.ModelPrewarmError) as ctx:
            self.mod.raise_with_ca_bundle_diagnostic("Snowflake/snowflake-arctic-embed-s", exc)
        self.assertIn("CERTIFICATE_VERIFY_FAILED", str(ctx.exception))
        self.assertIn("NODE_EXTRA_CA_CERTS", str(ctx.exception))
        self.assertIs(ctx.exception.__cause__, exc)

    def test_raise_with_ca_bundle_diagnostic_passes_through_other_errors(self):
        # A non-cert error must be re-raised unchanged, not wrapped.
        exc = ConnectionError("connection reset by peer")
        with self.assertRaises(ConnectionError) as ctx:
            self.mod.raise_with_ca_bundle_diagnostic("Snowflake/snowflake-arctic-embed-s", exc)
        self.assertIs(ctx.exception, exc)

    def test_apply_lock_exists_for_thread_safety(self):
        # Wave 1p939 (delivery-phase fix, code-reviewer finding): the check-then-set on
        # _ca_bundle_apply_attempted is lock-protected — two threads in the long-lived MCP server
        # process must not both pass the early-return check before either sets the flag.
        self.assertIsInstance(self.mod._ca_bundle_apply_lock, type(threading.Lock()))


class RetryWithCaBundleLadderTests(unittest.TestCase):
    """Wave 1p939 (delivery-phase fix): ``retry_with_ca_bundle_ladder`` — the REACTIVE candidate
    ladder (host-agent -> operator -> platform OS-bundle paths -> certifi default) that
    ``ensure_ca_bundle_applied()`` alone does not cover. Closes the delivery-phase council's
    strongest_challenge: the proactive-only helper left non-setup launchers broken in any
    corporate-proxy environment whose only working trust rung is an OS-bundle file."""

    def setUp(self):
        self.mod = load_setup_index()
        self.mod._ca_bundle_apply_attempted = False

    def _clear_ca_env(self):
        for var in ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
            os.environ.pop(var, None)

    def test_returns_on_first_success_no_candidates_tried(self):
        calls = []

        def attempt():
            calls.append(1)
            return "ok"

        with patch.object(self.mod, "_os_trust_store_candidates") as candidates:
            result = self.mod.retry_with_ca_bundle_ladder(attempt, "Snowflake/snowflake-arctic-embed-s")
        self.assertEqual(result, "ok")
        self.assertEqual(len(calls), 1)
        candidates.assert_not_called()

    def test_passes_through_non_cert_error_without_retry(self):
        def attempt():
            raise ConnectionError("connection reset by peer")

        with patch.object(self.mod, "_os_trust_store_candidates") as candidates:
            with self.assertRaises(ConnectionError):
                self.mod.retry_with_ca_bundle_ladder(attempt, "Snowflake/snowflake-arctic-embed-s")
        candidates.assert_not_called()

    def test_retries_candidates_on_cert_failure_until_success(self):
        cert_exc = Exception("certificate verify failed: unable to get local issuer certificate")
        calls = []

        def attempt():
            calls.append(1)
            if len(calls) < 3:
                raise cert_exc
            return "resolved"

        with tempfile.NamedTemporaryFile(suffix=".crt") as c1, \
             tempfile.NamedTemporaryFile(suffix=".crt") as c2, \
             patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            with patch.object(self.mod, "_os_trust_store_candidates", return_value=[c1.name, c2.name]):
                result = self.mod.retry_with_ca_bundle_ladder(attempt, "Snowflake/snowflake-arctic-embed-s")
            self.assertEqual(os.environ.get("SSL_CERT_FILE"), c2.name, "last applied candidate stuck (no restore)")
        self.assertEqual(result, "resolved")
        self.assertEqual(len(calls), 3, "initial attempt + 2 candidate retries")

    def test_raises_diagnostic_when_all_candidates_exhausted(self):
        cert_exc = Exception("certificate verify failed: unable to get local issuer certificate")

        def attempt():
            raise cert_exc

        with tempfile.NamedTemporaryFile(suffix=".crt") as c1, patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            with patch.object(self.mod, "_os_trust_store_candidates", return_value=[c1.name]):
                with self.assertRaises(self.mod.ModelPrewarmError) as ctx:
                    self.mod.retry_with_ca_bundle_ladder(attempt, "Snowflake/snowflake-arctic-embed-s")
        self.assertIn("CERTIFICATE_VERIFY_FAILED", str(ctx.exception))
        self.assertIs(ctx.exception.__cause__, cert_exc)

    def test_skips_candidate_already_applied_via_stack_env(self):
        # The proactive step (ensure_ca_bundle_applied) may already have set SSL_CERT_FILE to the
        # host-agent bundle before the first attempt; the reactive ladder must not retry that exact
        # candidate redundantly.
        cert_exc = Exception("certificate verify failed: unable to get local issuer certificate")
        calls = []

        def attempt():
            calls.append(1)
            raise cert_exc

        with tempfile.NamedTemporaryFile(suffix=".crt") as already_tried, \
             tempfile.NamedTemporaryFile(suffix=".crt") as untried, \
             patch.dict(os.environ, {}, clear=False):
            self._clear_ca_env()
            os.environ["SSL_CERT_FILE"] = already_tried.name
            with patch.object(self.mod, "_os_trust_store_candidates", return_value=[already_tried.name, untried.name]):
                with self.assertRaises(self.mod.ModelPrewarmError):
                    self.mod.retry_with_ca_bundle_ladder(attempt, "Snowflake/snowflake-arctic-embed-s")
        self.assertEqual(len(calls), 2, "initial attempt (against already_tried) + 1 retry (untried only)")


class InstallIsolationTests(unittest.TestCase):
    """Wave 1zicq: setup and upgrade installs keep repository uv configuration out, run from the
    tool-venv base with absolute paths, and bootstrap only the pinned uv wheel when no uv exists."""

    def setUp(self):
        self.mod = load_setup_index()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve() / "tool-venv"
        env = patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(self.base)})
        env.start()
        self.addCleanup(env.stop)

    def _run_install(self, venv_python, *, uv):
        with patch.object(self.mod, "_uv_bin", return_value=uv), \
                patch.object(self.mod, "_bootstrap_uv", return_value=None), \
                patch.object(self.mod, "_uv_config_args", return_value=["--no-config"]), \
                patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.mod._install_deps(["fastembed"], venv_python)
        return run.call_args_list[0].args[0], run.call_args_list[0].kwargs

    def test_uv_install_passes_config_isolation_and_runs_from_the_venv_base(self):
        cmd, kwargs = self._run_install(FAKE_VENV_PYTHON, uv=Path("/fake/uv"))
        self.assertEqual(cmd[1:4], ["pip", "install", "--no-config"])
        self.assertEqual(cmd[cmd.index("--python") + 1], os.path.abspath(FAKE_VENV_PYTHON))
        self.assertEqual(kwargs["cwd"], str(self.base))

    def _refused_install(self, venv_python):
        """Run ``_install_deps`` with no uv and a failed bootstrap; return (install calls, stderr)."""
        err = io.StringIO()
        with patch.object(self.mod, "_uv_bin", return_value=None), \
                patch.object(self.mod, "_bootstrap_uv", return_value=None), \
                patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                redirect_stdout(io.StringIO()), redirect_stderr(err):
            with self.assertRaises(SystemExit) as raised:
                self.mod._install_deps(["fastembed"], venv_python)
        self.assertEqual(raised.exception.code, 2)
        return run.call_args_list, err.getvalue()

    def assert_uv_required_refusal(self, message, command=None):
        # Wave 1zls6 (Requirement 1): what the refusal must tell the operator.
        if command is None:
            command = "the selected repository's local setup launcher"
        self.assertIn("only through uv", message)
        self.assertIn("package-age guard", message)
        self.assertIn("nothing was installed", message)
        self.assertIn(command, message)
        self.assertIn("hash-verified uv bootstrap", message)
        self.assertIn("UV_INDEX_URL", message)
        self.assertIn("pip's settings", message)
        self.assertIn("https://docs.astral.sh/uv/", message)
        self.assertIn("OS package manager", message)
        self.assertIn("`pipx install uv`", message)
        self.assertIn("Do not install the dependencies with pip by hand", message)
        self.assertNotIn("Falling back", message)

    def test_unknown_repository_refusal_is_non_executable_on_both_platforms(self):
        for windows in (True, False):
            with self.subTest(windows=windows):
                self.assert_uv_required_refusal(self.mod._uv_required_message(windows=windows))

    def test_no_uv_refuses_without_running_any_install(self):
        # Wave 1zls6 (AC-1): with no uv and the bootstrap returning None, nothing runs and setup stops.
        calls, err = self._refused_install(FAKE_VENV_PYTHON)
        self.assertEqual(calls, [])
        self.assert_uv_required_refusal(err)

    def test_the_refusal_names_the_windows_command_form(self):
        from setup_commands import setup_command
        root = "C:\\Chosen project"
        message = self.mod._uv_required_message(root=root, windows=True)
        self.assert_uv_required_refusal(message, command=setup_command(root, windows=True))
        self.assertNotIn("`wf setup`", message)

    def test_a_relative_interpreter_path_is_made_absolute(self):
        relative = Path("rel") / "venv" / "bin" / "python"
        cmd, _ = self._run_install(relative, uv=Path("/fake/uv"))
        self.assertEqual(cmd[cmd.index("--python") + 1], os.path.abspath(relative))
        calls, err = self._refused_install(relative)
        self.assertEqual(calls, [])
        self.assert_uv_required_refusal(err)

    def test_every_install_deps_caller_refuses_inside_the_held_lock(self):
        # Wave 1zls6 (Requirement 4): ensure_deps and ensure_migration_deps reach the same refusal
        # while the install lock is held, and the lock is released on the way out.
        events = []

        @contextlib.contextmanager
        def held(root=None):
            events.append("acquire")
            try:
                yield "lock"
            finally:
                events.append("release")

        def bootstrap(*args, **kwargs):
            events.append("bootstrap")
            return None

        for name, call_it in (("ensure_deps", lambda: self.mod.ensure_deps(Path(self.tmp.name))),
                              ("ensure_migration_deps", lambda: self.mod.ensure_migration_deps(Path(self.tmp.name)))):
            with self.subTest(caller=name):
                events.clear()
                err = io.StringIO()
                with patch.object(self.mod, "_held_install_lock", held), \
                        patch.object(self.mod, "_satisfied_without_lock", return_value=False), \
                        patch.object(self.mod, "_bootstrap_venv", return_value=FAKE_VENV_PYTHON), \
                        patch.object(self.mod, "_missing_in_venv", return_value=["fastembed"]), \
                        patch.object(self.mod, "_uv_bin", return_value=None), \
                        patch.object(self.mod, "_bootstrap_uv", side_effect=bootstrap), \
                        patch("subprocess.run") as run, \
                        redirect_stdout(io.StringIO()), redirect_stderr(err):
                    with self.assertRaises(SystemExit) as raised:
                        call_it()
                self.assertEqual(raised.exception.code, 2)
                run.assert_not_called()
                self.assertEqual(events, ["acquire", "bootstrap", "release"])
                self.assert_uv_required_refusal(err.getvalue(), command=self.mod._setup_command(Path(self.tmp.name)))

    def test_the_only_pip_install_is_the_hash_pinned_uv_bootstrap(self):
        # Wave 1zls6 (AC-4): setup_index.py holds exactly one ``"-m", "pip", "install"`` command,
        # carrying --require-hashes, so a plain-pip dependency fallback cannot return. Wave 22upa
        # (22ube) moved it into _install_pinned_uv, shared by _bootstrap_uv and `--upgrade-uv`.
        import ast

        tree = ast.parse(SETUP_INDEX_PATH.read_text(encoding="utf-8"))
        found = []

        def visit(node, function):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                function = node.name
            if isinstance(node, (ast.List, ast.Tuple)):
                values = [elt.value if isinstance(elt, ast.Constant) else None for elt in node.elts]
                for i in range(len(values) - 2):
                    if values[i:i + 3] == ["-m", "pip", "install"]:
                        found.append((function, values))
            for child in ast.iter_child_nodes(node):
                visit(child, function)

        visit(tree, None)
        self.assertEqual(len(found), 1, found)
        function, values = found[0]
        self.assertEqual(function, "_install_pinned_uv")
        self.assertIn("--require-hashes", values)

    def _bootstrap_with(self, outcome):
        """Run ``_bootstrap_uv`` with no uv anywhere and ``outcome`` (an exit code or an
        exception) from pip; return (cmd, kwargs, file text at call time, stderr, result)."""
        self.base.mkdir(parents=True, exist_ok=True)
        seen = {}

        def run(cmd, **kwargs):
            seen["cmd"], seen["kwargs"] = cmd, kwargs
            path = Path(cmd[cmd.index("-r") + 1])
            seen["text"] = path.read_text(encoding="utf-8")
            seen["path"] = path
            if isinstance(outcome, BaseException):
                raise outcome
            return subprocess.CompletedProcess(cmd, outcome)

        err = io.StringIO()
        with patch("subprocess.run", side_effect=run), \
                patch.object(self.mod, "_uv_bin", return_value=None), \
                redirect_stdout(io.StringIO()), redirect_stderr(err):
            result = self.mod._bootstrap_uv(FAKE_VENV_PYTHON)
        return seen, err.getvalue(), result

    def _expected_line(self):
        hashes = " ".join(f"--hash=sha256:{digest}" for _, digest in self.mod.UV_BOOTSTRAP_WHEEL_SHA256)
        return f"{self.mod.UV_BOOTSTRAP_REQUIREMENT} {hashes}"

    def test_bootstrap_installs_only_the_pinned_wheel_from_the_venv_base(self):
        # Wave 1zimd (1zimj AC-1): pip runs from the tool-venv base with --require-hashes and a
        # one-line requirements file, which is gone after success, failure and timeout alike.
        self.assertRegex(self.mod.UV_BOOTSTRAP_REQUIREMENT, r"^uv==\d+\.\d+\.\d+$")
        for outcome in (0, 1, subprocess.TimeoutExpired(["pip"], 1)):
            with self.subTest(outcome=outcome):
                seen, _, _ = self._bootstrap_with(outcome)
                cmd, kwargs, path = seen["cmd"], seen["kwargs"], seen["path"]
                self.assertEqual(cmd, [
                    os.path.abspath(FAKE_VENV_PYTHON), "-m", "pip", "install", "--require-hashes",
                    "--only-binary", ":all:", "--no-deps", "-r", str(path),
                ])
                self.assertTrue(path.is_absolute(), path)
                self.assertEqual(path.parent, self.base)
                self.assertEqual(kwargs["cwd"], str(self.base))
                lines = [line for line in seen["text"].splitlines() if line.strip()]
                self.assertEqual(lines, [self._expected_line()])
                self.assertEqual(lines[0].count("--hash=sha256:"), len(self.mod.UV_BOOTSTRAP_WHEEL_SHA256))
                self.assertFalse(path.exists(), "the requirements file must be removed")
        self.assertEqual(list(self.base.iterdir()), [])

    def test_uv_bootstrap_wheel_hashes_cover_the_pinned_version(self):
        # Wave 1zimd (1zimj AC-2): bumping UV_BOOTSTRAP_REQUIREMENT without new hashes fails here.
        version = self.mod.UV_BOOTSTRAP_REQUIREMENT.split("==", 1)[1]
        wheels = self.mod.UV_BOOTSTRAP_WHEEL_SHA256
        self.assertTrue(wheels)
        names = [name for name, _ in wheels]
        digests = [digest for _, digest in wheels]
        for name, digest in wheels:
            with self.subTest(wheel=name):
                self.assertTrue(name.startswith(f"uv-{version}-"), name)
                self.assertTrue(name.endswith(".whl"), name)
                self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual(len(set(names)), len(names))
        self.assertEqual(len(set(digests)), len(digests))
        for platform in (r"-win_amd64\.whl$", r"-win_arm64\.whl$", r"-macosx_[0-9_]+_x86_64\.whl$",
                         r"-macosx_[0-9_]+_arm64\.whl$", r"manylinux[^-]*_x86_64", r"manylinux[^-]*_aarch64",
                         r"musllinux[^-]*_x86_64", r"_ppc64le\.whl$", r"_s390x\.whl$", r"_i686\.whl$",
                         r"_armv7l\.whl$", r"_riscv64\.whl$", r"_armv6l\.whl$", r"-win32\.whl$"):
            with self.subTest(platform=platform):
                self.assertTrue(any(re.search(platform, name) for name in names), platform)

    def test_a_failed_hash_bootstrap_is_reported_and_setup_refuses_to_install(self):
        # Wave 1zimd (1zimj AC-3): a refused or failed pip install names the requirement and the
        # recorded hashes and returns None. Wave 1zls6 (AC-1): _install_deps then installs nothing
        # and stops, after exactly one install command (the hash-pinned bootstrap).
        seen, err, result = self._bootstrap_with(1)
        self.assertIsNone(result)
        self.assertIn(self.mod.UV_BOOTSTRAP_REQUIREMENT, err)
        self.assertIn("recorded hashes", err)
        self.assertIn("pip's output above", err)
        self.base.mkdir(parents=True, exist_ok=True)
        calls = []

        def run(cmd, **kwargs):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 1 if "--require-hashes" in cmd else 0)

        err = io.StringIO()
        with patch.object(self.mod, "_run_install_step", side_effect=run), \
                patch.object(self.mod, "_uv_bin", return_value=None), \
                redirect_stdout(io.StringIO()), redirect_stderr(err):
            with self.assertRaises(SystemExit) as raised:
                self.mod._install_deps(["fastembed"], FAKE_VENV_PYTHON)
        self.assertEqual(raised.exception.code, 2)
        self.assertEqual(len(calls), 1, calls)
        self.assertIn("--require-hashes", calls[0])
        self.assertIn("recorded hashes", err.getvalue())
        self.assert_uv_required_refusal(err.getvalue())

    def test_an_unwritable_requirements_file_is_a_failed_bootstrap(self):
        # Wave 1zimd (1zimj Requirement 2): an OSError creating or writing the file is reported like
        # a failed bootstrap, runs no pip, and leaves no file behind.
        self.base.mkdir(parents=True, exist_ok=True)
        for target, name in ((self.mod.tempfile, "mkstemp"), (self.mod.os, "write")):
            with self.subTest(fails=name):
                err = io.StringIO()
                with patch.object(target, name, side_effect=OSError("disk full")), \
                        patch("subprocess.run") as run, \
                        patch.object(self.mod, "_uv_bin", return_value=None), \
                        redirect_stdout(io.StringIO()), redirect_stderr(err):
                    result = self.mod._bootstrap_uv(FAKE_VENV_PYTHON)
                self.assertIsNone(result)
                run.assert_not_called()
                self.assertIn(self.mod.UV_BOOTSTRAP_REQUIREMENT, err.getvalue())
                self.assertIn("recorded hashes", err.getvalue())
                # pip never ran, so the message must not point at pip's output.
                self.assertNotIn("pip's output", err.getvalue())
                self.assertEqual(list(self.base.iterdir()), [])

    def test_an_existing_uv_of_any_version_is_used_and_never_replaced(self):
        # A uv on PATH (any version) is found by _uv_bin, so no bootstrap runs.
        bin_dir = Path(self.tmp.name).resolve() / "path-bin"
        bin_dir.mkdir()
        uv = bin_dir / ("uv.exe" if os.name == "nt" else "uv")
        uv.write_text("", encoding="utf-8")
        uv.chmod(0o755)
        with patch.dict(os.environ, {"PATH": str(bin_dir)}):
            self.assertEqual(self.mod._uv_bin(FAKE_VENV_PYTHON), uv)
        # Wave 1zv87 (1zv84): a relative PATH entry is skipped, not resolved against the working directory.
        with contextlib.chdir(bin_dir.parent), patch.dict(os.environ, {"PATH": bin_dir.name}):
            self.assertIsNone(self.mod._uv_bin(FAKE_VENV_PYTHON))
        with patch.object(self.mod, "_uv_bin", return_value=uv), \
                patch.object(self.mod, "_bootstrap_uv") as bootstrap, \
                patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.mod._install_deps(["fastembed"], FAKE_VENV_PYTHON)
        bootstrap.assert_not_called()
        self.assertEqual(run.call_args_list[0].args[0][0], str(uv))


class GpuDoctorProbeSerialTests(unittest.TestCase):
    """Wave 1p8vc AC-4: the probe measurement (`_measure_embedding_provider`, wave 1zime runs it in
    the probe child) must stay serial: fastembed's
    parallel path spawns workers that re-load ORT and would write to the inherited MCP stdout fd."""

    def _probe_body(self) -> str:
        src = SETUP_INDEX_PATH.read_text(encoding="utf-8")
        start = src.index("def _measure_embedding_provider(")
        # body runs until the next top-level `def `/`class ` at column 0
        rest = src[start + 1:]
        m = re.search(r"\n(?=def |class )", rest)
        return rest[: m.start()] if m else rest

    def test_probe_does_not_enable_fastembed_parallelism(self):
        body = self._probe_body()
        # Strip comment text so the assertion checks CODE, not the explanatory comment (which
        # deliberately mentions `parallel=` as the thing NOT to do).
        code = "\n".join(line.split("#", 1)[0] for line in body.splitlines())
        self.assertIn(".embed(", code, "sanity: the probe calls embed()")
        self.assertNotIn("parallel=", code,
                         "the in-server probe must not pass parallel= to fastembed (spawn workers "
                         "would re-load ORT against the inherited MCP stdout fd — wave 1p8vc)")


class UvLookupTrustTests(unittest.TestCase):
    """Wave 1zv87 (1zv84): setup never runs a uv planted in the repository."""

    def setUp(self):
        self.mod = load_setup_index()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.root = base / "repo"
        self.outside = base / "outside-bin"
        self.root.mkdir()
        self.outside.mkdir()
        self.venv_python = base / "venv" / "bin" / "python"  # no uv inside, so only PATH matters

    def _plant(self, folder: Path) -> Path:
        uv = folder / ("uv.exe" if os.name == "nt" else "uv")
        uv.write_text("", encoding="utf-8")
        uv.chmod(0o755)
        return uv

    def test_planted_uv_via_dot_and_empty_path_entries_is_not_returned(self):
        self._plant(self.root)
        sep = os.pathsep
        with contextlib.chdir(self.root), patch.dict(os.environ, {"PATH": f".{sep}{sep}"}):
            self.assertIsNone(self.mod._uv_bin(self.venv_python, self.root))
            self.assertIsNone(self.mod._uv_bin(self.venv_python))

    def test_absolute_path_entry_inside_root_is_skipped(self):
        self._plant(self.root)
        with patch.dict(os.environ, {"PATH": str(self.root)}):
            self.assertIsNone(self.mod._uv_bin(self.venv_python, self.root))

    def test_symlink_into_root_is_refused(self):
        if os.name == "nt":
            self.skipTest("symlink creation needs privileges on Windows")
        real = self._plant(self.root)
        (self.outside / "uv").symlink_to(real)
        with patch.dict(os.environ, {"PATH": str(self.outside)}):
            self.assertIsNone(self.mod._uv_bin(self.venv_python, self.root))

    def test_without_root_the_working_directory_is_refused(self):
        self._plant(self.root)
        with contextlib.chdir(self.root), patch.dict(os.environ, {"PATH": str(self.root)}):
            self.assertIsNone(self.mod._uv_bin(self.venv_python))

    def test_ordinary_absolute_path_uv_is_still_found(self):
        uv = self._plant(self.outside)
        self._plant(self.root)
        path = os.pathsep.join(["", ".", str(self.root), str(self.outside)])
        with contextlib.chdir(self.root), patch.dict(os.environ, {"PATH": path}):
            self.assertEqual(self.mod._uv_bin(self.venv_python, self.root), uv)

    def test_windows_accepts_only_uv_exe(self):
        class _WindowsOs:
            """os with name 'nt'; pathlib keeps the real os so Path still builds."""
            name = "nt"

            def __getattr__(self, attr):
                return getattr(os, attr)

        (self.outside / "uv.cmd").write_text("", encoding="utf-8")
        (self.outside / "uv.bat").write_text("", encoding="utf-8")
        with patch.object(self.mod, "os", _WindowsOs()), patch.dict(os.environ, {"PATH": str(self.outside)}):
            self.assertIsNone(self.mod._trusted_path_uv(self.root))
            exe = self.outside / "uv.exe"
            exe.write_text("", encoding="utf-8")
            self.assertEqual(self.mod._trusted_path_uv(self.root), exe)

    def test_callers_thread_the_root_and_which_is_gone(self):
        src = Path(self.mod.__file__).read_text(encoding="utf-8")
        # Wave 22upa (22ube): uv_tls_step is the fourth caller.
        self.assertEqual(src.count("_uv_bin(venv_python, root)"), 4)
        self.assertNotIn("shutil.which(", src)


class SetupPhase1DeadlineTests(unittest.TestCase):
    """Wave 1p9it — every `wf setup` Phase-1 child is bounded by a per-step deadline / no-progress
    watchdog; a stall fails loud with stage-specific guidance instead of hanging, defaults ship in code,
    and each deadline is overridable via docs/workflow-config.json `setup.<key>`."""

    def setUp(self):
        self.mod = load_setup_index()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        env = patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": temporary.name})
        env.start()
        self.addCleanup(env.stop)

    # --- AC-4: config loader (override honored; missing/malformed -> defaults, never raises) ----------

    def _write_config(self, root: Path, setup_block: object) -> None:
        (root / "docs").mkdir(parents=True, exist_ok=True)
        (root / "docs" / "workflow-config.json").write_text(
            json.dumps({"setup": setup_block}), encoding="utf-8"
        )

    def test_setup_deadlines_reads_config_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_config(root, {"venv_create_timeout_seconds": 42, "model_warm_timeout_seconds": 99.5})
            d = self.mod._setup_deadlines(root)
        self.assertEqual(d["venv_create_timeout_seconds"], 42.0)
        self.assertEqual(d["model_warm_timeout_seconds"], 99.5)
        # unspecified keys keep their shipped defaults
        self.assertEqual(d["dep_install_timeout_seconds"], self.mod.DEP_INSTALL_TIMEOUT_DEFAULT)
        self.assertEqual(d["index_build_stall_timeout_seconds"], self.mod.INDEX_BUILD_STALL_TIMEOUT_DEFAULT)

    def test_setup_deadlines_none_root_returns_all_defaults(self):
        self.assertEqual(self.mod._setup_deadlines(None), dict(self.mod._SETUP_DEADLINE_KEYS))

    def test_setup_deadlines_bounded_real_carriers_return_defaults(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            self._write_config(root, {})
            config = root / "docs/workflow-config.json"
            valid = b'{"setup":{"model_warm_timeout_seconds":7}}'
            for raw in (valid + b' ' * self.mod.DEFAULT_MAX_BYTES, b'\xff', b'[]',
                        b'{"setup":' + b'[' * 2000 + b'0' + b']' * 2000 + b'}'):
                with self.subTest(size=len(raw)):
                    config.write_bytes(raw)
                    self.assertEqual(self.mod._setup_deadlines(root), dict(self.mod._SETUP_DEADLINE_KEYS))
            config.unlink()
            config.mkdir()
            self.assertEqual(self.mod._setup_deadlines(root), dict(self.mod._SETUP_DEADLINE_KEYS))
            config.rmdir()
            target = Path(outside) / "config.json"
            target.write_bytes(valid)
            if os.name == 'posix':
                config.symlink_to(target)
                self.assertEqual(self.mod._setup_deadlines(root), dict(self.mod._SETUP_DEADLINE_KEYS))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX FIFO fixture")
    def test_setup_deadlines_fifo_returns_defaults_without_opening(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            os.mkfifo(root / "docs/workflow-config.json")
            code = ('import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); '
                    'import setup_index as s; assert s._setup_deadlines(Path(sys.argv[2])) == dict(s._SETUP_DEADLINE_KEYS)')
            result = subprocess.run([sys.executable, '-B', '-c', code, str(SCRIPTS_ROOT), str(root)],
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_setup_deadlines_missing_file_returns_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.mod._setup_deadlines(Path(tmp))
        self.assertEqual(d, dict(self.mod._SETUP_DEADLINE_KEYS))

    def test_setup_deadlines_malformed_and_nonpositive_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir(parents=True, exist_ok=True)
            (root / "docs" / "workflow-config.json").write_text("{ not valid json", encoding="utf-8")
            self.assertEqual(self.mod._setup_deadlines(root), dict(self.mod._SETUP_DEADLINE_KEYS))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # non-positive, non-numeric, and boolean values must all fall back to the default
            self._write_config(root, {
                "venv_create_timeout_seconds": -5,
                "dep_install_timeout_seconds": "soon",
                "model_warm_timeout_seconds": True,
            })
            d = self.mod._setup_deadlines(root)
        self.assertEqual(d["venv_create_timeout_seconds"], self.mod.VENV_CREATE_TIMEOUT_DEFAULT)
        self.assertEqual(d["dep_install_timeout_seconds"], self.mod.DEP_INSTALL_TIMEOUT_DEFAULT)
        self.assertEqual(d["model_warm_timeout_seconds"], self.mod.MODEL_WARM_TIMEOUT_DEFAULT)

    def test_setup_deadlines_numeric_overflow_is_isolated_per_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rejected_key in self.mod._SETUP_DEADLINE_KEYS:
                for value in (10 ** 400, True, float("inf")):
                    with self.subTest(key=rejected_key, value=value):
                        block = dict.fromkeys(self.mod._SETUP_DEADLINE_KEYS, 7)
                        block[rejected_key] = value
                        self._write_config(root, block)
                        expected = dict.fromkeys(self.mod._SETUP_DEADLINE_KEYS, 7.0)
                        expected[rejected_key] = self.mod._SETUP_DEADLINE_KEYS[rejected_key]
                        self.assertEqual(self.mod._setup_deadlines(root), expected)

    # --- AC-1: venv / uv / dep-install spawn timeouts (loud, stage-named) -----------------------------

    def test_bootstrap_venv_timeout_fails_loud(self):
        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            with patch("pathlib.Path.exists", return_value=False):
                with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="venv", timeout=1)):
                    err = io.StringIO()
                    with redirect_stderr(err), redirect_stdout(io.StringIO()):
                        with self.assertRaises(SystemExit) as raised:
                            self.mod._bootstrap_venv()
        self.assertEqual(raised.exception.code, 2)
        msg = err.getvalue().lower()
        self.assertIn("venv", msg)
        self.assertIn("timed out", msg)

    def test_bootstrap_uv_timeout_is_loud_and_promises_no_fallback(self):
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="pip install uv", timeout=1)):
            err = io.StringIO()
            with redirect_stderr(err), redirect_stdout(io.StringIO()):
                result = self.mod._bootstrap_uv(FAKE_VENV_PYTHON)
        # A stalled bootstrap is loud and returns None; wave 1zls6: the caller then refuses to install.
        self.assertIsNone(result)
        msg = err.getvalue().lower()
        self.assertIn("uv", msg)
        self.assertIn("timed out", msg)
        self.assertIn("pypi", msg)
        self.assertIn("cannot continue without uv", msg)
        self.assertIn("setup.uv_bootstrap_timeout_seconds", msg)
        self.assertNotIn("falling back", msg)
        self.assertNotIn("plain pip", msg)

    def test_install_deps_timeout_fails_loud_with_network_guidance(self):
        with patch.object(self.mod, "_uv_bin", return_value=FAKE_UV):
            with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="uv", timeout=1)) as run:
                err = io.StringIO()
                with redirect_stderr(err), redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as raised:
                        self.mod._install_deps(["fastembed"], FAKE_VENV_PYTHON)
        self.assertEqual(raised.exception.code, 2)
        self.assertEqual(run.call_args[0][0][0], str(FAKE_UV))
        msg = err.getvalue().lower()
        self.assertIn("timed out", msg)
        self.assertIn("(uv)", msg)
        self.assertIn("pypi", msg)  # names network/proxy/TLS reachability

    def test_bootstrap_venv_forwards_configured_timeout(self):
        # AC-1 + AC-4: the configured venv deadline reaches the spawn as `timeout=`.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_config(root, {"venv_create_timeout_seconds": 7})
            with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
                with patch("pathlib.Path.exists", return_value=False):
                    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
                        with redirect_stdout(io.StringIO()):
                            self.mod._bootstrap_venv(root)
        self.assertEqual(run.call_args.kwargs.get("timeout"), 7.0)

    def test_bootstrap_uv_forwards_configured_timeout(self):
        # Delivery-review binding gap: the uv spawn must carry the configured deadline as
        # `timeout=` — the timeout-path test alone would still pass if the kwarg were dropped.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_config(root, {"uv_bootstrap_timeout_seconds": 11})
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.mod._bootstrap_uv(FAKE_VENV_PYTHON, root)
        self.assertEqual(run.call_args_list[0].kwargs.get("timeout"), 11.0)

    def test_install_deps_forwards_configured_timeout(self):
        # Delivery-review binding gap: the dep-install spawn must carry the configured deadline.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_config(root, {"dep_install_timeout_seconds": 13})
            with patch.object(self.mod, "_uv_bin", return_value=FAKE_UV):
                with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                        self.mod._install_deps(["fastembed"], FAKE_VENV_PYTHON, root)
        run.assert_called_once()
        self.assertEqual(run.call_args_list[0].args[0][0], str(FAKE_UV))
        self.assertEqual(run.call_args_list[0].kwargs.get("timeout"), 13.0)

    def test_lock_held_deadlines_are_capped_at_twice_their_defaults(self):
        # Wave 1zicq: a repository config cannot hold the shared install lock indefinitely.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_config(root, {
                "venv_create_timeout_seconds": 10_000,
                "uv_bootstrap_timeout_seconds": 10_000,
                "dep_install_timeout_seconds": 7200,
                "model_warm_timeout_seconds": 99_999,
            })
            d = self.mod._setup_deadlines(root)
        self.assertEqual(d["venv_create_timeout_seconds"], 600.0)
        self.assertEqual(d["uv_bootstrap_timeout_seconds"], 1200.0)
        self.assertEqual(d["dep_install_timeout_seconds"], 3600.0)
        self.assertEqual(d["model_warm_timeout_seconds"], 99_999.0)  # not lock-held: uncapped
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_config(root, {"dep_install_timeout_seconds": 3600, "uv_bootstrap_timeout_seconds": 900})
            d = self.mod._setup_deadlines(root)
        self.assertEqual(d["dep_install_timeout_seconds"], 3600.0)
        self.assertEqual(d["uv_bootstrap_timeout_seconds"], 900.0)
        self.assertEqual(self.mod._setup_deadlines(None), dict(self.mod._SETUP_DEADLINE_KEYS))

    def test_install_deps_timeout_message_names_the_cap(self):
        with patch.object(self.mod, "_uv_bin", return_value=FAKE_UV):
            with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="uv", timeout=1)) as run:
                err = io.StringIO()
                with redirect_stderr(err), redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        self.mod._install_deps(["fastembed"], FAKE_VENV_PYTHON)
        run.assert_called_once()
        self.assertIn("at most 3600s", err.getvalue())

    # --- AC-2: in-process model-warm wall-clock deadline ----------------------------------------------

    def test_warm_model_aborts_over_deadline(self):
        def slow_inner(model_name, *, local_files_only):
            time.sleep(2)  # still running when the tiny deadline elapses; daemon thread, self-terminating

        with patch.object(self.mod, "_warm_model_inner", side_effect=slow_inner):
            with self.assertRaises(self.mod.ModelPrewarmError) as raised:
                self.mod._warm_model("fixture/model", local_files_only=False, deadline_seconds=0.05)
        msg = str(raised.exception)
        self.assertIn("model_warm_timeout_seconds", msg)
        self.assertIn("network", msg.lower())

    def test_warm_model_within_deadline_runs_inner(self):
        seen = {}

        def fast_inner(model_name, *, local_files_only):
            seen["args"] = (model_name, local_files_only)

        with patch.object(self.mod, "_warm_model_inner", side_effect=fast_inner):
            self.mod._warm_model("fixture/model", local_files_only=True, deadline_seconds=5.0)
        self.assertEqual(seen["args"], ("fixture/model", True))

    def test_warm_model_propagates_inner_error_within_deadline(self):
        def boom_inner(model_name, *, local_files_only):
            raise RuntimeError("cache miss")

        with patch.object(self.mod, "_warm_model_inner", side_effect=boom_inner):
            with self.assertRaises(RuntimeError):
                self.mod._warm_model("fixture/model", local_files_only=False, deadline_seconds=5.0)

    def test_warm_model_uses_active_run_deadline_when_arg_default(self):
        captured = {}

        def _fake_deadline(fn, *, deadline_seconds, timeout_error):
            captured["deadline"] = deadline_seconds

        prior = self.mod._ACTIVE_MODEL_WARM_DEADLINE_SECONDS
        try:
            self.mod._ACTIVE_MODEL_WARM_DEADLINE_SECONDS = 123.0
            with patch.object(self.mod, "_run_in_process_with_deadline", side_effect=_fake_deadline):
                self.mod._warm_model("fixture/model", local_files_only=False)
        finally:
            self.mod._ACTIVE_MODEL_WARM_DEADLINE_SECONDS = prior
        self.assertEqual(captured["deadline"], 123.0)

    def test_prewarm_timeout_skips_quarantine_and_propagates(self):
        # Delivery-review DF-1: a deadline abort must NOT run the corruption-check/quarantine/retry —
        # the abandoned warm thread may still be writing the cache, so the corruption check would
        # misread the in-flight download and the quarantine would move a directory with live open
        # handles (raw sharing violation on Windows). The timeout propagates unchanged, single attempt.
        timeout_exc = self.mod.ModelPrewarmTimeout("model warm exceeded the deadline")
        calls = {"warm": 0}

        def timing_out_warm(model_name, *, local_files_only):
            calls["warm"] += 1
            raise timeout_exc

        with patch.object(self.mod, "_find_cache_damage") as corruption:
            with patch.object(self.mod, "_quarantine_model_cache") as quarantine:
                with self.assertRaises(self.mod.ModelPrewarmTimeout) as raised:
                    self.mod._prewarm_required_model(
                        "fixture/model", model_kind="docs embedding", action="setup",
                        warm_fn=timing_out_warm,
                    )
        self.assertIs(raised.exception, timeout_exc)  # propagated unwrapped, message intact
        self.assertEqual(calls["warm"], 1)  # no retry attempt
        corruption.assert_not_called()
        quarantine.assert_not_called()

    def test_prewarm_timeout_is_a_prewarm_error_for_mains_handler(self):
        # main's `except ModelPrewarmError` must catch the timeout subtype (clean exit 2 path).
        self.assertTrue(issubclass(self.mod.ModelPrewarmTimeout, self.mod.ModelPrewarmError))

    # --- AC-3: index-build no-progress watchdog terminates + reaps a stalled child --------------------

    def test_run_indexer_stalled_child_terminated_and_reaped(self):
        class _BlockingStdout:
            """Stdout that never yields a line and never hits EOF until `event` is set — a child that
            produces no output and does not exit."""

            def __init__(self, event):
                self._event = event

            def __iter__(self):
                return self

            def __next__(self):
                self._event.wait()  # unblocks only when the child is 'killed' (event set below)
                raise StopIteration

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_config(root, {"index_build_stall_timeout_seconds": 0.1})
            event = threading.Event()
            proc = MagicMock()
            proc.stdout = _BlockingStdout(event)
            proc.kill.side_effect = lambda: event.set()  # kill closes the pipe -> reader hits EOF
            wait_calls = {"n": 0}

            def fake_wait(timeout=None):
                wait_calls["n"] += 1
                if wait_calls["n"] == 1:
                    # terminate() did not stop it within the grace window -> force escalation to kill()
                    raise subprocess.TimeoutExpired(cmd="idx", timeout=timeout)
                return 0

            proc.wait.side_effect = fake_wait

            with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
                with patch("subprocess.Popen", return_value=proc):
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                        with self.assertRaises(TimeoutError) as raised:
                            self.mod._run_indexer(
                                root,
                                full=False,
                                content="docs",
                                verbose=False,
                                include_tests=False,
                                include_generated=False,
                            )

        proc.terminate.assert_called_once()
        proc.kill.assert_called_once()
        message = str(raised.exception)
        self.assertIn("no output", message.lower())
        self.assertIn("index_build_stall_timeout_seconds", message)

    # --- AC-5: within-deadline (normal) index build is behaviorally unchanged --------------------------

    def test_run_indexer_within_deadline_streams_all_lines_in_order(self):
        root = Path("/tmp/wavefoundry-test-root")
        proc = MagicMock()
        proc.returncode = 0
        proc.stdout = iter(["a\n", "b\n", "c\n"])
        proc.wait.return_value = None
        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            with patch("subprocess.Popen", return_value=proc):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.mod._run_indexer(
                        root,
                        full=False,
                        content="docs",
                        verbose=False,
                        include_tests=False,
                        include_generated=False,
                    )
        self.assertEqual(out.getvalue(), "a\nb\nc\n")
        proc.wait.assert_called_once()
        # Hardening (b): the post-loop reap is BOUNDED — a reader-thread failure is
        # indistinguishable from EOF, so an unbounded wait could hang on a live silent child.
        self.assertIsNotNone(proc.wait.call_args.kwargs.get("timeout"))
        proc.terminate.assert_not_called()
        proc.kill.assert_not_called()

    def test_run_indexer_post_eof_nonexiting_child_terminated(self):
        # Hardening (b) expiry branch: EOF arrives but the child never exits (reader-death /
        # grandchild-holds-pipe shape) → bounded wait expires → terminate/kill + loud TimeoutError.
        root = Path("/tmp/wavefoundry-test-root")
        proc = MagicMock()
        proc.returncode = None
        proc.stdout = iter(["a\n"])
        proc.wait.side_effect = [
            subprocess.TimeoutExpired(cmd="indexer", timeout=1),  # post-loop bounded wait
            None,  # grace wait inside _terminate_and_reap after terminate()
            None,  # reap wait inside _terminate_and_reap
        ]
        with patch.object(self.mod, "_tool_venv_python", return_value=FAKE_VENV_PYTHON):
            with patch("subprocess.Popen", return_value=proc):
                with redirect_stdout(io.StringIO()):
                    with self.assertRaises(TimeoutError) as raised:
                        self.mod._run_indexer(
                            root,
                            full=False,
                            content="docs",
                            verbose=False,
                            include_tests=False,
                            include_generated=False,
                        )
        self.assertIn("did not exit", str(raised.exception))
        proc.terminate.assert_called_once()

    def test_main_graph_only_stall_timeout_exits_2_with_message(self):
        # Hardening (a): a stall-watchdog TimeoutError from the indexer surfaces as a clean,
        # stage-named exit 2 from main — not a raw traceback with exit 1.
        stall = TimeoutError(
            "Index build produced no output for 1s and was terminated as stalled."
        )
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(self.mod, "ensure_deps"), \
                 patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                 patch.object(self.mod, "_run_indexer", side_effect=stall):
                err = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(err):
                    rc = self.mod.main(["--root", tmp, "--graph-only"])
        self.assertEqual(rc, 2)
        self.assertIn("terminated as stalled", err.getvalue())


class HfHubSocketTimeoutScopeTests(unittest.TestCase):
    """Change 1p9p9 (wave 1p9pe) — scoped HF Hub socket timeouts around the model warm.

    The scope patches ``huggingface_hub.constants.HF_HUB_DOWNLOAD_TIMEOUT`` /
    ``HF_HUB_ETAG_TIMEOUT`` module attributes directly — an ``os.environ`` set after import is a
    no-op because huggingface_hub reads the env once at import — applies config/default values with
    an operator-set env var winning as the source, restores on every exit (success, inner failure,
    deadline timeout), and complements (never replaces) the DF-1 wall-clock deadline. Tests use a
    fake ``huggingface_hub`` package injected via ``sys.modules`` so they are hermetic whether or
    not the real hub is installed."""

    DOWNLOAD_KEY = "hf_hub_download_timeout_seconds"
    ETAG_KEY = "hf_hub_etag_timeout_seconds"

    def setUp(self):
        self.mod = load_setup_index()

    def _fake_hub(self, download=10, etag=10, omit_etag=False):
        pkg = types.ModuleType("huggingface_hub")
        constants = types.ModuleType("huggingface_hub.constants")
        constants.HF_HUB_DOWNLOAD_TIMEOUT = download
        if not omit_etag:
            constants.HF_HUB_ETAG_TIMEOUT = etag
        pkg.constants = constants
        return pkg, constants

    def _scope_env(self, pkg, constants, active=None, env=None):
        """ExitStack installing the fake hub modules, a clean HF timeout env (plus ``env``
        overrides), and the per-run active timeout values."""
        stack = ExitStack()
        stack.enter_context(patch.dict(sys.modules, {
            "huggingface_hub": pkg,
            "huggingface_hub.constants": constants,
        }))
        stack.enter_context(patch.dict(os.environ))
        os.environ.pop("HF_HUB_DOWNLOAD_TIMEOUT", None)
        os.environ.pop("HF_HUB_ETAG_TIMEOUT", None)
        for key, value in (env or {}).items():
            os.environ[key] = value
        stack.enter_context(patch.object(self.mod, "_ACTIVE_HF_HUB_SOCKET_TIMEOUTS", active))
        return stack

    # --- AC-1: effectiveness — the CONSTANTS reflect the configured values DURING the warm ----------

    def test_constants_reflect_configured_values_during_warm(self):
        # The value the HF download actually consumes at call time (the module constant, NOT
        # os.environ) equals the configured value inside the warm body, and restores after.
        pkg, constants = self._fake_hub()
        seen = {}

        def inner(model_name, *, local_files_only):
            seen["download"] = constants.HF_HUB_DOWNLOAD_TIMEOUT
            seen["etag"] = constants.HF_HUB_ETAG_TIMEOUT

        active = {self.DOWNLOAD_KEY: 77.0, self.ETAG_KEY: 33.0}
        with self._scope_env(pkg, constants, active=active):
            with patch.object(self.mod, "_warm_model_inner", side_effect=inner):
                self.mod._warm_model("fixture/model", local_files_only=False, deadline_seconds=5.0)
        self.assertEqual(seen, {"download": 77.0, "etag": 33.0})
        self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 10)  # restored (AC-3)
        self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 10)

    def test_defaults_apply_when_no_run_config(self):
        # Direct scope entry with no per-run config (e.g. an explicit-deadline caller): the shipped
        # defaults apply to the constants.
        pkg, constants = self._fake_hub()
        with self._scope_env(pkg, constants, active=None):
            with self.mod._hf_hub_timeout_scope():
                self.assertEqual(
                    constants.HF_HUB_DOWNLOAD_TIMEOUT, self.mod.HF_HUB_DOWNLOAD_TIMEOUT_DEFAULT
                )
                self.assertEqual(
                    constants.HF_HUB_ETAG_TIMEOUT, self.mod.HF_HUB_ETAG_TIMEOUT_DEFAULT
                )
        self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 10)
        self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 10)

    # --- AC-3: scoped restore + operator env value honored as the source -----------------------------

    def test_operator_env_value_wins_over_config(self):
        # An operator-set HF_HUB_*_TIMEOUT env var is the SOURCE of the applied value — a lower
        # config/default never overrides an explicit operator choice.
        pkg, constants = self._fake_hub()
        active = {self.DOWNLOAD_KEY: 30.0, self.ETAG_KEY: 30.0}
        env = {"HF_HUB_DOWNLOAD_TIMEOUT": "120", "HF_HUB_ETAG_TIMEOUT": "45.5"}
        with self._scope_env(pkg, constants, active=active, env=env):
            with self.mod._hf_hub_timeout_scope():
                self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 120.0)
                self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 45.5)
        self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 10)
        self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 10)

    def test_malformed_or_nonpositive_env_falls_back_to_config(self):
        pkg, constants = self._fake_hub()
        active = {self.DOWNLOAD_KEY: 44.0, self.ETAG_KEY: 55.0}
        env = {"HF_HUB_DOWNLOAD_TIMEOUT": "soon", "HF_HUB_ETAG_TIMEOUT": "-1"}
        with self._scope_env(pkg, constants, active=active, env=env):
            with self.mod._hf_hub_timeout_scope():
                self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 44.0)
                self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 55.0)

    def test_scope_restores_constants_on_exception(self):
        pkg, constants = self._fake_hub()
        with self._scope_env(pkg, constants):
            with self.assertRaises(RuntimeError):
                with self.mod._hf_hub_timeout_scope():
                    self.assertEqual(
                        constants.HF_HUB_DOWNLOAD_TIMEOUT, self.mod.HF_HUB_DOWNLOAD_TIMEOUT_DEFAULT
                    )
                    raise RuntimeError("boom")
        self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 10)
        self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 10)

    def test_warm_failure_restores_constants(self):
        pkg, constants = self._fake_hub()

        def boom(model_name, *, local_files_only):
            raise RuntimeError("cache miss")

        with self._scope_env(pkg, constants):
            with patch.object(self.mod, "_warm_model_inner", side_effect=boom):
                with self.assertRaises(RuntimeError):
                    self.mod._warm_model("fixture/model", local_files_only=False, deadline_seconds=5.0)
        self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 10)
        self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 10)

    # --- AC-4/AC-5: deadline untouched; healthy warm unchanged; default ordering ---------------------

    def test_deadline_timeout_still_raises_and_restores(self):
        # The DF-1 wall-clock deadline is untouched: it still fires with the same error type, and
        # because the scope wraps the deadline runner on the joining thread, the constants restore
        # even on the abandoned-thread timeout path.
        pkg, constants = self._fake_hub()

        def slow(model_name, *, local_files_only):
            time.sleep(2)  # daemon worker; still running when the tiny deadline elapses

        with self._scope_env(pkg, constants):
            with patch.object(self.mod, "_warm_model_inner", side_effect=slow):
                with self.assertRaises(self.mod.ModelPrewarmTimeout):
                    self.mod._warm_model("fixture/model", local_files_only=False, deadline_seconds=0.05)
        self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 10)
        self.assertEqual(constants.HF_HUB_ETAG_TIMEOUT, 10)

    def test_healthy_warm_success_path_unchanged(self):
        # A healthy within-timeout warm behaves exactly as today: same inner call, same success.
        pkg, constants = self._fake_hub()
        seen = {}

        def fast(model_name, *, local_files_only):
            seen["args"] = (model_name, local_files_only)

        with self._scope_env(pkg, constants):
            with patch.object(self.mod, "_warm_model_inner", side_effect=fast):
                self.mod._warm_model("fixture/model", local_files_only=True, deadline_seconds=5.0)
        self.assertEqual(seen["args"], ("fixture/model", True))

    def test_default_socket_timeouts_below_wall_clock_deadline(self):
        # AC-5: the socket timeout must be able to fire BEFORE the wall-clock deadline.
        self.assertLess(self.mod.HF_HUB_DOWNLOAD_TIMEOUT_DEFAULT, self.mod.MODEL_WARM_TIMEOUT_DEFAULT)
        self.assertLess(self.mod.HF_HUB_ETAG_TIMEOUT_DEFAULT, self.mod.MODEL_WARM_TIMEOUT_DEFAULT)

    # --- import-guard / forward-compat no-ops ---------------------------------------------------------

    def test_scope_noop_when_huggingface_hub_absent(self):
        # sys.modules[name] = None makes `from huggingface_hub import constants` raise ImportError:
        # the scope must yield as a clean no-op, never break the warm.
        with patch.dict(sys.modules, {"huggingface_hub": None, "huggingface_hub.constants": None}):
            with self.mod._hf_hub_timeout_scope():
                pass

    def test_scope_skips_renamed_constant(self):
        # A future hub release renaming one constant: the other is still patched; the missing one is
        # skipped (never created), and nothing raises.
        pkg, constants = self._fake_hub(omit_etag=True)
        with self._scope_env(pkg, constants):
            with self.mod._hf_hub_timeout_scope():
                self.assertEqual(
                    constants.HF_HUB_DOWNLOAD_TIMEOUT, self.mod.HF_HUB_DOWNLOAD_TIMEOUT_DEFAULT
                )
                self.assertFalse(hasattr(constants, "HF_HUB_ETAG_TIMEOUT"))
        self.assertEqual(constants.HF_HUB_DOWNLOAD_TIMEOUT, 10)
        self.assertFalse(hasattr(constants, "HF_HUB_ETAG_TIMEOUT"))

    # --- AC-2: config surface (loader + main wiring) --------------------------------------------------

    def test_setup_deadlines_reads_hf_hub_timeout_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir(parents=True, exist_ok=True)
            (root / "docs" / "workflow-config.json").write_text(
                json.dumps({"setup": {self.DOWNLOAD_KEY: 45, self.ETAG_KEY: "soon"}}),
                encoding="utf-8",
            )
            d = self.mod._setup_deadlines(root)
        self.assertEqual(d[self.DOWNLOAD_KEY], 45.0)  # override honored
        self.assertEqual(d[self.ETAG_KEY], self.mod.HF_HUB_ETAG_TIMEOUT_DEFAULT)  # malformed -> default

    def test_main_resolves_active_socket_timeouts_from_config(self):
        # The per-run channel `_ACTIVE_HF_HUB_SOCKET_TIMEOUTS` is populated by main from the same
        # workflow-config block as the model-warm deadline.
        prior = self.mod._ACTIVE_HF_HUB_SOCKET_TIMEOUTS
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "docs").mkdir(parents=True, exist_ok=True)
                (root / "docs" / "workflow-config.json").write_text(
                    json.dumps({"setup": {self.DOWNLOAD_KEY: 61, self.ETAG_KEY: 12}}),
                    encoding="utf-8",
                )
                with patch.object(self.mod, "ensure_deps"), \
                     patch.object(self.mod, "_reexec_with_venv_if_needed"), \
                         patch.object(self.mod, "_run_indexer"):
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                        rc = self.mod.main(["--root", tmp, "--graph-only"])
            self.assertEqual(rc, 0)
            self.assertEqual(
                self.mod._ACTIVE_HF_HUB_SOCKET_TIMEOUTS,
                {self.DOWNLOAD_KEY: 61.0, self.ETAG_KEY: 12.0},
            )
        finally:
            self.mod._ACTIVE_HF_HUB_SOCKET_TIMEOUTS = prior


class CoremlProbeTempdirRetryTests(unittest.TestCase):
    """Wave 1p9lj: CoreML probe temp-working-directory failure gets one bounded repair+retry inside
    the probe/decision window; every other failure shape stays fail-safe CPU with no retry."""

    TEMPDIR_ERROR = RuntimeError(
        "Error compiling model: Failed to create a working directory appropriate for URL: "
        "file:///var/folders/ab/xyz/T/"
    )

    def setUp(self):
        self.mod = load_setup_index()

    def _fake_embed_factory(self, fail_attempts: int, calls: list):
        """TextEmbedding stand-in that raises the temp-dir error for the first `fail_attempts`
        CANDIDATE constructions (provider list longer than 1), succeeding afterwards."""
        outer = self

        class _FakeEmbed:
            def __init__(self, *a, **k):
                providers = k.get("providers") or []
                is_candidate = len(providers) > 1
                if is_candidate:
                    calls.append(providers[0])
                    if len(calls) <= fail_attempts:
                        raise outer.TEMPDIR_ERROR

            def embed(self, texts):
                return [[0.1, 0.2] for _ in texts]

        return _FakeEmbed

    def test_tempdir_failure_repairs_and_retries_then_selects_coreml(self):
        # AC-1 + AC-2: first CoreML attempt fails with the working-directory shape → repair runs,
        # one retry succeeds → the probe accepts CoreML (correctness acceptance path).
        import fastembed

        calls: list = []
        with patch.object(fastembed, "TextEmbedding", self._fake_embed_factory(1, calls)), \
                patch.object(self.mod, "_repair_probe_tempdir", return_value="temp directory present") as repair, \
                redirect_stdout(io.StringIO()) as out:
            probe = self.mod._measure_embedding_provider(
                self.mod.provider_policy.COREML_PROVIDER, model_name="m")
        self.assertTrue(probe.ok, probe.reason)
        self.assertEqual(len(calls), 2)  # exactly one retry
        repair.assert_called_once()
        self.assertIn("retrying once", out.getvalue())

    def test_retry_success_records_coreml_decision_and_providers(self):
        # AC-2: with the retried probe passing, the setup decision selects CoreML, records it in
        # the setup env cache, and heads the provider list with CoreML.
        import fastembed

        calls: list = []
        # Wave 1zime: the probe spawns a child; drive the measurement in-process so the fake applies.
        with patch.object(fastembed, "TextEmbedding", self._fake_embed_factory(1, calls)), \
                patch.object(self.mod, "_probe_embedding_provider", self.mod._measure_embedding_provider), \
                patch.object(self.mod, "_repair_probe_tempdir", return_value="temp directory present"), \
                patch.object(self.mod.provider_policy, "available_onnx_providers",
                             return_value=("CoreMLExecutionProvider", "CPUExecutionProvider")), \
                patch.object(self.mod, "_indexer_models", return_value=["m"]), \
                patch.dict(os.environ, {}, clear=True), \
                redirect_stdout(io.StringIO()):
            decision = self.mod.report_embedding_provider_decision()
            recorded = os.environ.get(self.mod.provider_policy.SETUP_SELECTED_ENV)
        self.assertEqual(decision.selected_provider, "CoreMLExecutionProvider")
        self.assertEqual(decision.providers[0], "CoreMLExecutionProvider")
        self.assertEqual(recorded, "CoreMLExecutionProvider")
        self.assertEqual(decision.provenance, "fresh-probe")

    def test_persistent_tempdir_failure_falls_back_with_actionable_reason(self):
        # AC-3: both attempts fail → fail-safe CPU with a reason naming the temp-dir failure and
        # the recovery path; exactly two attempts (retry bound 1).
        import fastembed

        calls: list = []
        with patch.object(fastembed, "TextEmbedding", self._fake_embed_factory(99, calls)), \
                patch.object(self.mod, "_repair_probe_tempdir", return_value="temp directory present"), \
                redirect_stdout(io.StringIO()):
            probe = self.mod._measure_embedding_provider(
                self.mod.provider_policy.COREML_PROVIDER, model_name="m")
        self.assertFalse(probe.ok)
        self.assertEqual(len(calls), 2)  # bounded: initial + one retry, never more
        self.assertIn("working directory", probe.reason)
        self.assertIn("selected repository's local launcher", probe.reason)  # recovery guidance present

    def test_non_tempdir_failure_gets_no_retry_or_repair(self):
        # AC-5: a non-temp-dir failure shape is not retried and not repaired — fail-safe CPU.
        import fastembed

        class _BoomEmbed:
            count = 0

            def __init__(self, *a, **k):
                providers = k.get("providers") or []
                if len(providers) > 1:
                    type(self).count += 1
                    raise RuntimeError("some unrelated compile failure")

            def embed(self, texts):
                return [[0.1, 0.2] for _ in texts]

        with patch.object(fastembed, "TextEmbedding", _BoomEmbed), \
                patch.object(self.mod, "_repair_probe_tempdir") as repair:
            probe = self.mod._measure_embedding_provider(
                self.mod.provider_policy.COREML_PROVIDER, model_name="m")
        self.assertFalse(probe.ok)
        self.assertEqual(_BoomEmbed.count, 1)  # single attempt, no retry
        repair.assert_not_called()
        self.assertIn("unrelated compile failure", probe.reason)
        self.assertNotIn("wf setup", probe.reason)  # temp-dir guidance not misapplied

    def test_tempdir_failure_on_other_provider_gets_no_retry(self):
        # AC-5 guard: the retry is CoreML-scoped; the same error text on another provider is not retried.
        import fastembed

        calls: list = []
        with patch.object(fastembed, "TextEmbedding", self._fake_embed_factory(99, calls)), \
                patch.object(self.mod, "_repair_probe_tempdir") as repair:
            probe = self.mod._measure_embedding_provider("OpenVINOExecutionProvider", model_name="m")
        self.assertFalse(probe.ok)
        self.assertEqual(len(calls), 1)
        repair.assert_not_called()

    def test_repair_probe_tempdir_recreates_missing_dir_and_never_raises(self):
        import tempfile as _tf

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "reaped-temp"
            with patch.object(_tf, "gettempdir", return_value=str(missing)):
                note = self.mod._repair_probe_tempdir()
            self.assertTrue(missing.exists())
            self.assertIn("recreated", note)
        with patch.object(_tf, "gettempdir", side_effect=RuntimeError("boom")):
            note = self.mod._repair_probe_tempdir()
        self.assertIn("repair failed", note)

    def test_repair_refuses_redirected_ancestor_for_both_temp_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            target = base / "outside"
            target.mkdir()
            link = base / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except OSError as exc:
                self.skipTest(str(exc))
            missing = str(link / "new" / "missing")
            for env, cached in ((missing, folder), (folder, missing)):
                with patch.dict(os.environ, {"TMPDIR": env}), patch.object(
                        tempfile, "gettempdir", return_value=cached):
                    self.assertIn("repair failed", self.mod._repair_probe_tempdir())
                    self.assertEqual(list(target.iterdir()), [])

    def test_existing_redirect_refused_before_import_or_tempfile_write_probe(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            link = base / "redirect"
            target = base / "outside"
            target.mkdir()
            try:
                link.symlink_to(target, target_is_directory=True)
            except OSError as exc:
                self.skipTest(str(exc))
            child = self.mod._provider_probe_child_main
            for key in ("TMPDIR", "TEMP", "TMP"):
                with self.subTest(key=key), patch.dict(os.environ, {key: str(link)}), \
                        patch.object(tempfile, "gettempdir") as gettemp, \
                        patch.object(self.mod.venv_bootstrap, "activate_tool_venv") as activate, \
                        patch.object(self.mod, "_measure_embedding_provider") as measure, \
                        patch("faulthandler.enable"), redirect_stdout(io.StringIO()) as out:
                    self.assertIn("repair failed", self.mod._repair_probe_tempdir())
                    for provider in ("CoreMLExecutionProvider", "OpenVINOExecutionProvider"):
                        self.assertEqual(child([provider, "m"]), 0)
                    self.assertEqual(out.getvalue().count("Unsafe temporary directory"), 2)
                    gettemp.assert_not_called()
                    activate.assert_not_called()
                    measure.assert_not_called()

    def test_repair_probe_tempdir_recreates_stale_tmpdir_env_path(self):
        # Delta-review finding: `gettempdir()` silently SKIPS an unusable TMPDIR candidate and
        # falls back to /tmp, so repairing only gettempdir()'s answer is a no-op in the
        # fresh-process stale-TMPDIR scenario. The TMPDIR tier repairs the directory CoreML
        # actually resolves there — derived from process env only, never from error text.
        with tempfile.TemporaryDirectory() as tmp:
            reaped = Path(tmp) / "var-folders-reaped" / "T"
            with patch.dict(os.environ, {"TMPDIR": str(reaped)}):
                note = self.mod._repair_probe_tempdir()
            self.assertTrue(reaped.exists())
            self.assertIn("recreated missing TMPDIR", note)
            if os.name != "nt":
                # Private perms on EVERY created level (cross-platform posture, not macOS-only):
                # Path.mkdir(parents=True, mode=...) would leave umask-default intermediates,
                # so _mkdir_private pins 0o700 on the leaf AND the created ancestor.
                self.assertEqual(reaped.stat().st_mode & 0o777, 0o700)
                self.assertEqual(reaped.parent.stat().st_mode & 0o777, 0o700)


class CoremlSaveProbeTests(unittest.TestCase):
    SAVE = ("model_builder.cc:891 SaveModel Saving the CoreML model failed. "
            "Path=/var/folders/secret/user/T/private.mlmodel\x1b[31m\n" + "hostile" * 300)

    def setUp(self):
        self.mod = load_setup_index()
        self.pp = self.mod.provider_policy
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / ".wavefoundry"
        self.root.mkdir()
        self.enterContext(patch.object(self.mod, "SCRIPTS_DIR", self.root / "framework" / "scripts"))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.calls = []
        self.executions = []

    def probe(self, failures, *, cpu=None, provider=None, implicit=False, candidate=None):
        import fastembed

        test = self

        class Embed:
            embedding_size = 2

            def __init__(self, *, providers, local_files_only, model_name):
                test.assertTrue(local_files_only)
                test.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
                test.calls.append(providers)
                self.candidate = len(providers) > 1
                self.scratch = None
                if self.candidate:
                    if isinstance(providers[0], tuple):
                        name, options = providers[0]
                        test.assertEqual(name, test.pp.COREML_PROVIDER)
                        test.assertEqual(set(options), {"ModelCacheDirectory"})
                        self.scratch = Path(options["ModelCacheDirectory"])
                    if failures:
                        error = failures.pop(0)
                        if implicit:
                            print(f"EP Error {error}")
                            session = types.SimpleNamespace(get_providers=lambda: [test.pp.CPU_PROVIDER])
                            self.model = types.SimpleNamespace(model=session)
                        else:
                            raise error

            def embed(self, texts):
                if not self.candidate and cpu is not None:
                    return cpu(texts)
                if self.candidate:
                    test.executions.append(self.scratch)
                    if self.scratch:
                        test.assertEqual(str(self.scratch), os.environ["TMPDIR"])
                        cache = test.root / "cache"
                        test.assertEqual(self.scratch.parent, cache if cache.exists() else test.root)
                        if os.name != "nt":
                            test.assertEqual(self.scratch.stat().st_mode & 0o777, 0o700)
                        (self.scratch / "compiled").write_bytes(b"model")
                    if candidate is not None:
                        return candidate(texts)
                return [[0.1, 0.2] for _ in texts]

        with patch.object(fastembed, "TextEmbedding", Embed), redirect_stdout(io.StringIO()) as out:
            result = self.mod._measure_embedding_provider(provider or self.pp.COREML_PROVIDER, model_name="m")
        self.assertNotIn("hostile", out.getvalue() + result.reason)
        self.assertNotIn("secret", out.getvalue() + result.reason)
        return result

    def test_private_retry_executes_twice_then_cleans_up(self):
        os.environ["TMPDIR"] = "original"
        result = self.probe([RuntimeError(self.SAVE)])
        self.assertTrue(result.ok, result.reason)
        self.assertTrue(result.cpu_verified)
        self.assertIsNone(result.coreml_write_failure)
        self.assertIn("private", result.reason)
        self.assertEqual(self.calls[:2], [[self.pp.CPU_PROVIDER], [self.pp.COREML_PROVIDER, self.pp.CPU_PROVIDER]])
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(len(self.executions), 2)
        self.assertEqual(self.executions[0], self.executions[1])
        self.assertFalse(self.executions[0].exists())
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(os.environ["TMPDIR"], "original")

    def test_persistent_save_survives_child_policy_and_doctor(self):
        for error, expected in ((RuntimeError(self.SAVE), "may have"),
                                (PermissionError(self.SAVE), "denied"),
                                (RuntimeError(self.SAVE + " Operation not permitted"), "denied")):
            with self.subTest(cause=expected):
                self.calls.clear()
                measured = self.probe([error, RuntimeError(self.SAVE)])
                self.assertFalse(measured.ok)
                self.assertTrue(measured.cpu_verified)
                self.assertEqual(len(self.calls), 3)
                self.assertIn(expected, measured.coreml_write_failure)
                self.assertIn("/var/folders/", measured.coreml_write_failure)
                self.assertLess(len(measured.reason), 280)
                line = self.mod._provider_probe_result_line(measured)
                probe = self.mod._provider_probe_outcome(measured.provider, 0, line, self.SAVE)
                self.assertEqual(measured, probe)
                with patch.object(self.pp, "available_onnx_providers",
                                  return_value=(self.pp.COREML_PROVIDER, self.pp.CPU_PROVIDER)), \
                        patch.object(self.pp, "nvidia_gpu_present", return_value=False):
                    decision = self.pp.select_embedding_providers(provider_probe=lambda p: probe)
                    report = self.pp.diagnostic_report(provider_probe=lambda p: probe)
                self.assertEqual(decision.selected_provider, self.pp.CPU_PROVIDER)
                self.assertEqual(decision.coreml_write_failure, measured.coreml_write_failure)
                self.assertTrue(decision.cpu_verified)
                self.assertTrue(decision.coreml_fallback_eligible)
                self.assertIn(measured.coreml_write_failure, self.pp.format_provider_decision(decision))
                self.assertIn(measured.coreml_write_failure, self.pp.format_diagnostic_report(report))

    def test_secondary_success_preserves_both_coreml_causes(self):
        import errno

        failed = self.probe([RuntimeError(self.SAVE), OSError(errno.ENOSPC, "disk full")])
        for secondary in self.pp.SECONDARY_PROVIDERS:
            with self.subTest(secondary=secondary), patch.object(
                    self.pp, "available_onnx_providers",
                    return_value=(self.pp.COREML_PROVIDER, secondary, self.pp.CPU_PROVIDER)), \
                    patch.object(self.pp, "nvidia_gpu_present", return_value=False):
                def probe(provider):
                    if provider == self.pp.COREML_PROVIDER:
                        return failed
                    return self.pp.ProviderProbeResult(provider, True, "verified", cpu_verified=True)

                decision = self.pp.select_embedding_providers(provider_probe=probe)
                report = self.pp.diagnostic_report(provider_probe=probe)
                self.assertEqual(decision.selected_provider, secondary)
                self.assertTrue(decision.cpu_verified)
                self.assertFalse(decision.coreml_fallback_eligible)
                for text in (self.pp.format_provider_decision(decision), self.pp.format_diagnostic_report(report)):
                    self.assertIn("SaveModel", text)
                    self.assertIn("ENOSPC", text)

    def test_cpu_only_session_after_implicit_ort_retry_is_not_coreml(self):
        result = self.probe([RuntimeError(self.SAVE)] * 2, implicit=True)
        self.assertFalse(result.ok)
        self.assertTrue(result.coreml_write_failure)
        self.assertTrue(result.cpu_verified)

    def test_invalid_cpu_output_never_authorizes_conversion_recovery(self):
        for cpu in (lambda rows: [], lambda rows: [[] for _ in rows], lambda rows: [[1, 2]],
                    lambda rows: [[1] for _ in rows], lambda rows: [[1, float("nan")] for _ in rows],
                    lambda rows: [[float("inf"), 2] for _ in rows],
                    lambda rows: [[1, 2]] * (len(rows) - 1) + [[1]]):
            with self.subTest(cpu=cpu):
                self.calls.clear()
                result = self.probe([RuntimeError(self.SAVE)] * 2, cpu=cpu)
                self.assertFalse(result.cpu_verified)
                self.assertFalse(result.ok)
                self.assertIsNone(result.coreml_write_failure)
                self.assertEqual(self.calls, [[self.pp.CPU_PROVIDER]])

    def test_terminal_save_after_temp_repair_retains_cpu_evidence(self):
        with patch.object(self.mod, "_repair_probe_tempdir") as repair:
            result = self.probe([CoremlProbeTempdirRetryTests.TEMPDIR_ERROR, PermissionError(self.SAVE)])
        repair.assert_called_once()
        self.assertFalse(result.ok)
        self.assertTrue(result.cpu_verified)
        self.assertIn("denied", result.coreml_write_failure)
        self.assertEqual(len(self.calls), 3)

    def test_confirmed_denial_on_private_retry_reaches_parent(self):
        result = self.probe([RuntimeError(self.SAVE), PermissionError(self.SAVE)])
        line = self.mod._provider_probe_result_line(result)
        reported = self.mod._provider_probe_outcome(result.provider, 0, line, "")
        self.assertIn("may have", reported.reason)
        self.assertIn("denied on the private retry", reported.coreml_write_failure)
        self.assertEqual(len(self.calls), 3)

    def test_mixed_write_errors_qualify_in_either_order(self):
        save = RuntimeError(self.SAVE)
        directory = CoremlProbeTempdirRetryTests.TEMPDIR_ERROR
        for errors in ([save, directory], [directory, save]):
            with (
                self.subTest(first=errors[0]),
                patch.object(self.mod, "_repair_probe_tempdir", return_value="simulated"),
                patch.object(self.pp, "available_onnx_providers",
                             return_value=(self.pp.COREML_PROVIDER, self.pp.CPU_PROVIDER)),
                patch.object(self.pp, "nvidia_gpu_present", return_value=False),
            ):
                self.calls.clear()
                measured = self.probe(errors)
                self.assertEqual(len(self.calls), 3)
                line = self.mod._provider_probe_result_line(measured)
                decoded = self.mod._provider_probe_outcome(measured.provider, 0, line, "")
                self.assertEqual(measured, decoded)
                decision = self.pp.select_embedding_providers(provider_probe=lambda _: decoded)
                self.assertEqual(decision.selected_provider, self.pp.CPU_PROVIDER)
                self.assertTrue(decision.cpu_verified)
                self.assertTrue(decision.coreml_fallback_eligible)
                report = self.pp.diagnostic_report(provider_probe=lambda _: decoded)
                for text in (self.pp.format_provider_decision(decision), self.pp.format_diagnostic_report(report)):
                    self.assertIn("SaveModel", text)
                    self.assertIn("working directory", text)
                    self.assertNotIn("secret", text)
                    self.assertNotIn("ab/xyz", text)

    def test_missing_or_invalid_write_eligibility_cannot_qualify(self):
        provider = self.pp.COREML_PROVIDER
        payload = dict(provider=provider, ok=False, reason="failed", cpu_verified=True,
                       coreml_write_failure="SaveModel failed")
        for extra in ({}, {"coreml_fallback_eligible": "yes"}, {"coreml_fallback_eligible": 1},
                      {"coreml_fallback_eligible": True, "cpu_verified": False},
                      {"coreml_fallback_eligible": True, "coreml_write_failure": None}):
            with self.subTest(extra=extra):
                line = self.mod.PROVIDER_PROBE_RESULT_PREFIX + json.dumps(payload | extra)
                result = self.mod._provider_probe_outcome(provider, 0, line, "")
                self.assertFalse(result.coreml_fallback_eligible)

    def test_invalid_private_retry_vectors_do_not_qualify_verified_cpu(self):
        for row in ([1], [float("nan"), 1]):
            with self.subTest(row=row):
                result = self.probe([RuntimeError(self.SAVE)], candidate=lambda texts: [row] * len(texts))
                self.assertFalse(result.ok)
                self.assertTrue(result.cpu_verified)
                self.assertIn("SaveModel", result.coreml_write_failure)
                self.assertFalse(result.coreml_fallback_eligible)

    def test_disk_full_and_unrelated_errors_cannot_qualify(self):
        save = RuntimeError(self.SAVE)
        disk = RuntimeError(self.SAVE + " No space left on device")
        stale = CoremlProbeTempdirRetryTests.TEMPDIR_ERROR
        for errors, count, expected in (
            ([disk], 2, "ENOSPC"), ([save, disk], 3, "ENOSPC"),
            ([save, RuntimeError("hostile")], 3, "retry failed"),
            ([save, RuntimeError("InvalidProtobuf")], 3, "invalid"),
            ([save, RuntimeError("[ONNXRuntimeError] : 7 : INVALID_PROTOBUF")], 3, "invalid"),
            ([save, RuntimeError(self.SAVE + " INVALID_PROTOBUF")], 3, "invalid"),
            ([RuntimeError(self.SAVE + " INVALID_GRAPH")], 2, "invalid"),
            ([save, RuntimeError(f"{stale} ENOSPC")], 3, "ENOSPC"),
            ([save, RuntimeError(f"{stale} INVALID_GRAPH")], 3, "invalid"),
            ([save, PermissionError("denied")], 3, "denied"),
            ([PermissionError("denied")], 2, "denied"),
        ):
            with self.subTest(expected=expected), patch.object(self.mod, "_repair_probe_tempdir"):
                self.calls.clear()
                result = self.probe(errors)
                self.assertFalse(result.ok)
                if count == 3:
                    self.assertTrue(result.cpu_verified)
                    self.assertFalse(result.coreml_fallback_eligible)
                    self.assertIn("SaveModel", result.coreml_write_failure)
                    self.assertNotIn("continues on CPU", result.reason)
                    line = self.mod._provider_probe_result_line(result)
                    self.assertEqual(result, self.mod._provider_probe_outcome(result.provider, 0, line, ""))
                else:
                    self.assertIsNone(result.coreml_write_failure)
                self.assertIn(expected, result.reason)
                self.assertEqual(len(self.calls), count)

    def test_no_private_retry_on_other_provider_or_initial_success(self):
        with patch.object(self.mod, "_coreml_probe_scratch") as scratch:
            self.assertTrue(self.probe([]).ok)
            other = self.probe([RuntimeError(self.SAVE)], provider="DmlExecutionProvider")
            self.assertFalse(other.ok)
            self.assertIsNone(other.coreml_write_failure)
            scratch.assert_not_called()

    def test_unavailable_scratch_keeps_cpu_evidence_unless_disk_full(self):
        import errno

        for error in (PermissionError(), FileNotFoundError(), OSError(errno.EROFS, "read-only")):
            with self.subTest(error=error), patch.object(tempfile, "NamedTemporaryFile", side_effect=error):
                self.calls.clear()
                result = self.probe([RuntimeError(self.SAVE)])
                self.assertFalse(result.ok)
                self.assertIn("unavailable", result.reason)
                self.assertIn("SaveModel", result.coreml_write_failure)
                self.assertTrue(result.cpu_verified)
                self.assertTrue(result.coreml_fallback_eligible)
                self.assertEqual(len(self.calls), 2)
                self.assertEqual(list(self.root.iterdir()), [])
        with patch.object(tempfile, "NamedTemporaryFile", side_effect=OSError(errno.ENOSPC, "full")):
            result = self.probe([RuntimeError(self.SAVE)])
            self.assertIn("SaveModel", result.coreml_write_failure)
            self.assertTrue(result.cpu_verified)
            self.assertFalse(result.coreml_fallback_eligible)
            self.assertIn("ENOSPC", result.reason)

    def test_redirected_cache_is_rejected_before_retry(self):
        target = self.root.parent / "external"
        target.mkdir()
        try:
            (self.root / "cache").symlink_to(target, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        with patch.object(tempfile, "TemporaryDirectory") as create:
            result = self.probe([RuntimeError(self.SAVE)])
            create.assert_not_called()
        self.assertFalse(result.ok)
        self.assertIn("SaveModel", result.coreml_write_failure)
        self.assertTrue(result.cpu_verified)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(list(target.iterdir()), [])

    def test_untrusted_output_cannot_leak_or_supply_cpu_evidence(self):
        for code, line in ((1, ""), (0, ""), (0, self.mod.PROVIDER_PROBE_RESULT_PREFIX + json.dumps(
                {"provider": self.pp.COREML_PROVIDER, "reason": "failed", "ok": False,
                 "cpu_verified": "yes", "coreml_write_failure": "failed"}))):
            with self.subTest(code=code), redirect_stdout(io.StringIO()) as out:
                result = self.mod._provider_probe_outcome(
                    self.pp.COREML_PROVIDER, code, self.SAVE + "\n" + line, self.SAVE)
                self.assertFalse(result.cpu_verified)
                self.assertIsNone(result.coreml_write_failure)
                self.assertNotIn("secret", out.getvalue() + result.reason)
                self.assertNotIn("hostile", out.getvalue() + result.reason)
                self.assertLess(len(result.reason), 280)


class ProviderDecisionProvenanceTests(unittest.TestCase):
    """Wave 1p9lj AC-4: every provider decision names its source — setup-cache vs fresh-probe vs
    operator-request — and identical probe outcomes yield identical decisions (parity)."""

    def setUp(self):
        self.mod = load_setup_index()
        self.pp = self.mod.provider_policy

    def test_cached_decision_reports_setup_cache_provenance(self):
        with patch.dict(os.environ,
                        {self.pp.SETUP_SELECTED_ENV: "CoreMLExecutionProvider"}, clear=True):
            decision = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"))
        self.assertEqual(decision.selected_provider, "CoreMLExecutionProvider")
        self.assertEqual(decision.provenance, "setup-cache")
        with patch.dict(os.environ, {self.pp.SETUP_SELECTED_ENV: "CPUExecutionProvider"}, clear=True):
            decision = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"))
        self.assertEqual(decision.selected_provider, "CPUExecutionProvider")
        self.assertEqual(decision.provenance, "setup-cache")

    def test_fresh_probe_and_operator_request_provenance(self):
        probe = lambda provider: self.pp.ProviderProbeResult(provider, True, f"{provider} ok")
        with patch.dict(os.environ, {}, clear=True):
            fresh = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"),
                provider_probe=probe)
        self.assertEqual(fresh.provenance, "fresh-probe")
        with patch.dict(os.environ, {self.pp.REQUESTED_PROVIDER_ENV: "cpu"}, clear=True):
            forced = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"))
        self.assertEqual(forced.provenance, "operator-request")

    def test_operator_forced_gpu_paths_report_operator_request(self):
        # Second delivery-council finding: forced-CUDA (availability path) and forced-CoreML
        # (probe-pass path) must ALSO report operator-request — previously only forced-CPU did,
        # contradicting the field docstring and the shipped architecture doc.
        probe = lambda provider: self.pp.ProviderProbeResult(provider, True, f"{provider} ok")
        with patch.dict(os.environ, {self.pp.REQUESTED_PROVIDER_ENV: "cuda"}, clear=True):
            forced_cuda = self.pp.select_embedding_providers(
                available_providers=("CUDAExecutionProvider", "CPUExecutionProvider"))
        self.assertEqual(forced_cuda.selected_provider, "CUDAExecutionProvider")
        self.assertEqual(forced_cuda.provenance, "operator-request")
        with patch.dict(os.environ, {self.pp.REQUESTED_PROVIDER_ENV: "coreml"}, clear=True):
            forced_coreml = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"),
                provider_probe=probe)
        self.assertEqual(forced_coreml.selected_provider, "CoreMLExecutionProvider")
        self.assertEqual(forced_coreml.provenance, "operator-request")
        # The CPU FALLBACK after a failed forced-GPU probe stays fresh-probe: the probe failure,
        # not the operator, drove that outcome.
        failing = lambda provider: self.pp.ProviderProbeResult(provider, False, "nope")
        with patch.dict(os.environ, {self.pp.REQUESTED_PROVIDER_ENV: "coreml"}, clear=True):
            fell_back = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"),
                provider_probe=failing)
        self.assertEqual(fell_back.selected_provider, "CPUExecutionProvider")
        self.assertEqual(fell_back.provenance, "fresh-probe")

    def test_identical_probe_outcomes_yield_identical_decisions(self):
        # Parity: the doctor and setup share this exact function; given the same availability and
        # probe outcome, two invocations decide identically.
        probe = lambda provider: self.pp.ProviderProbeResult(provider, True, f"{provider} ok")
        with patch.dict(os.environ, {}, clear=True):
            first = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"),
                provider_probe=probe)
            second = self.pp.select_embedding_providers(
                available_providers=("CoreMLExecutionProvider", "CPUExecutionProvider"),
                provider_probe=probe)
        self.assertEqual(first, second)

    def test_diagnostic_report_carries_decision_provenance(self):
        with patch.object(self.pp, "available_onnx_providers", return_value=("CPUExecutionProvider",)), \
                patch.object(self.pp, "nvidia_gpu_present", return_value=False), \
                patch.dict(os.environ, {}, clear=True):
            report = self.pp.diagnostic_report()
        self.assertIn("decision_provenance", report)
        self.assertEqual(report["decision_provenance"], "fresh-probe")
        rendered = self.pp.format_diagnostic_report(report)
        self.assertIn("decision source", rendered)

    def test_format_provider_decision_names_source(self):
        decision = self.pp.select_embedding_providers(
            available_providers=("CPUExecutionProvider",))
        self.assertIn("decision-source=", self.pp.format_provider_decision(decision))


_FAKE_FASTEMBED = """
import os
import signal

_MODE = os.environ.get("WF_FAKE_EMBED_MODE", "ok")


class TextEmbedding:
    def __init__(self, *args, providers=None, **kwargs):
        self.providers = list(providers or [])
        if _MODE == "segv" and len(self.providers) > 1:
            os.kill(os.getpid(), signal.SIGSEGV)

    def embed(self, texts):
        return [[0.1, 0.2, 0.3] for _ in texts]
"""


class ProviderProbeChildIsolationTests(unittest.TestCase):
    """Wave 1zime (1zimk) AC-4 / AC-5: the provider probe runs its measurement
    in a child process, so a native crash, a non-zero exit, an unparseable
    result or a timeout rejects the candidate (CPU stays selected) instead of
    ending ``wf setup`` or the MCP server."""

    def setUp(self):
        self.mod = load_setup_index()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fake_dir = Path(tmp.name) / "fake-site"
        (self.fake_dir / "fastembed").mkdir(parents=True)
        (self.fake_dir / "fastembed" / "__init__.py").write_text(_FAKE_FASTEMBED, encoding="utf-8")
        self.no_venv = str(Path(tmp.name) / "no-tool-venv")

    def _child_env(self, mode: str) -> dict:
        env = {k: v for k, v in os.environ.items()
               if k not in ("WAVEFOUNDRY_EMBED_PROVIDER", "WAVEFOUNDRY_EMBED_PROVIDER_SELECTED")}
        env["PYTHONPATH"] = str(self.fake_dir)
        env["WF_FAKE_EMBED_MODE"] = mode
        env["WAVEFOUNDRY_TOOL_VENV"] = self.no_venv
        return env

    def _probe_with_child(self, code: str, provider: str = "CoreMLExecutionProvider"):
        out = io.StringIO()
        with patch.object(self.mod, "_provider_probe_child_command",
                          return_value=[sys.executable, "-B", "-c", code]), redirect_stdout(out):
            result = self.mod._probe_embedding_provider(provider)
        return result, out.getvalue()

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_signal_death_is_rejected_and_named(self):
        import signal as _signal

        result, _out = self._probe_with_child("import os, signal; os.kill(os.getpid(), signal.SIGSEGV)")
        self.assertFalse(result.ok)
        self.assertIn(f"provider probe crashed (signal {int(_signal.SIGSEGV)}, SIGSEGV)", result.reason)

    def test_windows_crash_code_is_rejected_and_named(self):
        crashed = subprocess.CompletedProcess(
            ["probe"], 0xC0000005, "", "Windows fatal exception: access violation\n")
        with patch.object(self.mod, "_run_install_step", return_value=crashed):
            result = self.mod._probe_embedding_provider("DmlExecutionProvider")
        self.assertFalse(result.ok)
        self.assertIn("provider probe crashed (exception code 0xC0000005)", result.reason)

    def test_crash_code_boundary(self):
        for code, crashed in ((0xC0000000, True), (0xC0000000 - 1, False)):
            with self.subTest(code=hex(code)), patch.object(
                    self.mod, "_run_install_step",
                    return_value=subprocess.CompletedProcess(["probe"], code, "", "")):
                result = self.mod._probe_embedding_provider("DmlExecutionProvider")
            self.assertFalse(result.ok)
            if crashed:
                self.assertIn("provider probe crashed (exception code 0xC0000000)", result.reason)
            else:
                self.assertIn(f"provider probe exited {code}", result.reason)
                self.assertNotIn("crashed", result.reason)

    def test_child_entry_activates_the_tool_venv_and_writes_the_last_line(self):
        pp = self.mod.provider_policy
        measured = pp.ProviderProbeResult("X", True, "fine", candidate_seconds=1.0, cpu_seconds=2.0)
        with patch.object(self.mod.venv_bootstrap, "activate_tool_venv") as activate, \
                patch("faulthandler.enable") as fault, \
                patch.object(self.mod, "_measure_embedding_provider", return_value=measured) as measure, \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.mod._provider_probe_child_main(["X", "m"]), 0)
        activate.assert_called_once_with()
        # Wave 1zqe4: 3.14 turns off the C stack dump, which would push the
        # Python frames out of the stderr tail (pinned by the native-crash
        # test); before 3.14 the keyword does not exist and must not be passed.
        if sys.version_info >= (3, 14):
            fault.assert_called_once_with(c_stack=False)
        else:
            fault.assert_called_once_with()
        measure.assert_called_once_with("X", model_name="m")
        last = out.getvalue().splitlines()[-1]
        self.assertEqual(last, self.mod._provider_probe_result_line(measured))

    def test_nonzero_exit_names_the_status_and_stderr_tail(self):
        result, _out = self._probe_with_child(
            "import sys; sys.stderr.write('boom-detail\\n'); sys.exit(3)")
        self.assertFalse(result.ok)
        self.assertIn("exited 3", result.reason)
        self.assertIn("boom-detail", result.reason)

    def test_unparseable_result_is_rejected(self):
        for code in ("print('hello')", "print('WF_PROBE_RESULT {not json')",
                     "print('WF_PROBE_RESULT {\"provider\": \"x\"}')"):
            with self.subTest(code=code):
                result, _out = self._probe_with_child(code)
                self.assertFalse(result.ok)
                self.assertIn("no parseable result", result.reason)

    def test_timeout_is_rejected_and_named(self):
        started = time.monotonic()
        with patch.object(self.mod, "PROVIDER_PROBE_TIMEOUT_SECONDS", 1):
            result, _out = self._probe_with_child("import time; time.sleep(60)")
        self.assertLess(time.monotonic() - started, 30, "the timeout bounds the probe")
        self.assertFalse(result.ok)
        self.assertIn("timed out after 1s", result.reason)

    def test_the_probe_spawn_is_bounded_and_isolated(self):
        seen: dict = {}

        def fake_run(cmd, **kwargs):
            seen.update(kwargs, cmd=cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with patch.object(self.mod, "_run_install_step", side_effect=fake_run):
            self.mod._probe_embedding_provider("DmlExecutionProvider", model_name="m")
        self.assertEqual(seen["timeout"], self.mod.PROVIDER_PROBE_TIMEOUT_SECONDS)
        self.assertEqual(self.mod.PROVIDER_PROBE_TIMEOUT_SECONDS, 600)
        self.assertIs(seen["stdin"], subprocess.DEVNULL)
        self.assertTrue(seen["capture_output"])
        self.assertEqual(seen["cmd"][0], sys.executable)
        self.assertIn("DmlExecutionProvider", seen["cmd"])
        self.assertIn("m", seen["cmd"])

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_report_selects_cpu_after_a_crash_and_returns(self):
        with patch.object(self.mod, "_provider_probe_child_command",
                          return_value=[sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGSEGV)"]), \
                patch.object(self.mod.provider_policy, "available_onnx_providers",
                             return_value=("CoreMLExecutionProvider", "CPUExecutionProvider")), \
                patch.dict(os.environ, {}, clear=True), redirect_stdout(io.StringIO()) as out:
            decision = self.mod.report_embedding_provider_decision()
        self.assertEqual(decision.selected_provider, "CPUExecutionProvider")
        self.assertIn("crashed (signal", out.getvalue())

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_a_native_crash_in_the_measurement_never_reaches_the_caller(self):
        # The caller is this test's own child process; the measurement's
        # fastembed constructor kills its process with SIGSEGV. Isolated, the
        # caller reports CPU and exits 0. In-process, the caller dies.
        code = (
            "import sys\n"
            f"sys.path.insert(0, {str(SCRIPTS_ROOT)!r})\n"
            "from unittest import mock\n"
            "import setup_index\n"
            "with mock.patch.object(setup_index.provider_policy, 'available_onnx_providers',\n"
            "                       return_value=('CoreMLExecutionProvider', 'CPUExecutionProvider')):\n"
            "    decision = setup_index.report_embedding_provider_decision()\n"
            "print('RETURNED', decision.selected_provider)\n"
        )
        proc = subprocess.run([sys.executable, "-B", "-c", code], env=self._child_env("segv"),
                              capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        self.assertEqual(proc.returncode, 0, f"the caller died: rc={proc.returncode}\n{proc.stderr[-2000:]}")
        self.assertIn("RETURNED CPUExecutionProvider", proc.stdout)
        self.assertIn("provider probe crashed (signal", proc.stdout)
        self.assertIn("in _measure_embedding_provider", proc.stdout,
                      "faulthandler's trace from the child is in the reported stderr tail")

    def test_result_line_round_trips_through_the_parent_parser(self):
        pp = self.mod.provider_policy
        for original in (
            pp.ProviderProbeResult("CoreMLExecutionProvider", True, "accepted", candidate_seconds=0.25, cpu_seconds=0.5),
            pp.ProviderProbeResult("DmlExecutionProvider", False, "did not beat CPU"),
        ):
            with self.subTest(provider=original.provider):
                line = self.mod._provider_probe_result_line(original)
                self.assertTrue(line.startswith("WF_PROBE_RESULT "))
                with redirect_stdout(io.StringIO()) as echoed:
                    parsed = self.mod._provider_probe_outcome(
                        original.provider, 0, "measuring...\n" + line + "\n", "")
                self.assertEqual(parsed, original)
                self.assertEqual(echoed.getvalue(), "measuring...\n", "other child lines are echoed")

    def test_real_child_returns_the_same_result_shape(self):
        with patch.dict(os.environ, self._child_env("ok"), clear=True), redirect_stdout(io.StringIO()):
            coreml = self.mod._probe_embedding_provider("CoreMLExecutionProvider", model_name="m")
            other = self.mod._probe_embedding_provider("OpenVINOExecutionProvider", model_name="m")
        self.assertIsInstance(coreml, self.mod.provider_policy.ProviderProbeResult)
        self.assertTrue(coreml.ok, coreml.reason)
        self.assertIn("correctness alone", coreml.reason)
        self.assertIsInstance(coreml.candidate_seconds, float)
        self.assertIsInstance(coreml.cpu_seconds, float)
        self.assertEqual(other.provider, "OpenVINOExecutionProvider")
        self.assertIsInstance(other.ok, bool)
        self.assertIsInstance(other.candidate_seconds, float)
        self.assertIsInstance(other.cpu_seconds, float)

    def test_cpu_only_host_probes_nothing(self):
        with patch.object(self.mod, "_run_install_step") as spawn, \
                patch.object(self.mod.provider_policy, "available_onnx_providers",
                             return_value=("CPUExecutionProvider",)), \
                patch.object(self.mod.provider_policy, "nvidia_gpu_present", return_value=False), \
                patch.dict(os.environ, {}, clear=True), redirect_stdout(io.StringIO()):
            decision = self.mod.report_embedding_provider_decision()
        self.assertEqual(decision.selected_provider, "CPUExecutionProvider")
        spawn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
