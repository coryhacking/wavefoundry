"""Setup diagnostics must survive the failure they describe."""
import errno
import io
import os
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import model_bundle
import runtime_lock
import setup_commands
import setup_index


class SetupAccessTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.options = ["--root", str(self.root)]
        env = patch.dict(os.environ, {"WAVEFOUNDRY_MODEL_BUNDLE": "", "FASTEMBED_CACHE_PATH": "",
                                     "WAVEFOUNDRY_ONNX_SRC_CACHE": "", "WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_dependency_pass_skips_discovery_and_archive_validation(self):
        with patch.object(setup_index, "ensure_deps") as deps, \
             patch.object(setup_index, "_reexec_with_venv_if_needed"), \
             patch.object(model_bundle, "find_local_bundle") as find, \
             patch.object(model_bundle, "materialize_source") as install:
            self.assertEqual(setup_index.main(self.options + ["--deps-only"]), 0)
            self.assertEqual(setup_index.main(self.options + ["--deps-only", "--model-bundle", "a.zip"]), 0)
            self.assertEqual(deps.call_count, 2)
            find.assert_not_called()
            install.assert_not_called()

    def test_denied_staging_and_invalid_zip_have_different_remedies(self):
        bundle = self.root / "selected models.zip"
        for failure, restricted in (
            (OSError(errno.EROFS, "read-only filesystem", "cache/onnx-src"), True),
            (zipfile.BadZipFile("bad archive"), False),
        ):
            with self.subTest(failure=failure), redirect_stderr(io.StringIO()) as err, \
                 patch.object(model_bundle, "materialize_source", side_effect=failure), \
                 patch.object(setup_index, "build_index") as build:
                self.assertEqual(setup_index.main(self.options + ["--model-bundle", str(bundle)]), 2)
                build.assert_not_called()
                message = err.getvalue()
                self.assertEqual("sandbox" in message, restricted)
                if restricted:
                    self.assertIn("cache/onnx-src", message)
                    self.assertIn(setup_commands.setup_command(self.root, "--model-bundle", str(bundle)), message)
                else:
                    self.assertIn("bad archive", message)

    def test_staging_retry_keeps_effective_archive_and_version_in_a_new_shell(self):
        env = {"WAVEFOUNDRY_MODEL_BUNDLE": "offline assets/model's.zip",
               "WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION": "3"}
        for explicit in (False, True):
            archive = "chosen models.zip" if explicit else env["WAVEFOUNDRY_MODEL_BUNDLE"]
            version = "4" if explicit else "3"
            options = ["--model-bundle", archive, "--model-bundle-model-set-version=4"] if explicit else []
            with self.subTest(explicit=explicit), patch.dict(os.environ, env), redirect_stderr(io.StringIO()) as err, \
                 patch.object(model_bundle, "materialize_source", side_effect=PermissionError("denied")) as stage:
                self.assertEqual(setup_index.main(self.options + ["--background-code", *options]), 2)
                stage.assert_called_once_with(Path(archive), expected_model_set_version=version)
                flags = ["--model-bundle-model-set-version=4"] if explicit else ["--model-bundle-model-set-version", "3"]
                self.assertEqual(err.getvalue().splitlines()[-1], setup_commands.setup_command(
                    self.root, "--background-code", "--model-bundle", os.path.abspath(archive), *flags))

    def test_external_retry_preserves_only_the_configured_cache_locations(self):
        import shlex
        import setup_requirements
        env = {"FASTEMBED_CACHE_PATH": "model's cache", "WAVEFOUNDRY_ONNX_SRC_CACHE": "onnx $src",
               "HTTP_PROXY": "do-not-echo"}
        with patch.dict(os.environ, env), redirect_stderr(io.StringIO()) as err, \
             patch.object(model_bundle, "materialize_source", side_effect=PermissionError("denied")):
            self.assertEqual(setup_index.main(self.options + ["--model-bundle", "models.zip"]), 2)
            powershell = setup_requirements.retry_command(self.root, windows=True)
        line = err.getvalue().splitlines()[-1]
        self.assertNotIn("do-not-echo", line)
        for name in ("FASTEMBED_CACHE_PATH", "WAVEFOUNDRY_ONNX_SRC_CACHE"):
            path = os.path.abspath(env[name])
            self.assertIn(f"$env:{name}={setup_commands.powershell_quote(path)}", powershell)
            self.assertIn(f"$env:{name}=${name}Before", powershell)
            if os.name == "nt":
                self.assertIn(f"$env:{name}={setup_commands.powershell_quote(path)}", line)
                self.assertIn(f"$env:{name}=${name}Before", line)
            else:
                self.assertIn(f"{name}={path}", shlex.split(line))
        self.assertIn("--model-bundle", line)

    def test_retry_preserves_parent_traversal_after_link(self):
        import contextlib
        import setup_requirements
        import shlex

        with contextlib.chdir(self.root):
            Path("actual/sub").mkdir(parents=True)
            Path("actual/models").mkdir()
            Path("actual/models.zip").touch()
            Path("models").mkdir()
            Path("models.zip").touch()
            try:
                Path("alias").symlink_to("actual/sub", target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"directory symlinks unavailable: {exc}")
            env = {"FASTEMBED_CACHE_PATH": "alias/../models", "WAVEFOUNDRY_ONNX_SRC_CACHE": "alias/../models",
                   "WAVEFOUNDRY_MODEL_BUNDLE": "alias/../models.zip"}
            for flags in ([], ["--model-bundle", "alias/../models.zip"]):
                with self.subTest(flags=flags), patch.dict(os.environ, env), setup_requirements.setup_request(flags):
                    argv = shlex.split(setup_requirements.retry_command(self.root, windows=False))
                    archive = Path(argv[argv.index("--model-bundle") + 1])
                    self.assertTrue(archive.is_absolute())
                    self.assertTrue(archive.samefile(env["WAVEFOUNDRY_MODEL_BUNDLE"]))
                    for setting in argv[1:3]:
                        key, path = setting.split("=", 1)
                        self.assertTrue(Path(path).is_absolute())
                        self.assertTrue(Path(path).samefile(env[key]))

    def test_contended_lock_is_not_a_permission_denial(self):
        busy = runtime_lock.RuntimeLockBusy(errno.EACCES, "busy")
        self.assertIsNone(setup_index._access_error(busy))
        remedy = setup_index._model_failure_message(
            model_name="demo", model_kind="embedding", action="setup", exc=busy, root=self.root)
        self.assertIn("Wait for setup", remedy)
        self.assertNotIn("sandbox", remedy)
        lock, probe = Mock(), Mock()
        probe.acquire.side_effect = busy
        with patch.object(setup_index, "_dependency_install_lock", side_effect=[lock, probe]), \
             redirect_stderr(io.StringIO()) as err, setup_index._held_install_lock(self.root):
            lock.acquire.assert_called_once()
        self.assertNotIn("sandbox", err.getvalue())
        self.assertIn("Waiting", err.getvalue())

    def test_model_diagnostic_does_not_try_to_create_an_inaccessible_cache(self):
        def describe(exc):
            with patch.object(Path, "mkdir", side_effect=AssertionError("diagnostic attempted to write")):
                return setup_index._model_failure_message(
                    model_name="demo", model_kind="embedding", action="indexing", exc=exc, root=self.root)

        denied = RuntimeError("load failed")
        denied.__cause__ = PermissionError(errno.EPERM, "operation not permitted", "blocked/model.onnx")
        message = describe(denied)
        self.assertIn("blocked/model.onnx", message)
        self.assertIn("approval", message)
        self.assertIn("terminal outside the sandbox", message)
        self.assertNotIn("network access", message)
        network = describe(ConnectionError("network is unreachable"))
        self.assertIn("network access", network)
        self.assertIn(model_bundle.bundle_name(), network)
        self.assertIn("writable model cache", network)
        tls = describe(RuntimeError("ConnectError: certificate verify failed"))
        self.assertIn("trust store", tls)
        self.assertNotIn("sandbox", tls)
