"""Public setup controls with real published SQLite state and inert model leaves."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import types
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "tests"))

import inference_provider
import inference_profile
import model_bundle
import setup_index
import tensorwell_client
import test_indexer as indexer_tests


class SetupProviderPreflightTests(unittest.TestCase):
    def pin_modules(self, modules):
        missing = object()
        previous = {name: sys.modules.get(name, missing) for name in modules}

        def restore():
            for name, value in previous.items():
                if value is missing:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = value

        self.addCleanup(restore)
        sys.modules.update(modules)

    def setUp(self):
        # Other framework test loaders deliberately replace these sys.modules
        # entries. Pin this fixture's patched objects for dynamic imports too.
        self.real_select_embedder = inference_provider.select_embedder
        self.real_report = setup_index.report_embedding_provider_decision
        self.real_select = setup_index.provider_policy.select_embedding_providers
        self.pin_modules({
            "setup_index": setup_index, "inference_provider": inference_provider,
            "inference_profile": inference_profile, "tensorwell_client": tensorwell_client,
            "model_bundle": model_bundle,
        })
        # Existing fixture publishes real deterministic vectors through build_index.
        self.fixture = indexer_tests.ExplicitPrecisionRebuildTests("runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture._seed("full")
        self.indexer = self.fixture.bi
        self.root = self.fixture.root
        # Most boundary controls require actual work; no-work controls reseed.
        self.source = self.root / "docs/guide.md"
        self.source.write_text(self.source.read_text() + "\nPending setup update.\n")
        self.before = self.fixture._snapshot()
        self.real_setup_build = setup_index.build_index
        self.events = []
        self.gpu = ["CoreMLExecutionProvider"]
        self.covered = True
        self.reason = "discovery_unavailable"
        self.selections = 0
        self.choose = None
        self.adapter = types.SimpleNamespace(provider="fixture-service")
        self.accel = types.SimpleNamespace(
            GPU_PROVIDERS=("CoreMLExecutionProvider", "CUDAExecutionProvider"),
            CLEAN_ONNX_SOURCES={self.indexer.DOCS_MODEL, self.indexer.CODE_MODEL},
            _available_gpu_providers=lambda: list(self.gpu),
            _coreml_static_probe_cache={},
            make_embedder=lambda model, providers: self.leaf("compile", model),
            make_reranker=lambda model, providers: self.leaf("reranker", model),
        )
        self.enterContext(patch.dict(os.environ, {
            "WAVEFOUNDRY_DISABLE_TENSORWELL": "0", "WAVEFOUNDRY_EMBED_PROVIDER": "auto",
            "WAVEFOUNDRY_EMBED_PROVIDER_SELECTED": "", "WAVEFOUNDRY_DISABLE_RERANKER": "0",
        }))
        self.enterContext(patch.object(inference_profile, "PROVIDER", "tensorwell"))
        self.enterContext(patch.object(inference_profile, "ADAPTER_MODULE", ""))
        self.enterContext(patch.object(inference_provider, "select_embedder", side_effect=self.select))
        self.enterContext(patch.object(inference_provider, "select_reranker", side_effect=self.select_reranker))
        self.enterContext(patch.object(self.indexer, "accel_embedder", self.accel))
        self.pin_modules({"accel_embedder": self.accel})
        self.enterContext(patch.object(self.indexer, "_onnx_providers", side_effect=lambda: self.gpu or ["CPUExecutionProvider"]))
        self.enterContext(patch.object(setup_index, "_load_indexer_module", return_value=self.indexer))
        self.enterContext(patch.object(setup_index, "_indexer_models", side_effect=self.models))
        self.enterContext(patch.object(setup_index, "_indexer_reranker_model", return_value="fixture-reranker"))
        self.enterContext(patch.object(setup_index, "ensure_deps"))
        self.enterContext(patch.object(setup_index, "_reexec_with_venv_if_needed"))
        self.enterContext(patch.object(model_bundle, "find_local_bundle", return_value=None))
        self.enterContext(patch.object(model_bundle, "local_model_set_status", return_value="current"))
        self.enterContext(patch.object(model_bundle, "attest_online_cache", return_value=False))
        self.enterContext(patch.object(setup_index, "_prewarm_required_model", side_effect=lambda model, **kw: self.leaf("warm", model)))
        self.enterContext(patch.object(setup_index, "report_embedding_provider_decision", side_effect=lambda **kw: self.leaf("probe", kw["model_name"])))
        self.enterContext(patch.object(setup_index.provider_policy, "select_embedding_providers", side_effect=lambda: types.SimpleNamespace(providers=self.gpu or ["CPUExecutionProvider"])))
        self.enterContext(patch.object(setup_index, "build_index", side_effect=self.build))
        self.enterContext(patch.object(setup_index, "_optimize_after_build"))
        self.enterContext(patch.object(setup_index, "_spawn_background_code_build"))
        self.enterContext(patch.object(setup_index, "_spawn_background_docs_build"))

    def models(self, include_code, code_only=False):
        models = [] if code_only else [self.indexer.DOCS_MODEL]
        if include_code or code_only:
            models.append(self.indexer.CODE_MODEL)
        return list(dict.fromkeys(models))

    def leaf(self, kind, model):
        self.events.append((kind, model))
        return None

    def select(self, model, precision_class="full", *, diagnostic=None):
        self.selections += 1
        selected = self.choose(model, self.selections) if self.choose else self.covered
        self.events.append(("select", selected))
        return tensorwell_client._selection_result(self.adapter if selected else None,
            "qualified_pair" if selected else self.reason, diagnostic)

    def select_reranker(self, model, *, diagnostic=None):
        return tensorwell_client._selection_result(self.adapter, "qualified_pair", diagnostic)

    def build(self, root, **kwargs):
        self.events.append(("build", kwargs["full"]))
        if not kwargs["full"]:
            refused = self.indexer._implicit_precision_refusal(self.fixture.index_dir, None)
            if refused:
                print(refused["failure"], file=sys.stderr)
                raise subprocess.CalledProcessError(2, "fixture indexer")

    def run_setup(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = setup_index.main(["--root", str(self.root), *args])
        self.assertEqual(self.fixture._snapshot(), self.before, "published vectors and bookkeeping changed")
        return code, out.getvalue()

    def prepared(self):
        return [event for event in self.events if event[0] in {"warm", "probe", "compile", "reranker"}]

    def test_unavailable_cpu_refuses_before_any_preparation_and_qualified_control_skips(self):
        self.covered = False
        self.gpu = []
        code, output = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("recorded full, requested int8", output)
        self.assertIn("discovery_unavailable", output)
        self.assertEqual(self.prepared(), [])
        self.assertFalse(any(e[0] == "build" for e in self.events))
        self.events.clear()
        self.covered = True
        self.gpu = ["CoreMLExecutionProvider"]
        code, output = self.run_setup()
        self.assertEqual(code, 0)
        self.assertEqual(self.prepared(), [])
        self.assertIn("selection only", output)
        self.assertNotIn("executed inference", output)

    def test_absent_service_uses_compatible_automatic_local_preparation(self):
        self.covered = False
        code, output = self.run_setup()
        self.assertEqual(code, 0)
        self.assertTrue(any(kind == "warm" for kind, _ in self.prepared()))
        self.assertTrue(any(kind == "probe" for kind, _ in self.prepared()))
        self.assertTrue(any(kind == "compile" for kind, _ in self.prepared()))
        self.assertNotIn("compatibility unverified", output)
        self.assertEqual(os.environ["WAVEFOUNDRY_EMBED_PROVIDER"], "auto")

    def test_fresh_legacy_unknown_compatible_local_and_full_rebuild_controls(self):
        self.covered = False
        self.gpu = []
        for prior in ({}, {"model_versions": {"docs": "legacy-model"}, "content": ["docs"]},
                      {"model_versions": {"docs": "model@unknown"}, "content": ["docs"]}):
            with self.subTest(prior=prior), patch.object(self.indexer, "_load_meta", return_value=prior):
                self.events.clear()
                self.assertEqual(self.run_setup()[0], 0)
                self.assertTrue(self.prepared())
        # Explicit local policy preserves preparation under availability prediction.
        self.gpu = ["CoreMLExecutionProvider"]
        with patch.object(inference_profile, "PROVIDER", "local"):
            self.events.clear()
            self.assertEqual(self.run_setup()[0], 0)
            self.assertTrue(self.prepared())
        self.gpu = []
        self.events.clear()
        self.assertEqual(self.run_setup("--full")[0], 0)
        self.assertTrue(self.prepared())
        self.assertIn(("build", True), self.events)
        # Recognized compatible INT8 still supports ordinary local setup.
        meta = self.indexer._load_meta(self.fixture.index_dir)
        meta["model_versions"] = {layer: "model@int8@fixture" for layer in ("docs", "code")}
        with patch.object(self.indexer, "_load_meta", return_value=meta):
            self.events.clear()
            self.assertEqual(self.run_setup()[0], 0)
            self.assertTrue(self.prepared())

    def test_mixed_coverage_prepares_only_uncovered_compatible_model(self):
        self.enterContext(patch.object(self.indexer, "CODE_MODEL", "fixture-code"))
        self.accel.CLEAN_ONNX_SOURCES.add("fixture-code")
        self.choose = lambda model, count: model != "fixture-code"
        with patch.object(self.indexer, "_load_meta", return_value={}):
            self.assertEqual(self.run_setup()[0], 0)
        prepared = self.prepared()
        self.assertIn(("warm", "fixture-code"), prepared)
        self.assertIn(("compile", "fixture-code"), prepared)
        self.assertTrue(all(model == "fixture-code" for kind, model in prepared))
        # Requested detached layers are assessed before foreground preparation.
        for flag in ("--background-code", "--background-docs"):
            with self.subTest(flag=flag):
                self.events.clear()
                self.assertEqual(self.run_setup(flag)[0], 0)
                if flag == "--background-code":
                    self.assertEqual(self.prepared(), [])  # uncovered work is detached
                else:
                    self.assertTrue(self.prepared())

    def test_changed_selection_allows_compatible_local_work(self):
        for vanish_at in (2, 3, 4):
            with self.subTest(vanish_at=vanish_at):
                self.events.clear()
                self.selections = 0
                self.choose = lambda model, count: count < vanish_at
                code, output = self.run_setup()
                self.assertEqual(code, 0)
                self.assertTrue(self.prepared())
                self.assertIn("discovery_unavailable", output)

    def test_provider_probe_rejection_rechecks_precision_before_native_accel(self):
        self.covered = False
        def reject_probe(**kwargs):
            self.leaf("probe", kwargs["model_name"])
            self.gpu = []
        with patch.object(setup_index, "report_embedding_provider_decision", side_effect=reject_probe):
            code, output = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("recorded full, requested int8", output)
        self.assertTrue(any(kind == "warm" for kind, _ in self.prepared()))
        self.assertFalse(any(kind in {"compile", "reranker"} for kind, _ in self.prepared()))
        self.assertFalse(any(event[0] == "build" for event in self.events))

    def save_failure(self, *, verified=True, eligible=True):
        self.covered = False
        policy = setup_index.provider_policy
        def probe(*, model_name):
            self.leaf("probe", model_name)
            self.gpu = []
            return policy.ProviderDecision(policy.CPU_PROVIDER, (policy.CPU_PROVIDER,),
                (policy.COREML_PROVIDER, policy.CPU_PROVIDER), "failed to save",
                coreml_write_failure="CoreML SaveModel failed", cpu_verified=verified,
                coreml_fallback_eligible=eligible)
        self.enterContext(patch.object(setup_index, "report_embedding_provider_decision", side_effect=probe))
        self.cache_match = self.enterContext(patch.object(model_bundle, "canonical_cache_matches", return_value=True))

    def install_cpu_fixture(self, *, drift=False):
        fixture = self.fixture
        class OfflineCPU:
            def __init__(self, *, model_name, providers, local_files_only):
                if not local_files_only or providers != ["CPUExecutionProvider"]:
                    raise AssertionError("expected offline CPU execution")
                self.model_name = model_name
                self.providers = providers
                self.model = types.SimpleNamespace(model=types.SimpleNamespace(get_providers=lambda: self.providers))

            def embed(self, texts, batch_size=256):
                if drift == "session":
                    self.model.model = types.SimpleNamespace(get_providers=lambda: self.providers)
                elif drift:
                    self.providers = ["CoreMLExecutionProvider", "CPUExecutionProvider"]
                return fixture.embedder.embed(texts, batch_size=batch_size)
        self.pin_modules({"fastembed": types.SimpleNamespace(TextEmbedding=OfflineCPU)})
        self.use_real_index_build()

    def test_save_failure_updates_real_index_offline_and_restores_selection(self):
        self.save_failure()
        self.install_cpu_fixture()
        model = self.indexer.DOCS_MODEL
        # Neither an old process cache nor the static INT8 constructor may win.
        with patch.dict(self.indexer._EMBEDDER_CACHE, {model: object()}):
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(out):
                result = setup_index.main(["--root", str(self.root)])
        self.assertEqual(result, 0, out.getvalue())
        self.assertTrue(self.fixture.calls)
        self.assertIn("verified full-precision CPU", out.getvalue())
        self.assertNotIn("Restore compatible service", out.getvalue())
        self.assertNotIn(("compile", model), self.events)
        self.assertEqual(self.events.count(("probe", model)), 1)
        versions = self.indexer._load_meta(self.fixture.index_dir)["model_versions"]
        for layer in ("docs", "code"):
            self.assertIn("@full@", versions[layer])
        self.assertNotIn(setup_index.provider_policy.SETUP_FULL_CPU_ENV, os.environ)
        self.assertEqual(self.indexer._predicted_precision_class(model, []), "int8")

    def run_mixed_retry(self, *, implicit=None):
        self.covered = False
        self.install_cpu_fixture()
        policy = setup_index.provider_policy
        attempts = []
        full_cpu = sys.modules["fastembed"].TextEmbedding

        def embedding(*, providers, **kwargs):
            if len(providers) == 1:
                return full_cpu(providers=providers, **kwargs)
            attempts.append(providers[0])
            if len(attempts) == 1:
                raise RuntimeError("SaveModel failed. Path=/var/folders/private/user/T/model")
            message = "Failed to create a working directory appropriate for URL: /secret"
            if implicit is None:
                raise RuntimeError(message)
            # ORT can print the error and silently return a CPU-only session.
            print(message)
            cpu = full_cpu(providers=[policy.CPU_PROVIDER], **kwargs)
            embed = cpu.embed
            cpu.embed = lambda texts: implicit(list(embed(texts)))
            return cpu

        def probe(provider, *, model_name):
            with patch.object(sys.modules["fastembed"], "TextEmbedding", embedding):
                result = setup_index._measure_embedding_provider(provider, model_name=model_name)
            line = setup_index._provider_probe_result_line(result)
            self.gpu = []
            return setup_index._provider_probe_outcome(provider, 0, line, "")

        # Substitute only the model sessions and child transport on the decision path.
        with (
            patch.object(setup_index, "SCRIPTS_DIR", self.root / ".wavefoundry/framework/scripts"),
            patch.object(setup_index, "report_embedding_provider_decision", self.real_report),
            patch.object(setup_index, "_probe_embedding_provider", probe),
            patch.object(policy, "select_embedding_providers", self.real_select),
            patch.object(policy, "available_onnx_providers", return_value=[policy.COREML_PROVIDER, policy.CPU_PROVIDER]),
            patch.object(policy, "nvidia_gpu_present", return_value=False),
            patch.object(model_bundle, "canonical_cache_matches", return_value=True),
            redirect_stdout(io.StringIO()) as out, redirect_stderr(out),
        ):
            status = setup_index.main(["--root", str(self.root)])
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0], policy.COREML_PROVIDER)
        self.assertFalse(Path(attempts[1][1]["ModelCacheDirectory"]).exists())
        self.assertNotIn("/secret", out.getvalue())
        self.assertNotIn("/private/user", out.getvalue())
        self.assertNotIn(policy.SETUP_FULL_CPU_ENV, os.environ)
        self.assertEqual(os.environ[policy.SETUP_SELECTED_ENV], "")
        return status, out.getvalue()

    def test_private_working_directory_failure_refreshes_changed_full_index(self):
        original = self.indexer._load_meta(self.fixture.index_dir)["model_versions"]
        status, output = self.run_mixed_retry()
        self.assertEqual(status, 0, output)
        for text in ("SaveModel", "working directory", "using verified full-precision CPU session"):
            self.assertIn(text, output)
        self.assertIn("Pending setup update.", str(self.fixture._snapshot()[1]["chunks_docs"]))
        self.assertEqual(self.indexer._load_meta(self.fixture.index_dir)["model_versions"], original)
        self.assertIn("@full@", original["docs"])

    def test_valid_implicit_retry_can_refresh(self):
        status, output = self.run_mixed_retry(implicit=lambda rows: rows)
        self.assertEqual(status, 0, output)
        self.assertIn("Pending setup update.", str(self.fixture._snapshot()[1]["chunks_docs"]))

    def test_implicit_retry_rejects_wrong_width(self):
        before = self.fixture._snapshot()
        status, output = self.run_mixed_retry(implicit=lambda rows: [row[:-1] for row in rows])
        self.assertEqual(status, 2, output)
        self.assertEqual(self.fixture._snapshot(), before)

    def test_implicit_retry_rejects_nan(self):
        before = self.fixture._snapshot()
        status, output = self.run_mixed_retry(implicit=lambda rows: [[float("nan")] * len(row) for row in rows])
        self.assertEqual(status, 2, output)
        self.assertEqual(self.fixture._snapshot(), before)

    def test_verified_cpu_cannot_override_ineligible_retry(self):
        self.save_failure(verified=True, eligible=False)
        status, output = self.run_setup()
        self.assertEqual(status, 2, output)
        self.assertIn("retained", output)
        self.assertFalse(any(kind == "build" for kind, _ in self.events))

    def test_save_failure_refuses_unverified_cpu_and_preserves_retry_options(self):
        self.save_failure(verified=False)
        status, out = self.run_setup("--include-tests")
        self.assertEqual(status, 2)
        for text in ("CoreML", "retained", "outside the sandbox", "--include-tests", str(self.root),
                     "active refresh finish", "check index freshness", "writers are idle"):
            self.assertIn(text, out)
        for text in ("Restore compatible service", "--full", "discovery_backoff"):
            self.assertNotIn(text, out)
        self.assertFalse(any(k == "build" for k, _ in self.events))

    def test_save_failure_refuses_unknown_identity_and_explicit_override(self):
        self.save_failure()
        meta = self.indexer._load_meta(self.fixture.index_dir)
        meta["model_versions"]["docs"] = self.indexer.DOCS_MODEL + "@full@different"
        with patch.object(self.indexer, "_load_meta", return_value=meta):
            self.assertEqual(self.run_setup()[0], 2)
        self.gpu = ["CoreMLExecutionProvider"]
        with patch.dict(os.environ, {"WAVEFOUNDRY_EMBED_PROVIDER": "coreml"}):
            status, out = self.run_setup()
            self.assertEqual(status, 2)
            self.assertIn("Cannot verify a compatible", out)
            self.cache_match.assert_not_called()
        self.gpu = ["CoreMLExecutionProvider"]
        self.cache_match.return_value = False
        self.assertEqual(self.run_setup()[0], 2)
        self.cache_match.assert_called_once_with()
        self.assertFalse(any(k == "build" for k, _ in self.events))

    def test_save_failure_rechecks_release_bytes_in_worker(self):
        self.save_failure()
        self.cache_match.side_effect = [True, False]
        self.install_cpu_fixture()
        status, out = self.run_setup()
        self.assertEqual(status, 2, out)
        self.assertIn("no longer matches", self.results[0]["failure"])
        self.assertFalse(self.fixture.calls)

    def test_save_failure_worker_switch_prevents_publication(self):
        self.assert_rejected_worker_change(True)

    def test_save_failure_rejects_replacement_session_with_same_provider(self):
        self.assert_rejected_worker_change("session")

    def assert_rejected_worker_change(self, drift):
        self.save_failure()
        self.install_cpu_fixture(drift=drift)
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(out):
            status = setup_index.main(["--root", str(self.root)])
        self.assertEqual(status, 2, out.getvalue())
        self.assertIn("verified full-precision CPU", self.results[0]["failure"])
        self.assertEqual(len(self.results), 1)
        self.assertTrue(self.fixture.calls)
        # A recovered fence gets a new attempt ID. Generation, vectors and
        # published model/file identities must still describe the prior snapshot.
        before, after = self.before[1], self.fixture._snapshot()[1]
        self.assertEqual(after["build_state"][0][2:], before["build_state"][0][2:])
        self.assertTrue(self.indexer._get_index_state_store().build_epoch_token(self.fixture.index_dir))
        old_id, new_id = before["build_state"][0][1], after["build_state"][0][1]
        self.assertEqual(after["meta"], [(k, v.replace(old_id, new_id)) for k, v in before["meta"]])
        for name in before.keys() - {"build_state", "secret_scan_cache", "meta"}:
            self.assertEqual(after[name], before[name], name)

    def test_save_failure_scoped_to_one_of_two_local_models(self):
        policy = setup_index.provider_policy
        self.enterContext(patch.object(self.indexer, "CODE_MODEL", "fixture-code"))
        self.accel.CLEAN_ONNX_SOURCES.add("fixture-code")
        self.settle_source()
        self.save_failure()
        fail = setup_index.report_embedding_provider_decision.side_effect
        models = [self.indexer.DOCS_MODEL, self.indexer.CODE_MODEL]
        for failed in models:
            def probe(*, model_name):
                self.assertNotIn(policy.SETUP_SELECTED_ENV, os.environ)
                if model_name == failed:
                    return fail(model_name=model_name)
                return policy.ProviderDecision(policy.COREML_PROVIDER, (policy.COREML_PROVIDER,),
                                               (policy.COREML_PROVIDER,), "verified")
            with setup_index._provider_scope(), patch.object(
                    setup_index, "report_embedding_provider_decision", side_effect=probe):
                setup_index._select_local_models(self.root, models, full=False)
                self.assertEqual(self.indexer._setup_full_cpu_models(), (failed,))
                self.assertEqual(os.environ[policy.SETUP_SELECTED_ENV], policy.COREML_PROVIDER)

    def test_loss_after_preflight_still_hits_direct_indexer_guard(self):
        def change_at_build(root, **kwargs):
            self.gpu = []
            return self.build(root, **kwargs)
        with patch.object(setup_index, "build_index", side_effect=change_at_build):
            code, output = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("Implicit precision conversion refused", output)
        self.assertEqual(self.prepared(), [])
        # Exercise the actual public indexer entry, not the setup wrapper.
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            result = self.indexer.build_index(self.root, content="all")
        self.assertTrue(result["failed"])
        self.assertIn("precision_changes", result)
        self.assertEqual(self.fixture._snapshot(), self.before)

    def test_bounded_diagnostics_and_explicit_controls(self):
        self.covered = False
        self.gpu = []
        for reason in ("unsupported_model", "index_precision_mismatch", "provider_policy", "disabled",
                       "incompatible_profiles", "capabilities_unsupported", "discovery_unavailable"):
            with self.subTest(reason=reason):
                self.reason = reason
                code, output = self.run_setup()
                self.assertEqual(code, 2)
                self.assertIn(reason, output)
                self.assertNotIn("Tensorwell is stopped", output)
                self.assertIn("compatible", output)
        private = "Authorization: Bearer private-token http://private-discovery"
        with patch.object(inference_provider, "select_embedder", side_effect=RuntimeError(private)):
            code, output = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("selection_unknown", output)
        self.assertNotIn(private, output)
        self.assertNotIn("private-token", output)
        # An explicit CPU request must still hit a known precision mismatch.
        with patch.dict(os.environ, {"WAVEFOUNDRY_EMBED_PROVIDER": "cpu"}):
            self.assertEqual(self.run_setup()[0], 2)

    def test_early_and_repeated_guard_mutants_expose_unwanted_preparation(self):
        self.covered = False
        self.gpu = []
        with patch.object(setup_index, "_check_setup_precision"):
            code, _ = self.run_setup()
        self.assertEqual(code, 2)
        self.assertTrue(any(kind == "warm" for kind, _ in self.prepared()))
        # A probe can alter local precision after the initial compatible check.
        self.events.clear()
        self.gpu = ["CoreMLExecutionProvider"]
        original = setup_index._check_setup_precision
        calls = []
        def once(*args):
            calls.append(1)
            if len(calls) == 1:
                original(*args)
        def reject_probe(**kwargs):
            self.leaf("probe", kwargs["model_name"])
            self.gpu = []
        with patch.object(setup_index, "_check_setup_precision", side_effect=once), \
             patch.object(setup_index, "report_embedding_provider_decision", side_effect=reject_probe):
            self.assertEqual(self.run_setup()[0], 2)
        self.assertTrue(any(kind == "compile" for kind, _ in self.prepared()))

    def use_real_index_build(self, before_build=None):
        self.results = []
        def run_indexer(root, **kwargs):
            if before_build is not None:
                before_build()
            result = self.indexer.build_index(root, **kwargs)
            self.results.append(result)
            if result.get("failed"):
                raise subprocess.CalledProcessError(2, "fixture indexer")
        self.enterContext(patch.object(setup_index, "build_index", side_effect=self.real_setup_build))
        self.enterContext(patch.object(setup_index, "_run_indexer", side_effect=run_indexer))

    def settle_source(self):
        self.fixture._seed("full")
        self.before = self.fixture._snapshot()
        self.events.clear()

    def test_current_plan_skips_preparation_but_reaches_real_build(self):
        self.settle_source()
        self.covered = False
        self.use_real_index_build()
        with patch.object(self.indexer, "_get_embedder", side_effect=AssertionError("unexpected embedding")):
            code, output = self.run_setup()
        self.assertEqual(code, 0)
        self.assertIn("Normal index validation continues", output)
        self.assertEqual(self.prepared(), [])
        self.assertEqual(len(self.results), 1)
        self.assertTrue(self.results[0]["up_to_date"])
        self.assertEqual(self.results[0]["files_indexed"], 0)

    def test_changed_work_uses_local_preparation_and_real_build(self):
        self.covered = False
        self.use_real_index_build()
        with patch.object(self.indexer, "_get_embedder", return_value=self.fixture.embedder):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = setup_index.main(["--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertTrue(self.prepared())
        self.assertFalse(self.results[0]["up_to_date"])
        self.assertGreater(self.results[0]["files_indexed"], 0)
        self.assertTrue(self.fixture.calls)

    def test_invalid_extension_cannot_gain_no_work_exemption(self):
        self.settle_source()
        with patch.object(inference_profile, "PROVIDER", "extension"), \
             patch.object(inference_provider, "select_embedder", side_effect=self.real_select_embedder):
            code, output = self.run_setup()
        self.assertEqual(code, 2)
        self.assertEqual(self.prepared(), [])
        self.assertIn("Declared inference provider is unavailable", output)

    def test_nonsemantic_special_paths_do_not_use_no_work_assessment(self):
        for flag in ("--deps-only", "--graph-only", "--prewarm-only"):
            with self.subTest(flag=flag), \
                 patch.object(setup_index, "_setup_semantic_work_is_current", side_effect=AssertionError("unexpected planning")), \
                 patch.object(setup_index, "_run_indexer"):
                self.assertEqual(self.run_setup(flag)[0], 0)

    def test_source_change_after_current_plan_is_indexed_by_real_build(self):
        self.settle_source()
        self.covered = False
        def change_source():
            self.source.write_text(self.source.read_text() + "\nArrived after planning.\n")
        self.use_real_index_build(change_source)
        with patch.object(self.indexer, "_get_embedder", return_value=self.fixture.embedder):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = setup_index.main(["--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(self.prepared(), [])
        self.assertFalse(self.results[0]["up_to_date"])
        self.assertGreater(self.results[0]["files_indexed"], 0)
        self.assertTrue(self.fixture.calls)

    def test_provider_change_after_current_plan_retains_published_snapshot(self):
        self.settle_source()
        self.covered = False
        self.use_real_index_build(lambda: self.gpu.clear())
        with patch.object(self.indexer, "_get_embedder", side_effect=AssertionError("incompatible embedding")):
            code, output = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("Implicit precision conversion refused", output)
        self.assertEqual(self.prepared(), [])
        self.assertTrue(self.results[0]["failed"])

    def test_uncertain_plan_preserves_normal_preparation_without_exception_text(self):
        self.covered = False
        for result in (None, {}, {"up_to_date": "true"}, {"up_to_date": True, "failed": True}):
            with self.subTest(result=result), patch.object(self.indexer, "build_index", return_value=result):
                self.events.clear()
                self.assertEqual(self.run_setup()[0], 0)
                self.assertTrue(self.prepared())
        with patch.object(self.indexer, "build_index", side_effect=ValueError("private diagnostic")):
            self.events.clear()
            code, output = self.run_setup()
        self.assertEqual(code, 0)
        self.assertTrue(self.prepared())
        self.assertNotIn("private diagnostic", output)

    def test_planner_matches_scope_and_flags_and_does_not_override_rebuild(self):
        for flag, content in (("--docs-only", "docs"), ("--code-only", "code"),
                              ("--background-code", "all"), ("--background-docs", "all")):
            with self.subTest(flag=flag), patch.object(self.indexer, "build_index", wraps=self.indexer.build_index) as plan:
                self.assertEqual(self.run_setup(flag, "--include-tests", "--include-generated")[0], 0)
                self.assertEqual(plan.call_args.kwargs, dict(content=content, include_tests=True,
                                                           include_generated=True, dry_run=True))
        self.covered = False
        for flag in ("--full", "--rechunk"):
            with self.subTest(flag=flag), patch.object(self.indexer, "build_index") as plan:
                self.events.clear()
                self.assertEqual(self.run_setup(flag)[0], 0)
                plan.assert_not_called()
                self.assertTrue(self.prepared())

    def test_canonical_plan_observes_self_hosted_sources_and_identity_changes(self):
        code = self.root / ".wavefoundry/framework/scripts/example.py"
        code.parent.mkdir(parents=True, exist_ok=True)
        code.write_text("def example(): return 1\n")
        config = self.root / "docs/workflow-config.json"
        config.write_text('{"indexing":{"project_include_prefixes":{"code":[".wavefoundry/framework/scripts"]}}}')
        self.settle_source()
        self.covered = False
        code.write_text("def example(): return 2\n")
        self.assertEqual(self.run_setup()[0], 0)
        self.assertTrue(self.prepared())
        self.settle_source()
        for owner, field in ((self.indexer, "WALKER_VERSION"), (self.indexer._get_chunker(), "CHUNKER_VERSION")):
            with self.subTest(field=field), patch.object(owner, field, str(getattr(owner, field)) + "-changed"):
                self.events.clear()
                self.assertEqual(self.run_setup()[0], 0)
                self.assertTrue(self.prepared())


if __name__ == "__main__":
    unittest.main()
