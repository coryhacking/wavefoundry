"""Wave 1p517: tests for the GPU static-shape embedder dispatch + pooling.

Hardware-free: the ONNX session and tokenizer are mocked, so these run in CI without a
GPU/ANE (per AC-7). The real CoreML cos-equivalence is validated on the operator's machine.
"""
from __future__ import annotations

import importlib.util
import contextlib
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

SCRIPTS = Path(__file__).resolve().parent.parent


def load_accel():
    spec = importlib.util.spec_from_file_location("accel_embedder", SCRIPTS / "accel_embedder.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["accel_embedder"] = mod
    spec.loader.exec_module(mod)
    return mod


# Wave 1z8ox (change 1z8ow): the timed sites these tests fake now call
# run_with_tree_kill; route it back through isolated_run so the existing fakes
# still intercept (each test asserts its fake was called).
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


class _Enc:
    def __init__(self, seq):
        self.ids = [1] * seq
        self.attention_mask = [1] * seq
        self.type_ids = [0] * seq


class _FakeTokenizer:
    def enable_truncation(self, **_): pass
    def enable_padding(self, **_): pass
    def encode_batch(self, texts):
        return [_Enc(512) for _ in texts]


class _FakeSession:
    """Returns a fixed [B, S, H] hidden state; row r's CLS token (pos 0) = unit vector e_r."""
    def __init__(self, hidden):
        self._hidden = hidden
        self._names = ["input_ids", "attention_mask", "token_type_ids"]

    def get_inputs(self):
        return [type("I", (), {"name": n}) for n in self._names]

    def run(self, _outputs, feed):
        b = feed["input_ids"].shape[0]
        return [self._hidden[:b]]


class _RecordingSession(_FakeSession):
    """_FakeSession that records the batch dimension submitted on every run() call."""
    def __init__(self, hidden):
        super().__init__(hidden)
        self.submitted_batches = []

    def run(self, _outputs, feed):
        self.submitted_batches.append(int(feed["input_ids"].shape[0]))
        return super().run(_outputs, feed)


def _make_embedder(ae, hidden):
    """Build a StaticShapeEmbedder bypassing __init__ (no real ONNX/CoreML)."""
    emb = ae.StaticShapeEmbedder.__new__(ae.StaticShapeEmbedder)
    emb.model_name = "fake/model"
    emb.provider = "CoreMLExecutionProvider"
    emb.session = _FakeSession(hidden)
    emb.input_names = ["input_ids", "attention_mask", "token_type_ids"]
    emb.tokenizer = _FakeTokenizer()
    return emb


class _FakeRerankSession:
    """Cross-encoder session: returns a [B, 1] logit; row r's logit = r (asserts per-passage order).

    Mirrors the RoBERTa reranker, which takes only input_ids + attention_mask (no token_type_ids).
    """
    def __init__(self):
        self._names = ["input_ids", "attention_mask"]

    def get_inputs(self):
        return [type("I", (), {"name": n}) for n in self._names]

    def get_outputs(self):
        return [type("O", (), {"name": "logits"})]

    def run(self, _outputs, feed):
        b = feed["input_ids"].shape[0]
        return [np.arange(b, dtype=np.float32).reshape(b, 1)]


def _make_reranker(ae):
    """Build a StaticShapeReranker bypassing __init__ (no real ONNX/CoreML)."""
    rr = ae.StaticShapeReranker.__new__(ae.StaticShapeReranker)
    rr.model_name = "fake/reranker"
    rr.provider = "CoreMLExecutionProvider"
    rr.session = _FakeRerankSession()
    rr.input_names = ["input_ids", "attention_mask"]   # roberta reranker: no token_type_ids
    rr.output_name = "logits"
    rr.tokenizer = _FakeTokenizer()
    return rr


class AccelEmbedderTests(unittest.TestCase):
    def setUp(self):
        self.ae = load_accel()

    def _recording_embedder(self, provider):
        hidden = np.zeros((self.ae.STATIC_BATCH, 4, 3), dtype=np.float32)
        hidden[:, 0, 0] = 1.0
        emb = _make_embedder(self.ae, hidden)
        emb.provider = provider
        emb.session = _RecordingSession(hidden)
        return emb

    def test_int8_cpu_embed_submits_one_real_row_per_call(self):
        # Wave 1v454 (AC-1/AC-2). The INT8 export quantizes activations with 48
        # DynamicQuantizeLinear ops, and that operator emits a per-tensor scalar scale derived
        # from ReduceMin/ReduceMax over the WHOLE input tensor — batch dimension included. So a
        # row's quantized values depend on its batch neighbours: measured on the shipped graph,
        # the same text drifts to cos 0.99630791 when 30 real neighbours replace empty padding
        # rows, and the query shape (1 real + 31 empty) differs from the bulk-index shape
        # (32 real, no empties) at cos 0.996160.
        #
        # Submitting exactly one real row per call is what makes a vector a function of its own
        # text alone. Asserting on the submitted batch dimension is the CI-safe form of that
        # property: if any call carries more than one row, composition can influence the result.
        # (The real cos-equivalence is validated on the operator's machine, per this module's
        # header note.)
        emb = self._recording_embedder("CPUExecutionProvider")
        list(emb.embed([f"text {i}" for i in range(5)]))
        self.assertEqual(emb.session.submitted_batches, [1, 1, 1, 1, 1])

    def test_gpu_path_still_batches_to_static_batch(self):
        # Wave 1v454 (AC-5). The FP16 graph carries NO quantization ops and was measured
        # composition-invariant (cos 1.0), so the GPU path keeps its batching, where the GPU
        # genuinely amortizes its fixed dispatch cost. This test fails if the INT8 fix leaks
        # into the GPU path.
        emb = self._recording_embedder("CoreMLExecutionProvider")
        list(emb.embed([f"text {i}" for i in range(5)]))
        self.assertEqual(emb.session.submitted_batches, [self.ae.STATIC_BATCH])

    def test_make_embedder_int8_cpu_when_no_gpu_registered_model(self):
        # Wave 1p935: no GPU (CPU-bound machine) + a model with an INT8 clean-export source
        # (CLEAN_ONNX_SOURCES) → build the INT8-CPU StaticShapeEmbedder, NOT None. This is the core
        # of the CPU-INT8 embedder path; it replaces the pre-1p935 "no GPU → always None" behavior.
        with patch.object(self.ae, "_available_gpu_providers", return_value=[]), \
             patch.object(self.ae, "StaticShapeEmbedder") as cls:
            got = self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", ["CPUExecutionProvider"])
        self.assertIs(got, cls.return_value)
        # Constructed for the CPU EP only (no GPU provider) → the INT8 branch of StaticShapeEmbedder.
        self.assertEqual(cls.call_args.args[1], ["CPUExecutionProvider"])

    def test_coreml_static_probe_contains_native_crash_and_caches_downgrade(self):
        crashed = MagicMock(returncode=-11, stdout="", stderr="native crash")
        with patch.object(
            self.ae.subprocess_util, "isolated_run", return_value=crashed
        ) as run:
            self.assertFalse(
                self.ae._coreml_static_probe_passes(
                    "Snowflake/snowflake-arctic-embed-s", "embedder"
                )
            )
            self.assertFalse(
                self.ae._coreml_static_probe_passes(
                    "Snowflake/snowflake-arctic-embed-s", "embedder"
                )
            )
        run.assert_called_once()
        self.assertIn("capture_output", run.call_args.kwargs)
        self.assertEqual(
            run.call_args.kwargs["env"][self.ae._COREML_STATIC_PROBE_CHILD_ENV],
            "1",
        )

    def test_cached_only_probe_failure_does_not_disqualify_setup(self):
        model = "Snowflake/snowflake-arctic-embed-s"
        missing = MagicMock(returncode=1, stdout="", stderr="missing cached reference")
        healthy = MagicMock(returncode=0, stdout="", stderr="")
        with patch.object(self.ae, "_run_tree_kill", side_effect=[missing, healthy]) as run:
            self.assertFalse(self.ae._coreml_static_probe_passes(model, "embedder", cached_only=True))
            self.assertTrue(self.ae._coreml_static_probe_passes(model, "embedder"))
        first, second = run.call_args_list
        self.assertEqual(first.args[0][-1], "--cached-only")
        self.assertNotIn("--cached-only", second.args[0])

    def test_cached_only_gpu_cache_miss_never_resolves_online_or_starts_probe(self):
        model = "Snowflake/snowflake-arctic-embed-s"
        with patch.object(self.ae, "_cached_embedder_files", return_value=None), \
                patch.object(self.ae, "_coreml_static_probe_passes") as probe, \
                patch.object(self.ae, "_resolve_model_files") as resolve:
            self.assertIsNone(self.ae.make_embedder(model, [self.ae.COREML_PROVIDER], cached_only=True))
        probe.assert_not_called()
        resolve.assert_not_called()

    def test_coreml_static_probe_accepts_clean_child_exit(self):
        completed = MagicMock(returncode=0, stdout="", stderr="")
        with patch.object(
            self.ae.subprocess_util, "isolated_run", return_value=completed
        ) as run:
            self.assertTrue(
                self.ae._coreml_static_probe_passes(
                    "cross-encoder/ms-marco-MiniLM-L-6-v2", "reranker"
                )
            )
        run.assert_called_once()
        self.assertEqual(
            run.call_args.args[0],
            self.ae._coreml_static_probe_command("reranker", "cross-encoder/ms-marco-MiniLM-L-6-v2"),
        )

    def test_coreml_static_probe_child_activates_the_tool_venv_before_numpy(self):
        """Wave 1zu53: the probe child is not a framework script, so it must self-activate.

        Field report: on a system ``python3`` without numpy (the parent runs on it
        with the tool venv activated in-process) the child failed with
        ``No module named 'numpy'`` on every terminal ``wf setup``. Here ``-S``
        stands in for that interpreter: no site-packages, so numpy is reachable
        only through the activation, which finds a fake tool venv whose numpy
        prints a marker and exits.
        """
        import subprocess
        import tempfile

        import venv_bootstrap

        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / "tool-venv"
            python = base.joinpath(*venv_bootstrap._venv_python_relpath())
            python.parent.mkdir(parents=True)
            python.write_text("")
            major, minor = sys.version_info[:2]
            (base / "pyvenv.cfg").write_text(f"version = {major}.{minor}.0\n")
            with patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(base)}):
                site_packages = venv_bootstrap._venv_site_packages(base)
            numpy = site_packages / "numpy"
            numpy.mkdir(parents=True)
            (numpy / "__init__.py").write_text(
                "import sys\nprint('FAKE-NUMPY-FROM-TOOL-VENV')\nsys.exit(0)\n"
            )
            command = self.ae._coreml_static_probe_command(
                "embedder", "Snowflake/snowflake-arctic-embed-s"
            )
            env = dict(os.environ, WAVEFOUNDRY_TOOL_VENV=str(base))
            env.pop("PYTHONPATH", None)

            def run(code):
                return subprocess.run(
                    [sys.executable, "-B", "-S", "-c", code, *command[3:]],
                    cwd=str(Path(self.ae.__file__).resolve().parent),
                    env=env, capture_output=True, text=True, timeout=60,
                )

            probe = run(command[2])
            self.assertEqual(probe.returncode, 0, probe.stderr)
            self.assertIn("FAKE-NUMPY-FROM-TOOL-VENV", probe.stdout)
            # Control: without the activation the same interpreter cannot see numpy,
            # so the assertion above is not satisfied by an ambient numpy.
            body_only = run(self.ae._COREML_STATIC_PROBE_BODY)
            self.assertNotEqual(body_only.returncode, 0)
            self.assertIn("No module named 'numpy'", body_only.stderr)

    def _probe_stderr(self, completed) -> str:
        """Run one probe against a fake child and return what it wrote to stderr."""
        import contextlib

        buffer = io.StringIO()
        with patch.object(
            self.ae.subprocess_util, "isolated_run", return_value=completed
        ) as run, contextlib.redirect_stderr(buffer):
            self.ae._coreml_static_probe_passes(
                "Snowflake/snowflake-arctic-embed-s", "embedder"
            )
        run.assert_called_once()
        return buffer.getvalue()

    def test_probe_rejection_reports_return_code_and_stderr_tail(self):
        """1v4mu AC-1. The probe captured `completed.stderr` and branched only on
        `returncode`, discarding the cause; a field diagnosis cost a full
        reverse-engineering session and still did not find the reason."""
        message = self._probe_stderr(
            MagicMock(
                returncode=-11,
                stdout="",
                stderr="Traceback\nRuntimeError: static CoreML graph did not offload\n",
            )
        )
        self.assertIn("exit code -11", message)
        self.assertIn("static CoreML graph did not offload", message)

    def test_probe_rejection_stderr_tail_is_bounded(self):
        """1v4mu AC-2: an unbounded dump on a warning path is its own problem.
        The TAIL is kept, since the terminating exception identifies the cause."""
        noise = "x" * 40_000
        message = self._probe_stderr(
            MagicMock(
                returncode=1,
                stdout="",
                stderr=f"{noise}\nRuntimeError: the actual cause\n",
            )
        )
        self.assertLess(len(message), self.ae._PROBE_STDERR_TAIL_CHARS + 400)
        self.assertIn("...", message)
        self.assertIn("RuntimeError: the actual cause", message)
        self.assertNotIn(noise, message)

    def test_probe_rejection_message_is_path_free(self):
        """1v4mu AC-3: child stderr is arbitrary third-party output, so it is
        scrubbed. Basenames survive (a traceback is unreadable without them);
        the operator's filesystem layout does not."""
        absolute = "/Users/someone/Developer/target/.wavefoundry/framework/scripts/accel_embedder.py"
        message = self._probe_stderr(
            MagicMock(
                returncode=1,
                stdout="",
                stderr=f'  File "{absolute}", line 42, in embed\nOSError: boom\n',
            )
        )
        self.assertNotIn(absolute, message)
        self.assertNotIn("/Users/someone", message)
        self.assertIn("accel_embedder.py", message)
        self.assertIn("OSError: boom", message)

    def test_probe_rejection_keeps_prose_slashes(self):
        """Review finding: the path scrubber must not eat ordinary slashes.
        A naive absolute-path regex matches the `/` inside `GPU/CPU` and takes
        the rest of the token with it, mangling the diagnostic it exists to
        make readable."""
        message = self._probe_stderr(
            MagicMock(
                returncode=1,
                stdout="",
                stderr="RuntimeError: GPU/CPU parity failed; N/A partitions\n",
            )
        )
        self.assertIn("GPU/CPU parity failed", message)
        self.assertIn("N/A partitions", message)

    def test_probe_rejection_names_the_class_when_the_child_never_completes(self):
        """A TimeoutExpired's own str embeds the command, and the command embeds
        the entire probe source. Name the class only."""
        import contextlib
        import subprocess

        buffer = io.StringIO()
        with patch.object(
            self.ae.subprocess_util,
            "isolated_run",
            side_effect=subprocess.TimeoutExpired(cmd=["python", "-c", "SECRET_PROBE_SOURCE"], timeout=300),
        ) as run, contextlib.redirect_stderr(buffer):
            self.assertFalse(
                self.ae._coreml_static_probe_passes(
                    "Snowflake/snowflake-arctic-embed-s", "embedder"
                )
            )
        run.assert_called_once()
        self.assertIn("TimeoutExpired", buffer.getvalue())
        self.assertNotIn("SECRET_PROBE_SOURCE", buffer.getvalue())

    def test_passing_probe_stays_silent(self):
        """1v4mu AC-4: healthy hosts gain no noise."""
        message = self._probe_stderr(MagicMock(returncode=0, stdout="", stderr=""))
        self.assertEqual(message, "")

    def test_rejected_coreml_embedder_probe_precedes_parent_graph_resolution(self):
        with patch.object(
            self.ae, "_coreml_static_probe_passes", return_value=False
        ) as probe, patch.object(self.ae, "_resolve_model_files") as resolve:
            with self.assertRaisesRegex(RuntimeError, "isolated CoreML static embedder"):
                self.ae.StaticShapeEmbedder(
                    "Snowflake/snowflake-arctic-embed-s",
                    [self.ae.COREML_PROVIDER, "CPUExecutionProvider"],
                )
        probe.assert_called_once_with(
            "Snowflake/snowflake-arctic-embed-s", "embedder", cached_only=False
        )
        resolve.assert_not_called()

    def test_rejected_coreml_reranker_probe_precedes_parent_graph_resolution(self):
        with patch.object(
            self.ae, "_coreml_static_probe_passes", return_value=False
        ) as probe, patch.object(self.ae, "_resolve_model_files") as resolve:
            with self.assertRaisesRegex(RuntimeError, "isolated CoreML static reranker"):
                self.ae.StaticShapeReranker(
                    "cross-encoder/ms-marco-MiniLM-L-6-v2",
                    [self.ae.COREML_PROVIDER, "CPUExecutionProvider"],
                )
        probe.assert_called_once_with(
            "cross-encoder/ms-marco-MiniLM-L-6-v2", "reranker"
        )
        resolve.assert_not_called()

    def test_make_embedder_none_when_no_gpu_unregistered_model(self):
        # Wave 1p935: no GPU + a model with NO INT8 clean-export source → the INT8 build raises
        # FileNotFoundError inside StaticShapeEmbedder → make_embedder degrades to None (fastembed).
        def _raise(*a, **k):
            raise FileNotFoundError("no INT8 source")
        with patch.object(self.ae, "_available_gpu_providers", return_value=[]), \
             patch.object(self.ae, "StaticShapeEmbedder", side_effect=_raise):
            self.assertIsNone(self.ae.make_embedder("Some/unregistered-model", ["CPUExecutionProvider"]))
            self.assertIsNone(self.ae.make_embedder("Some/unregistered-model", []))

    def test_make_embedder_none_when_gpu_does_not_offload(self):
        # Wave 1p935: a GPU is present but this model's graph doesn't offload → fall back to
        # fastembed FULL (return None), NOT the INT8-CPU path. INT8 is only for a CPU-BOUND machine
        # (no GPU at all); using it here would split the pipeline precision (1p937) and diverge from
        # _predicted_precision_class (which reports "full" whenever a GPU exists). The CPU-INT8
        # StaticShapeEmbedder branch must NOT be constructed on a GPU machine.
        constructed_providers = []

        def _spy(model_name, providers):
            constructed_providers.append(list(providers))
            m = MagicMock()
            m.offloads_to_gpu.return_value = False  # GPU graph fragmented → doesn't offload
            return m

        with patch.object(self.ae, "_available_gpu_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.object(self.ae, "StaticShapeEmbedder", side_effect=_spy):
            got = self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", ["CoreMLExecutionProvider"])
        self.assertIsNone(got, "GPU-present-but-no-offload must fall back to fastembed full, not INT8")
        # Only the GPU attempt was constructed — never a CPU-only (INT8) construction.
        self.assertNotIn(["CPUExecutionProvider"], constructed_providers,
                         "must not build the INT8-CPU embedder on a GPU machine")

    def test_make_embedder_falls_back_to_available_gpu(self):
        # Decoupling: even when the (flaky) selection lacks a GPU, accel uses an AVAILABLE GPU so a
        # transient fastembed-probe failure (fresh cache) doesn't disable acceleration.
        with patch.object(self.ae, "_available_gpu_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.object(self.ae, "StaticShapeEmbedder") as cls:
            cls.return_value.offloads_to_gpu.return_value = True
            got = self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", ["CPUExecutionProvider"])
        self.assertIs(got, cls.return_value)
        # Constructed with the available GPU provider + CPU fallback.
        self.assertEqual(cls.call_args.args[1], ["CoreMLExecutionProvider", "CPUExecutionProvider"])

    def test_available_gpu_providers_honors_setup_selected_cpu(self):
        with patch.dict(os.environ, {
            "WAVEFOUNDRY_EMBED_PROVIDER": "auto",
            "WAVEFOUNDRY_EMBED_PROVIDER_SELECTED": "CPUExecutionProvider",
        }, clear=False), \
             patch("onnxruntime.get_available_providers", return_value=["CoreMLExecutionProvider", "CPUExecutionProvider"]):
            self.assertEqual(self.ae._available_gpu_providers(), [])

    def test_available_gpu_providers_explicit_gpu_overrides_setup_selected_cpu(self):
        with patch.dict(os.environ, {
            "WAVEFOUNDRY_EMBED_PROVIDER": "coreml",
            "WAVEFOUNDRY_EMBED_PROVIDER_SELECTED": "CPUExecutionProvider",
        }, clear=False), \
             patch("onnxruntime.get_available_providers", return_value=["CoreMLExecutionProvider", "CPUExecutionProvider"]):
            self.assertEqual(self.ae._available_gpu_providers(), ["CoreMLExecutionProvider"])

    def test_make_embedder_honors_setup_selected_cpu(self):
        with patch.object(self.ae, "StaticShapeEmbedder") as cls, \
             patch("onnxruntime.get_available_providers", return_value=["CoreMLExecutionProvider", "CPUExecutionProvider"]), \
             patch.dict(os.environ, {
                 "WAVEFOUNDRY_EMBED_PROVIDER": "auto",
                 "WAVEFOUNDRY_EMBED_PROVIDER_SELECTED": "CPUExecutionProvider",
             }, clear=False):
            got = self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", ["CPUExecutionProvider"])
        self.assertIs(got, cls.return_value)
        self.assertEqual(cls.call_args.args[1], ["CPUExecutionProvider"])

    def test_make_embedder_respects_explicit_cpu_request(self):
        # Wave 1p935: WAVEFOUNDRY_EMBED_PROVIDER=cpu disables the GPU FP16 accel path, but now
        # ENABLES the CPU-INT8 path for a registered model (no GPU → int8), rather than returning
        # None outright. The GPU StaticShapeEmbedder branch (with a GPU provider) is never built.
        with patch.dict(os.environ, {"WAVEFOUNDRY_EMBED_PROVIDER": "cpu"}), \
             patch.object(self.ae, "StaticShapeEmbedder") as cls:
            self.assertEqual(self.ae._available_gpu_providers(), [])
            got = self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", ["CPUExecutionProvider"])
        self.assertIs(got, cls.return_value)
        self.assertEqual(cls.call_args.args[1], ["CPUExecutionProvider"], "INT8-CPU build (no GPU provider)")

    # ── 1p52p: cross-encoder reranker ───────────────────────────────────────────

    def test_rerank_returns_one_logit_per_passage(self):
        # rerank pads the batch to RERANK_STATIC_BATCH internally and slices back to the real count;
        # row r's logit = r (per _FakeRerankSession), so 3 passages → [0, 1, 2].
        rr = _make_reranker(self.ae)
        scores = rr.rerank("q", ["a", "b", "c"])
        self.assertEqual(scores, [0.0, 1.0, 2.0])
        self.assertTrue(all(isinstance(s, float) for s in scores))  # raw logits, fastembed scale

    def test_rerank_batches_across_static_batch_boundary(self):
        # 1p66v: the reranker chunks by RERANK_STATIC_BATCH (decoupled from the embedder's STATIC_BATCH).
        rr = _make_reranker(self.ae)
        b = self.ae.RERANK_STATIC_BATCH
        n = b + 5  # forces 2 internal batches
        scores = rr.rerank("q", [f"p{i}" for i in range(n)])
        self.assertEqual(len(scores), n)
        self.assertEqual(scores[:3], [0.0, 1.0, 2.0])          # batch 1, rows 0..2
        self.assertEqual(scores[b:b + 3], [0.0, 1.0, 2.0])     # batch 2, rows 0..2

    def test_reranker_batch_decoupled_from_embedder(self):
        # 1p66v: the reranker has its OWN static batch, sized to the code_ask candidate ceiling,
        # independent of the embedder's index-time STATIC_BATCH.
        self.assertEqual(self.ae.RERANK_STATIC_BATCH, 40)
        self.assertEqual(self.ae.STATIC_BATCH, 32)
        self.assertNotEqual(self.ae.RERANK_STATIC_BATCH, self.ae.STATIC_BATCH)

    def test_gpu_rerank_preserves_content_order_across_batch_sizes(self):
        # This content-independent fake checks GPU batching/order, not real INT8 invariance.
        ae = self.ae

        class _ContentTok:
            def enable_truncation(self, **_): pass
            def enable_padding(self, **_): pass
            def encode_batch(self, pairs):
                out = []
                for _q, p in pairs:
                    e = _Enc(8)
                    v = int(p) if isinstance(p, str) and p.isdigit() else 0
                    e.ids = [v] * 8
                    out.append(e)
                return out

        class _ContentSess:
            def get_inputs(self):
                return [type("I", (), {"name": n}) for n in ("input_ids", "attention_mask")]
            def get_outputs(self):
                return [type("O", (), {"name": "logits"})]
            def run(self, _o, feed):
                ids = feed["input_ids"]
                b = ids.shape[0]
                return [np.asarray([[float(ids[r, 0])] for r in range(b)], dtype=np.float32)]

        rr = ae.StaticShapeReranker.__new__(ae.StaticShapeReranker)
        rr.model_name = "fake"; rr.provider = "CoreMLExecutionProvider"
        rr.session = _ContentSess()
        rr.input_names = ["input_ids", "attention_mask"]; rr.output_name = "logits"
        rr.tokenizer = _ContentTok()
        passages = [str(i) for i in range(6)]  # content-deterministic logit per passage
        results = {}
        for batch in (2, 4, 40):
            with patch.object(ae, "RERANK_STATIC_BATCH", batch):
                results[batch] = rr.rerank("q", passages)
        self.assertEqual(results[2], results[4])    # multi-chunk vs multi-chunk
        self.assertEqual(results[4], results[40])    # multi-chunk vs single-pass
        self.assertEqual(results[40], [0.0, 1.0, 2.0, 3.0, 4.0, 5.0])

    def test_cpu_rerank_isolates_passages_from_batch_dependent_scores(self):
        class ContentTokenizer:
            def encode_batch(self, pairs):
                encoded = []
                for _, passage in pairs:
                    row = _Enc(512)
                    row.ids = [int(passage) if passage else 0] * 512
                    encoded.append(row)
                return encoded

        class PeerDependentSession(_FakeRerankSession):
            def __init__(self):
                super().__init__()
                self.batches = []

            def run(self, _, feed):
                values = feed["input_ids"][:, 0].astype(np.float32)
                self.batches.append(len(values))
                # A deliberately peer-dependent model; padding also affects the mean.
                return [(values + values.mean()).reshape(-1, 1)]

        rr = _make_reranker(self.ae)
        rr.provider = "CPUExecutionProvider"
        rr.tokenizer = ContentTokenizer()
        rr.session = PeerDependentSession()
        for count in (0, 1, 39, 40, 41, 81):
            with self.subTest(count=count):
                passages = list(range(1, count + 1))
                rr.session.batches.clear()
                self.assertEqual(rr.rerank("q", iter(passages)), [2.0 * p for p in passages])
                self.assertEqual(rr.session.batches, [1] * count)
                self.assertEqual(rr.rerank("q", reversed(passages)), [2.0 * p for p in reversed(passages)])
        # The same oracle detects the known-bad batched behavior.
        rr.provider = "CoreMLExecutionProvider"
        self.assertNotEqual(rr.rerank("q", [1, 9]), [2.0, 18.0])
        self.assertEqual(rr.session.batches[-1], 40)

    def test_cpu_reranker_builds_static_singleton_and_reuses_cache(self):
        ae = self.ae
        ort = MagicMock()
        ort.InferenceSession.return_value = _FakeRerankSession()
        tokenizer = MagicMock()
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(sys.modules, {"onnxruntime": ort, "tokenizers": tokenizer}), \
             patch.object(ae, "_resolve_reranker_cpu_files", return_value=("cached/model_int8.onnx", "cached/tokenizer.json")), \
             patch.object(ae, "_ONNX_CACHE", Path(tmp)), \
             patch.object(ae, "build_static_onnx") as build:
            expected = Path(tmp) / "fake" / "rerank_cpu_int8_static_1x512.onnx"
            def publish(source, destination, **kwargs):
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(destination).write_bytes(b"completed graph")
            build.side_effect = publish
            rr = ae.StaticShapeReranker("fake", ["CPUExecutionProvider"])
            self.assertEqual(rr.batch_size, 1)
            self.assertEqual(ort.InferenceSession.call_args.args[0], str(expected))
            self.assertEqual(ort.InferenceSession.call_args.kwargs["providers"], ["CPUExecutionProvider"])
            build.assert_called_once_with("cached/model_int8.onnx", str(expected), output_is_logit=True, batch=1)
            tokenizer.Tokenizer.from_file.return_value.enable_truncation.assert_called_once_with(max_length=512)
            tokenizer.Tokenizer.from_file.return_value.enable_padding.assert_called_once_with(length=512)
            build.reset_mock()
            warm = ae.StaticShapeReranker("fake", ["CPUExecutionProvider"])
            self.assertEqual(warm.batch_size, 1)
            build.assert_not_called()
            self.assertEqual(ort.InferenceSession.call_args.args[0], str(expected))

    def test_make_reranker_cpu_int8_when_no_gpu(self):
        # No GPU → build the CPU INT8 reranker on CPUExecutionProvider (not None — CPU machines rerank).
        with patch.object(self.ae, "_available_gpu_providers", return_value=[]), \
             patch.object(self.ae, "StaticShapeReranker") as cls, \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            got = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", [])
        self.assertIs(got, cls.return_value)
        self.assertEqual(cls.call_args.args[1], ["CPUExecutionProvider"])  # CPU INT8 path

    def test_make_reranker_falls_back_to_available_gpu(self):
        # GPU available → build the FP16 GPU reranker (gpu provider + CPU fallback in the provider list).
        with patch.object(self.ae, "_available_gpu_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.object(self.ae, "StaticShapeReranker") as cls, \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            cls.return_value.offloads_to_gpu.return_value = True
            got = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", [])
        self.assertIs(got, cls.return_value)
        self.assertEqual(cls.call_args.args[1], ["CoreMLExecutionProvider", "CPUExecutionProvider"])

    def test_make_reranker_gpu_fragmented_falls_back_to_cpu(self):
        # A GPU graph that doesn't actually offload (offloads_to_gpu False) → fall through to CPU INT8.
        gpu_inst = MagicMock(); gpu_inst.offloads_to_gpu.return_value = False
        cpu_inst = MagicMock()
        with patch.object(self.ae, "_available_gpu_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.object(self.ae, "StaticShapeReranker", side_effect=[gpu_inst, cpu_inst]), \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            got = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", [])
        self.assertIs(got, cpu_inst)  # the CPU reranker, not the fragmented GPU one

    def test_make_reranker_disabled_returns_none(self):
        # WAVEFOUNDRY_DISABLE_RERANKER turns reranking off entirely (tests / opt-out), GPU or not.
        with patch.object(self.ae, "_available_gpu_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_RERANKER": "1"}):
            self.assertIsNone(self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", []))

    def test_make_reranker_cpu_list_with_available_gpu_uses_gpu(self):
        # Wave 1p937 (corrected): a CPU-only provider list on a machine WITH an available GPU builds
        # the GPU reranker — because make_reranker mirrors make_embedder's `[list∩GPU] or
        # _available_gpu_providers()` resolution. This is the whole point: `_onnx_providers()` can be
        # CPU-only on a GPU box (conservative embedding probe), and make_embedder overrides that with
        # the available GPU, so the reranker MUST too or the pipeline splits (embedder GPU, reranker
        # CPU). Found by AC-4 hardware validation: honoring the CPU-only list literally caused exactly
        # that split.
        with patch.object(self.ae, "_available_gpu_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.object(self.ae, "StaticShapeReranker") as cls, \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            cls.return_value.offloads_to_gpu.return_value = True
            got = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", ["CPUExecutionProvider"])
        self.assertIs(got, cls.return_value)
        # CPU-only list + available GPU → GPU build (GPU provider + CPU fallback), NOT CPU-only INT8.
        self.assertEqual(cls.call_args.args[1], ["CoreMLExecutionProvider", "CPUExecutionProvider"])

    def test_make_reranker_honors_setup_selected_cpu(self):
        with patch.object(self.ae, "StaticShapeReranker") as cls, \
             patch("onnxruntime.get_available_providers", return_value=["CoreMLExecutionProvider", "CPUExecutionProvider"]), \
             patch.dict(os.environ, {
                 "WAVEFOUNDRY_EMBED_PROVIDER": "auto",
                 "WAVEFOUNDRY_EMBED_PROVIDER_SELECTED": "CPUExecutionProvider",
             }, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            got = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", ["CPUExecutionProvider"])
        self.assertIs(got, cls.return_value)
        self.assertEqual(cls.call_args.args[1], ["CPUExecutionProvider"])

    def test_make_reranker_honors_explicit_gpu_list(self):
        # Wave 1p937: an explicit GPU list builds the FP16 GPU reranker (gpu + CPU fallback).
        with patch.object(self.ae, "_available_gpu_providers", return_value=[]), \
             patch.object(self.ae, "StaticShapeReranker") as cls, \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            cls.return_value.offloads_to_gpu.return_value = True
            got = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", ["CoreMLExecutionProvider"])
        self.assertIs(got, cls.return_value)
        self.assertEqual(cls.call_args.args[1], ["CoreMLExecutionProvider", "CPUExecutionProvider"])

    def test_make_reranker_cpu_only_when_no_gpu_available(self):
        # Wave 1p937: the ONLY way to a CPU-INT8 reranker is no available GPU (a real CPU-bound
        # machine, or WAVEFOUNDRY_EMBED_PROVIDER=cpu which zeroes _available_gpu_providers) — then
        # BOTH embedder and reranker go CPU-INT8 together (consistent).
        with patch.object(self.ae, "_available_gpu_providers", return_value=[]), \
             patch.object(self.ae, "StaticShapeReranker") as cls, \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            got = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", ["CPUExecutionProvider"])
        self.assertIs(got, cls.return_value)
        self.assertEqual(cls.call_args.args[1], ["CPUExecutionProvider"], "no available GPU → CPU INT8")

    def test_embedder_and_reranker_share_classification_cpu(self):
        # Wave 1p937 AC-1: one provider list drives both — a CPU-only classification resolves BOTH
        # the embedder and the reranker to the INT8/CPU path (no split pipeline).
        providers = ["CPUExecutionProvider"]
        with patch.object(self.ae, "_available_gpu_providers", return_value=[]), \
             patch.object(self.ae, "StaticShapeEmbedder") as emb_cls, \
             patch.object(self.ae, "StaticShapeReranker") as rr_cls, \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", providers)
            self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", providers)
        # Both constructed for CPU-only (INT8), no GPU provider in either construction.
        self.assertEqual(emb_cls.call_args.args[1], ["CPUExecutionProvider"])
        self.assertEqual(rr_cls.call_args.args[1], ["CPUExecutionProvider"])

    def test_embedder_and_reranker_share_classification_gpu(self):
        # Wave 1p937 AC-1 (mirror): a GPU classification resolves BOTH to the FP16/GPU path.
        providers = ["CoreMLExecutionProvider"]
        with patch.object(self.ae, "StaticShapeEmbedder") as emb_cls, \
             patch.object(self.ae, "StaticShapeReranker") as rr_cls, \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WAVEFOUNDRY_DISABLE_RERANKER", None)
            emb_cls.return_value.offloads_to_gpu.return_value = True
            rr_cls.return_value.offloads_to_gpu.return_value = True
            emb = self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", providers)
            rr = self.ae.make_reranker("cross-encoder/ms-marco-MiniLM-L-6-v2", providers)
        self.assertIs(emb, emb_cls.return_value)
        self.assertIs(rr, rr_cls.return_value)
        # Both constructed with the GPU provider + CPU fallback (FP16/GPU path).
        self.assertEqual(emb_cls.call_args.args[1], ["CoreMLExecutionProvider", "CPUExecutionProvider"])
        self.assertEqual(rr_cls.call_args.args[1], ["CoreMLExecutionProvider", "CPUExecutionProvider"])

    def test_reranker_static_pin_keeps_logit_output_dim(self):
        # build_static_onnx(output_is_logit=True) pins input dims [B,S] but the [B,1] logit output's
        # dim1 must stay 1 (pinning it to S would corrupt the score). Build a tiny ONNX and check.
        try:
            import onnx
            from onnx import helper, TensorProto
        except ImportError:
            self.skipTest("onnx unavailable")
        import tempfile
        x = helper.make_tensor_value_info("input_ids", TensorProto.INT64, ["batch", "seq"])
        y = helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["batch", 1])
        node = helper.make_node("Identity", ["input_ids"], ["logits_pre"])
        cast = helper.make_node("Cast", ["logits_pre"], ["logits"], to=TensorProto.FLOAT)
        graph = helper.make_graph([node, cast], "g", [x], [y])
        m = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "src.onnx"); out = os.path.join(d, "out.onnx")
            onnx.save(m, src)
            self.ae.build_static_onnx(src, out, output_is_logit=True)
            pinned = onnx.load(out)
            in_dims = pinned.graph.input[0].type.tensor_type.shape.dim
            out_dims = pinned.graph.output[0].type.tensor_type.shape.dim
            self.assertEqual(in_dims[0].dim_value, self.ae.STATIC_BATCH)   # batch pinned
            self.assertEqual(in_dims[1].dim_value, self.ae.STATIC_SEQ)     # seq pinned
            self.assertEqual(out_dims[0].dim_value, self.ae.STATIC_BATCH)  # logit batch pinned
            self.assertEqual(out_dims[1].dim_value, 1)                     # logit dim1 LEFT at 1

    def test_reranker_fp16_matches_fp32_when_available(self):
        """AC-1 precision + supply-chain integrity for the ACTIVE reranker (RERANKER_MODEL): its GPU
        FP16 export's raw logits match the SAME model's FP32 export within 0.05 across ≥3 queries — so
        the FP16 export didn't corrupt scores and the confidence bands stay valid. GPU+models-gated
        (operator machine); a tampered/divergent FP16 export would fail. Skipped in CI (no GPU).

        Uses the REAL home cache (the isolated probe child imports accel_embedder
        afresh), so run it under the wavefoundry tool venv: another onnxruntime
        version would key and prune the operator's CoreML compiles (wave 1zf1w)."""
        if not self.ae._available_gpu_providers():
            self.skipTest("no GPU provider")
        # Active reranker logical name → its clean FP16 source.
        import importlib.util
        spec = importlib.util.spec_from_file_location("indexer_for_rr", SCRIPTS / "indexer.py")
        idxmod = importlib.util.module_from_spec(spec); spec.loader.exec_module(idxmod)
        model_name = idxmod.RERANKER_MODEL
        src = self.ae.CLEAN_ONNX_SOURCES.get(model_name)
        if src is None:
            self.skipTest(f"no clean source for {model_name}")
        repo = src[0]
        rr = self.ae.make_reranker(model_name, [])
        if rr is None:
            self.skipTest("GPU reranker unavailable (model not cached?)")
        if rr.provider == "CPUExecutionProvider":
            self.skipTest("GPU probe fell back to CPU INT8; FP16 comparison unavailable")
        # FP32 reference: the SAME repo's onnx/model.onnx on CPU.
        try:
            from huggingface_hub import hf_hub_download
            from tokenizers import Tokenizer
            import onnx, onnxruntime as ort
            fp32_src = hf_hub_download(repo, "onnx/model.onnx", cache_dir=str(self.ae._CLEAN_ONNX_CACHE))
            tok = Tokenizer.from_file(hf_hub_download(repo, "tokenizer.json", cache_dir=str(self.ae._CLEAN_ONNX_CACHE)))
        except Exception as exc:
            self.skipTest(f"FP32 reference unavailable: {exc}")
        B, S = self.ae.STATIC_BATCH, self.ae.STATIC_SEQ
        m = onnx.load(fp32_src)
        for vi in m.graph.input:
            d = vi.type.tensor_type.shape.dim
            if len(d) >= 1: d[0].dim_value = B; d[0].ClearField("dim_param")
            if len(d) >= 2: d[1].dim_value = S; d[1].ClearField("dim_param")
        d0 = m.graph.output[0].type.tensor_type.shape.dim
        if len(d0) >= 1: d0[0].dim_value = B; d0[0].ClearField("dim_param")
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "fp32_static.onnx"); onnx.save(m, p)
            sess = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
            inn = [i.name for i in sess.get_inputs()]; outn = sess.get_outputs()[0].name
            tok.enable_truncation(max_length=S); tok.enable_padding(length=S)

            def fp32_rerank(q, passages):
                pairs = [(q, x) for x in passages] + [(q, "")] * (B - len(passages))
                enc = tok.encode_batch(pairs)
                feat = {"input_ids": np.array([e.ids for e in enc], np.int64),
                        "attention_mask": np.array([e.attention_mask for e in enc], np.int64),
                        "token_type_ids": np.array([e.type_ids for e in enc], np.int64)}
                out = sess.run([outn], {n: feat[n] for n in inn})[0]
                return np.asarray(out).reshape(B, -1)[:len(passages), 0]

            queries = ["wave lifecycle stage gate", "embedding model cache", "how does reranking work"]
            passages = ["The stage gate blocks edits until prepared.", "Models are cached offline.",
                        "Reranking scores query-document pairs.", "Unrelated text about the weather today."]
            for q in queries:
                fp16 = np.array(rr.rerank(q, passages))
                fp32 = fp32_rerank(q, passages)
                self.assertLess(float(np.max(np.abs(fp16 - fp32))), 0.05, f"score drift on {q!r}")

    def test_make_embedder_none_when_onnx_missing(self):
        # Without `onnx`, the static-shape pin can't run → fall back to fastembed.
        real_import = __import__

        def _no_onnx(name, *a, **k):
            if name == "onnx":
                raise ImportError("no onnx")
            return real_import(name, *a, **k)

        with patch("builtins.__import__", side_effect=_no_onnx):
            self.assertIsNone(
                self.ae.make_embedder("Snowflake/snowflake-arctic-embed-s", ["CoreMLExecutionProvider"])
            )

    def test_embed_uses_cls_pooling_normalized(self):
        H = 4
        hidden = np.zeros((self.ae.STATIC_BATCH, self.ae.STATIC_SEQ, H), dtype=np.float32)
        # CLS token (pos 0) of row r = (r+1) * e_{r mod H}; pos>0 set differently to prove CLS-only.
        for r in range(self.ae.STATIC_BATCH):
            hidden[r, 0, r % H] = float(r + 1)
            hidden[r, 1, :] = 99.0  # non-CLS positions must be ignored
        emb = _make_embedder(self.ae, hidden)

        out = list(emb.embed(["a", "b", "c"]))
        self.assertEqual(len(out), 3, "one vector per input text (batch padded to 32, sliced to 3)")
        for r, vec in enumerate(out):
            self.assertEqual(vec.shape, (H,))
            self.assertAlmostEqual(float(np.linalg.norm(vec)), 1.0, places=5)  # L2-normalized
            expected = np.zeros(H, dtype=np.float32); expected[r % H] = 1.0  # CLS direction, normalized
            np.testing.assert_allclose(vec, expected, atol=1e-5)

    def test_embed_batches_across_static_batch_boundary(self):
        H = 4
        hidden = np.zeros((self.ae.STATIC_BATCH, self.ae.STATIC_SEQ, H), dtype=np.float32)
        hidden[:, 0, 0] = 1.0  # every row's CLS points at e_0
        emb = _make_embedder(self.ae, hidden)
        n = self.ae.STATIC_BATCH + 5  # forces 2 internal batches
        out = list(emb.embed([f"t{i}" for i in range(n)]))
        self.assertEqual(len(out), n)
        for vec in out:
            np.testing.assert_allclose(vec, np.array([1, 0, 0, 0], dtype=np.float32), atol=1e-5)

    def test_resolve_prefers_clean_onnx_when_registered(self):
        # A CoreML-hostile model resolves to its clean export (download), not the fastembed graph.
        fake_hub = type(sys)("huggingface_hub")
        fake_hub.hf_hub_download = lambda repo, fn, **k: f"/cache/{repo.replace('/', '_')}/{fn}"
        with patch.dict(self.ae.CLEAN_ONNX_SOURCES,
                        {"Snowflake/snowflake-arctic-embed-s": ("Repo/clean", "onnx/m.onnx", "tokenizer.json")},
                        clear=False), \
             patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            got = self.ae._resolve_model_files("Snowflake/snowflake-arctic-embed-s")
        self.assertEqual(got, (os.path.realpath("/cache/Repo_clean/onnx/m.onnx"),
                               "/cache/Repo_clean/tokenizer.json"))

    def test_resolve_clean_none_when_download_fails(self):
        # Offline + not cached → clean source unavailable → caller falls back to the resident path.
        fake_hub = type(sys)("huggingface_hub")
        def _fail(*a, **k): raise OSError("offline")
        fake_hub.hf_hub_download = _fail
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            self.assertIsNone(self.ae._resolve_clean_onnx("Snowflake/snowflake-arctic-embed-s"))

    def test_resolve_clean_logs_before_degrading_on_failure(self):
        # Wave 1p939 (delivery-phase fix): a persisting failure (e.g. CERTIFICATE_VERIFY_FAILED)
        # must be operator-visible before the silent fallback to the resident model path — not a
        # silent swallow that reads as an unrelated GPU/accel failure.
        fake_hub = type(sys)("huggingface_hub")
        def _fail(*a, **k): raise OSError("certificate verify failed: unable to get local issuer certificate")
        fake_hub.hf_hub_download = _fail
        buf = io.StringIO()
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}), patch("sys.stderr", buf):
            self.assertIsNone(self.ae._resolve_clean_onnx("Snowflake/snowflake-arctic-embed-s"))
        self.assertIn("Snowflake/snowflake-arctic-embed-s", buf.getvalue())
        self.assertIn("falling back", buf.getvalue())

    def test_resolve_reranker_cpu_files_logs_before_degrading_on_failure(self):
        # Wave 1p939 (delivery-phase fix): same logging contract as _resolve_clean_onnx, for the
        # reranker's CPU INT8 export resolution.
        fake_hub = type(sys)("huggingface_hub")
        def _fail(*a, **k): raise OSError("certificate verify failed: unable to get local issuer certificate")
        fake_hub.hf_hub_download = _fail
        buf = io.StringIO()
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}), patch("sys.stderr", buf):
            self.assertIsNone(self.ae._resolve_reranker_cpu_files("Snowflake/snowflake-arctic-embed-s"))
        self.assertIn("Snowflake/snowflake-arctic-embed-s", buf.getvalue())
        self.assertIn("falling back", buf.getvalue())

    def test_resolve_embedder_cpu_files_returns_int8_and_tokenizer(self):
        # Wave 1p935: _resolve_embedder_cpu_files resolves the model's INT8 export + tokenizer from
        # its CLEAN_ONNX_SOURCES repo (EMBEDDER_CPU_ONNX_FILE = onnx/model_int8.onnx).
        fetched = []
        fake_hub = type(sys)("huggingface_hub")
        def _dl(repo, filename, **k):
            fetched.append(filename)
            return f"/cache/{repo.replace('/', '_')}/{filename}"
        fake_hub.hf_hub_download = _dl
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            got = self.ae._resolve_embedder_cpu_files("Snowflake/snowflake-arctic-embed-s")
        self.assertIsNotNone(got)
        onnx_path, tok_path = got
        self.assertTrue(onnx_path.endswith("onnx/model_int8.onnx"))
        self.assertTrue(tok_path.endswith("tokenizer.json"))
        self.assertIn(self.ae.EMBEDDER_CPU_ONNX_FILE, fetched)

    def test_resolve_embedder_cpu_files_none_for_unregistered_model(self):
        # A model with no CLEAN_ONNX_SOURCES entry has no INT8 source → None (caller → fastembed).
        self.assertIsNone(self.ae._resolve_embedder_cpu_files("Some/unregistered-model-xyz"))

    def test_resolve_embedder_cpu_files_logs_before_degrading_on_failure(self):
        # Wave 1p935/1p939: a persisting fetch failure logs before degrading (operator-visible).
        fake_hub = type(sys)("huggingface_hub")
        def _fail(*a, **k): raise OSError("offline")
        fake_hub.hf_hub_download = _fail
        buf = io.StringIO()
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}), patch("sys.stderr", buf):
            self.assertIsNone(self.ae._resolve_embedder_cpu_files("Snowflake/snowflake-arctic-embed-s"))
        self.assertIn("Snowflake/snowflake-arctic-embed-s", buf.getvalue())
        self.assertIn("falling back", buf.getvalue())

    def test_resolve_clean_none_for_unregistered_model(self):
        # Wave 1p935: arctic is now IN CLEAN_ONNX_SOURCES (its own export is clean), so use a model
        # name that genuinely has no clean-export entry to exercise the None-for-unregistered path.
        self.assertIsNone(self.ae._resolve_clean_onnx("Some/unregistered-model-xyz"))

    def test_resolve_downloads_resident_model_on_cold_cache(self):
        # Regression: a model with no clean export (arctic) whose fastembed cache is COLD must
        # trigger a download then resolve — NOT return None (which silently drops docs to CPU
        # when a launcher like the dashboard spawns indexer.py without prewarm).
        with tempfile.TemporaryDirectory() as d:
            snap = Path(d) / "snapshots" / "abc"
            (snap / "onnx").mkdir(parents=True)
            (snap / "onnx" / "model.onnx").write_text("")
            (snap / "tokenizer.json").write_text("")
            calls = {"n": 0}
            def fake_repo(_name):
                calls["n"] += 1
                return None if calls["n"] == 1 else Path(d)  # cold first, warm after fetch
            with patch.object(self.ae, "_resolve_clean_onnx", return_value=None), \
                 patch.object(self.ae, "_model_repo_dir", side_effect=fake_repo), \
                 patch.object(self.ae, "_ensure_fastembed_model_cached") as ensure:
                got = self.ae._resolve_model_files("Snowflake/snowflake-arctic-embed-s")
            ensure.assert_called_once()  # the cold-cache fetch ran
            self.assertIsNotNone(got)
            self.assertTrue(got[0].endswith("model.onnx"))
            self.assertTrue(got[1].endswith("tokenizer.json"))

    def test_resolve_none_when_resident_unavailable_after_fetch(self):
        # Still missing after the fetch attempt → None (caller falls back to fastembed); no loop.
        with patch.object(self.ae, "_resolve_clean_onnx", return_value=None), \
             patch.object(self.ae, "_model_repo_dir", return_value=None), \
             patch.object(self.ae, "_ensure_fastembed_model_cached") as ensure:
            self.assertIsNone(self.ae._resolve_model_files("Some/unknown-model"))
        ensure.assert_called_once()

    def test_offloads_to_gpu_threshold(self):
        # cpu/wall below threshold → GPU; at/above → CPU-bound (reject).
        hidden = np.zeros((self.ae.STATIC_BATCH, self.ae.STATIC_SEQ, 4), dtype=np.float32)
        hidden[:, 0, 0] = 1.0
        emb = _make_embedder(self.ae, hidden)
        with patch("time.time", side_effect=[0.0, 1.0]), patch("time.process_time", side_effect=[0.0, 0.05]):
            self.assertTrue(emb.offloads_to_gpu())   # cpu/wall = 0.05 → GPU
        with patch("time.time", side_effect=[0.0, 1.0]), patch("time.process_time", side_effect=[0.0, 4.0]):
            self.assertFalse(emb.offloads_to_gpu())  # cpu/wall = 4.0 → CPU-bound


class IndexerAccelDispatchTests(unittest.TestCase):
    """The indexer prefers the accel embedder when make_embedder returns one, else fastembed."""

    def setUp(self):
        spec = importlib.util.spec_from_file_location("indexer", SCRIPTS / "indexer.py")
        self.idx = importlib.util.module_from_spec(spec)
        sys.modules["indexer"] = self.idx
        spec.loader.exec_module(self.idx)
        self.idx._EMBEDDER_CACHE.clear()

    def test_uses_accel_when_available(self):
        sentinel = object()
        with patch.object(self.idx, "_onnx_providers", return_value=["CoreMLExecutionProvider", "CPUExecutionProvider"]), \
             patch.object(self.idx.accel_embedder, "make_embedder", return_value=sentinel):
            got = self.idx._get_embedder("Snowflake/snowflake-arctic-embed-s")
        self.assertIs(got, sentinel)

    def test_falls_back_to_fastembed_when_accel_none(self):
        fake_te = object()
        fake_fastembed = type(sys)("fastembed")
        fake_fastembed.TextEmbedding = lambda **kw: fake_te
        with patch.object(self.idx, "_onnx_providers", return_value=["CPUExecutionProvider"]), \
             patch.object(self.idx.accel_embedder, "make_embedder", return_value=None), \
             patch.dict(sys.modules, {"fastembed": fake_fastembed}):
            got = self.idx._get_embedder("Snowflake/snowflake-arctic-embed-s")
        self.assertIs(got, fake_te)

    def test_failed_coreml_static_probe_forces_fastembed_cpu_provider(self):
        seen: list[list[str]] = []

        class FakeTE:
            def __init__(self, model_name, providers, local_files_only=False):
                seen.append(list(providers))

        fake_fastembed = type(sys)("fastembed")
        fake_fastembed.TextEmbedding = FakeTE
        model = "Snowflake/snowflake-arctic-embed-s"
        self.idx.accel_embedder._coreml_static_probe_cache[("embedder", model)] = False
        with patch.object(
            self.idx,
            "_onnx_providers",
            return_value=["CoreMLExecutionProvider", "CPUExecutionProvider"],
        ), patch.object(
            self.idx.accel_embedder, "_available_gpu_providers", return_value=[]
        ), patch.object(
            self.idx.accel_embedder, "make_embedder", return_value=None
        ), patch.dict(
            sys.modules, {"fastembed": fake_fastembed}
        ):
            self.idx._get_embedder(model)
        self.assertEqual(seen, [["CPUExecutionProvider"]])

    def test_falls_back_to_fastembed_cache_miss_applies_ca_bundle(self):
        # Wave 1p939 (delivery-phase fix): the no-GPU fallback path (accel_embedder.make_embedder
        # returns None) was a fourth, previously-unfixed raw model-download call site. Exercise the
        # REAL call graph (_get_embedder -> _text_embedding_cached_first), not the inner constructor
        # in isolation, so a future regression there is actually caught.
        calls = []

        def fake_te(model_name, providers=None, local_files_only=False):
            calls.append(local_files_only)
            if local_files_only:
                raise RuntimeError("not cached")
            return "online-embedder"

        fake_fastembed = type(sys)("fastembed")
        fake_fastembed.TextEmbedding = fake_te
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = lambda attempt, model_name: attempt()
        with patch.object(self.idx, "_onnx_providers", return_value=["CPUExecutionProvider"]), \
             patch.object(self.idx.accel_embedder, "make_embedder", return_value=None), \
             patch.dict(sys.modules, {"fastembed": fake_fastembed, "setup_index": fake_setup_index}):
            got = self.idx._get_embedder("Snowflake/snowflake-arctic-embed-s")
        self.assertEqual(got, "online-embedder")
        self.assertEqual(calls, [True, False], "cached-first then online download")
        fake_setup_index.ensure_ca_bundle_applied.assert_called_once()
        fake_setup_index.retry_with_ca_bundle_ladder.assert_called_once()

    def test_falls_back_to_fastembed_cert_failure_routes_through_diagnostic(self):
        # Wave 1p939 (delivery-phase fix): a persisting CERTIFICATE_VERIFY_FAILED at this call site
        # must reach the operator-facing diagnostic, not a bare traceback (AC-4 parity).
        cert_exc = Exception("certificate verify failed: unable to get local issuer certificate")

        def fake_te(model_name, providers=None, local_files_only=False):
            if local_files_only:
                raise RuntimeError("not cached")
            raise cert_exc

        fake_fastembed = type(sys)("fastembed")
        fake_fastembed.TextEmbedding = fake_te
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.raise_with_ca_bundle_diagnostic.side_effect = lambda model, exc: (_ for _ in ()).throw(exc)

        def fake_retry(attempt, model_name):
            try:
                return attempt()
            except Exception as exc:
                return fake_setup_index.raise_with_ca_bundle_diagnostic(model_name, exc)

        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = fake_retry
        with patch.object(self.idx, "_onnx_providers", return_value=["CPUExecutionProvider"]), \
             patch.object(self.idx.accel_embedder, "make_embedder", return_value=None), \
             patch.dict(sys.modules, {"fastembed": fake_fastembed, "setup_index": fake_setup_index}):
            with self.assertRaises(Exception):
                self.idx._get_embedder("Snowflake/snowflake-arctic-embed-s")
        fake_setup_index.ensure_ca_bundle_applied.assert_called_once()
        fake_setup_index.raise_with_ca_bundle_diagnostic.assert_called_once_with(
            "Snowflake/snowflake-arctic-embed-s", cert_exc
        )

    def test_falls_back_to_fastembed_no_ca_call_when_cached(self):
        # AC-3 parity at the new call site: a cache hit never reaches the CA-bundle call at all.
        fake_te = object()
        fake_fastembed = type(sys)("fastembed")
        fake_fastembed.TextEmbedding = lambda **kw: fake_te
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        with patch.object(self.idx, "_onnx_providers", return_value=["CPUExecutionProvider"]), \
             patch.object(self.idx.accel_embedder, "make_embedder", return_value=None), \
             patch.dict(sys.modules, {"fastembed": fake_fastembed, "setup_index": fake_setup_index}):
            got = self.idx._get_embedder("Snowflake/snowflake-arctic-embed-s")
        self.assertIs(got, fake_te)
        fake_setup_index.ensure_ca_bundle_applied.assert_not_called()
        fake_setup_index.retry_with_ca_bundle_ladder.assert_not_called()


class HfDownloadCachedFirstTests(unittest.TestCase):
    """Wave 1p5cx: clean-ONNX / reranker resolution must hit the local cache first (no Hub
    round-trip / no unauthenticated-request warning on a warm cache), downloading only on a miss."""

    def setUp(self):
        self.accel = load_accel()

    def test_cached_first_no_network_when_present(self):
        calls = []

        def fake_dl(repo, filename, cache_dir=None, local_files_only=False):
            calls.append(local_files_only)
            return f"/cache/{filename}"

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_dl)
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            path = self.accel._hf_download_cached_first("repo", "model.onnx", "/cache")
        self.assertEqual(path, "/cache/model.onnx")
        self.assertEqual(calls, [True], "cached load only; no online attempt")

    def test_cached_first_falls_back_to_download_on_miss(self):
        calls = []

        def fake_dl(repo, filename, cache_dir=None, local_files_only=False):
            calls.append(local_files_only)
            if local_files_only:
                raise RuntimeError("LocalEntryNotFound")
            return f"/downloaded/{filename}"

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_dl)
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = lambda attempt, model_name: attempt()
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub, "setup_index": fake_setup_index}):
            with contextlib.redirect_stderr(io.StringIO()):
                path = self.accel._hf_download_cached_first("repo", "model.onnx", "/cache")
        self.assertEqual(path, "/downloaded/model.onnx")
        self.assertEqual(calls, [True, False], "cached-first then online download")
        fake_setup_index.ensure_ca_bundle_applied.assert_called_once()
        fake_setup_index.retry_with_ca_bundle_ladder.assert_called_once()

    def test_cached_first_online_branch_is_pinned_for_managed_repos(self):
        # Wave 1vglb (1vgla): a cache miss on a MANAGED repo downloads the canonical
        # model-set revision, never an unpinned Hub head (the drift that made model
        # set 2 unrebuildable). Unmanaged repos keep the default revision.
        seen = {}

        def fake_dl(repo, filename, cache_dir=None, local_files_only=False, **kw):
            if local_files_only:
                raise RuntimeError("LocalEntryNotFound")
            seen[repo] = kw.get("revision")
            return f"/downloaded/{filename}"

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_dl)
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = lambda attempt, model_name: attempt()
        # F-1vglb-01: the SAME upstream is pinned at different revisions per target cache
        # (fastembed listed first, as in the real manifest); the clean-ONNX helper must pin
        # the onnx-src component, never the first upstream match.
        fake_manifest = {"components": [
            {"upstream": "Snowflake/snowflake-arctic-embed-s", "target": "fastembed", "revision": "e596f507467533e48a2e17c007f0e1dacc837b33"},
            {"upstream": "Snowflake/snowflake-arctic-embed-s", "target": "onnx-src", "revision": "d3c1d2d433dd0fdc8e9ca01331a5f225639e798f"},
        ]}
        fake_bundle = MagicMock()
        fake_bundle.load_canonical_verification_manifest.return_value = fake_manifest
        with tempfile.TemporaryDirectory() as cache:
            with patch.dict(sys.modules, {"huggingface_hub": fake_hub, "setup_index": fake_setup_index, "model_bundle": fake_bundle}):
                with contextlib.redirect_stderr(io.StringIO()) as err:
                    self.accel._hf_download_cached_first("Snowflake/snowflake-arctic-embed-s", "onnx/model_fp16.onnx", cache)
                    self.accel._hf_download_cached_first("some/unmanaged-repo", "x.onnx", cache)
        self.assertEqual(seen["Snowflake/snowflake-arctic-embed-s"], "d3c1d2d433dd0fdc8e9ca01331a5f225639e798f")
        self.assertIsNone(seen["some/unmanaged-repo"])
        # the miss is operator-visible, naming the pin
        self.assertIn("pinned revision d3c1d2d433dd", err.getvalue())
        self.assertIn("no model-set pin", err.getvalue())

    def test_canonical_revision_resolves_by_upstream_and_target_against_the_real_manifest(self):
        # F-1vglb-01, against the CHECKED-IN manifest (no fake): the arctic upstream is shared
        # by two components; each target cache gets its own pin, unknown targets get None.
        sys.path.insert(0, str(SCRIPTS))
        try:
            import model_bundle
            manifest = model_bundle.load_canonical_verification_manifest()
        finally:
            sys.path.remove(str(SCRIPTS))
        by_key = {(c["upstream"], c["target"]): c["revision"] for c in manifest["components"]}
        arctic = "Snowflake/snowflake-arctic-embed-s"
        self.assertNotEqual(by_key[(arctic, "fastembed")], by_key[(arctic, "onnx-src")],
                            "fixture premise: the shared upstream is pinned differently per target")
        self.assertEqual(self.accel._canonical_revision_for(arctic, "onnx-src"), by_key[(arctic, "onnx-src")])
        self.assertEqual(self.accel._canonical_revision_for(arctic, "fastembed"), by_key[(arctic, "fastembed")])
        self.assertEqual(self.accel._canonical_revision_for(arctic, "onnx-src"), "d3c1d2d433dd0fdc8e9ca01331a5f225639e798f")
        self.assertIsNone(self.accel._canonical_revision_for(arctic, "no-such-target"))
        self.assertIsNone(self.accel._canonical_revision_for("some/unmanaged-repo", "onnx-src"))
        self.assertEqual(self.accel._CLEAN_ONNX_TARGET, "onnx-src")

    def test_pinned_download_writes_refs_main_once_and_leaves_existing_refs_alone(self):
        # F-1vglb-02: a commit-hash download leaves no refs/main (huggingface_hub writes refs only
        # for symbolic revisions), so the helper writes the normalized 40-byte ref itself, once.
        pin = "d3c1d2d433dd0fdc8e9ca01331a5f225639e798f"
        repo = "Snowflake/snowflake-arctic-embed-s"

        def fake_dl(repo_id, filename, cache_dir=None, local_files_only=False, **kw):
            if local_files_only:
                raise RuntimeError("LocalEntryNotFound")
            snap = Path(cache_dir) / f"models--{repo_id.replace('/', '--')}" / "snapshots" / (kw.get("revision") or "deadbeef") / filename
            snap.parent.mkdir(parents=True, exist_ok=True)
            snap.write_bytes(b"weights")
            return str(snap)

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_dl)
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = lambda attempt, model_name: attempt()
        fake_bundle = MagicMock()
        fake_bundle.load_canonical_verification_manifest.return_value = {"components": [
            {"upstream": repo, "target": "onnx-src", "revision": pin},
        ]}
        with tempfile.TemporaryDirectory() as cache:
            ref = Path(cache) / "models--Snowflake--snowflake-arctic-embed-s" / "refs" / "main"
            with patch.dict(sys.modules, {"huggingface_hub": fake_hub, "setup_index": fake_setup_index, "model_bundle": fake_bundle}):
                with contextlib.redirect_stderr(io.StringIO()):
                    self.accel._hf_download_cached_first(repo, "onnx/model_fp16.onnx", cache)
                    self.assertTrue(ref.is_file(), "pinned download must leave a resolvable main")
                    self.assertEqual(ref.read_bytes(), pin.encode(), "40-byte form, no trailing newline")
                    # an existing ref is never repointed
                    ref.write_bytes(b"0" * 40)
                    self.accel._hf_download_cached_first(repo, "tokenizer.json", cache)
                    self.assertEqual(ref.read_bytes(), b"0" * 40)
                    # F-1vglb-03: a legacy ref that names the pin with a trailing newline IS normalized
                    ref.write_bytes(pin.encode() + b"\n")
                    self.accel._hf_download_cached_first(repo, "onnx/model_int8.onnx", cache)
                    self.assertEqual(ref.read_bytes(), pin.encode())
                    # unmanaged repos get no ref written
                    self.accel._hf_download_cached_first("some/unmanaged-repo", "x.onnx", cache)
            self.assertFalse((Path(cache) / "models--some--unmanaged-repo" / "refs").exists())

    def test_cached_first_applies_ca_bundle_on_cert_verify_failure(self):
        # Wave 1p939 AC-1: a host-agent CA var present + a cert-verify failure on the online attempt
        # → ensure_ca_bundle_applied() runs before the (single) online attempt, and a persisting
        # failure is routed through the reactive ladder (retry_with_ca_bundle_ladder, tested in full
        # in test_setup_index.py) to the operator-facing diagnostic.
        cert_exc = Exception("certificate verify failed: unable to get local issuer certificate")
        calls = []

        def fake_dl(repo, filename, cache_dir=None, local_files_only=False):
            calls.append(local_files_only)
            if local_files_only:
                raise RuntimeError("LocalEntryNotFound")
            raise cert_exc

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_dl)
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.raise_with_ca_bundle_diagnostic.side_effect = lambda model, exc: (_ for _ in ()).throw(exc)

        def fake_retry(attempt, model_name):
            try:
                return attempt()
            except Exception as exc:
                return fake_setup_index.raise_with_ca_bundle_diagnostic(model_name, exc)

        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = fake_retry
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub, "setup_index": fake_setup_index}):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(Exception):
                self.accel._hf_download_cached_first("repo", "model.onnx", "/cache")
        fake_setup_index.ensure_ca_bundle_applied.assert_called_once()
        fake_setup_index.retry_with_ca_bundle_ladder.assert_called_once()
        fake_setup_index.raise_with_ca_bundle_diagnostic.assert_called_once_with("repo", cert_exc)

    def test_cached_first_no_ca_call_when_already_cached(self):
        # Wave 1p939 AC-3: a cache hit never reaches the CA-bundle call at all.
        fake_hub = types.SimpleNamespace(hf_hub_download=lambda *a, **k: "/cache/model.onnx")
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub, "setup_index": fake_setup_index}):
            self.accel._hf_download_cached_first("repo", "model.onnx", "/cache")
        fake_setup_index.ensure_ca_bundle_applied.assert_not_called()
        fake_setup_index.retry_with_ca_bundle_ladder.assert_not_called()


class EnsureFastembedModelCachedCaTests(unittest.TestCase):
    """Wave 1p939: ``_ensure_fastembed_model_cached`` applies the CA-resolution ladder before its
    online download attempt — covers the dashboard file-watcher launcher path."""

    def setUp(self):
        self.accel = load_accel()

    def test_applies_ca_bundle_before_online_attempt_on_cache_miss(self):
        calls = []

        def fake_te(model_name, cache_dir=None, local_files_only=False):
            calls.append(local_files_only)
            if local_files_only:
                raise RuntimeError("not cached")
            return MagicMock()

        fake_fastembed = types.SimpleNamespace(TextEmbedding=fake_te)
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = lambda attempt, model_name: attempt()
        with patch.dict(sys.modules, {"fastembed": fake_fastembed, "setup_index": fake_setup_index}):
            self.accel._ensure_fastembed_model_cached("Snowflake/snowflake-arctic-embed-s")
        self.assertEqual(calls, [True, False], "cached-first then online download")
        fake_setup_index.ensure_ca_bundle_applied.assert_called_once()
        fake_setup_index.retry_with_ca_bundle_ladder.assert_called_once()

    def test_no_ca_call_when_already_cached(self):
        # AC-3: a cache hit never reaches the CA-bundle call.
        fake_fastembed = types.SimpleNamespace(TextEmbedding=lambda **k: MagicMock())
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        with patch.dict(sys.modules, {"fastembed": fake_fastembed, "setup_index": fake_setup_index}):
            self.accel._ensure_fastembed_model_cached("Snowflake/snowflake-arctic-embed-s")
        fake_setup_index.ensure_ca_bundle_applied.assert_not_called()
        fake_setup_index.retry_with_ca_bundle_ladder.assert_not_called()

    def test_swallows_persisting_failure_without_raising(self):
        # This function's no-op-on-failure contract (cache-priming, best-effort) is unchanged, but a
        # persisting failure must now route through retry_with_ca_bundle_ladder (delivery-phase fix:
        # this was the one named call site still missing ladder parity) and be logged before the
        # swallow, not silently discarded.
        def fake_te(model_name, cache_dir=None, local_files_only=False):
            raise Exception("certificate verify failed")

        fake_fastembed = types.SimpleNamespace(TextEmbedding=fake_te)
        fake_setup_index = MagicMock()
        fake_setup_index.download_with_deadline.side_effect = lambda attempt, model_name, cache_dir, **kw: (fake_setup_index.ensure_ca_bundle_applied(), fake_setup_index.retry_with_ca_bundle_ladder(attempt, model_name))[1]
        fake_setup_index.retry_with_ca_bundle_ladder.side_effect = lambda attempt, model_name: attempt()
        buf = io.StringIO()
        with patch.dict(sys.modules, {"fastembed": fake_fastembed, "setup_index": fake_setup_index}), \
             patch("sys.stderr", buf):
            self.accel._ensure_fastembed_model_cached("Snowflake/snowflake-arctic-embed-s")  # must not raise
        fake_setup_index.retry_with_ca_bundle_ladder.assert_called_once()
        self.assertIn("Snowflake/snowflake-arctic-embed-s", buf.getvalue())
        self.assertIn("falling back", buf.getvalue())


# Wave 1p5py: CUDA 12-vs-13 ABI gap detection + venv-local shim (hardware-free).


def load_provider_policy():
    spec = importlib.util.spec_from_file_location("provider_policy", SCRIPTS / "provider_policy.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["provider_policy"] = mod
    spec.loader.exec_module(mod)
    return mod


class ProviderPolicyCuda12GapTests(unittest.TestCase):
    def setUp(self):
        self.pp = load_provider_policy()

    def test_no_gap_off_linux(self):
        self.assertIsNone(self.pp.detect_cuda12_abi_gap(is_linux=False, has_nvidia=True))

    def test_no_gap_without_nvidia(self):
        self.assertIsNone(self.pp.detect_cuda12_abi_gap(is_linux=True, has_nvidia=False))

    def test_no_gap_when_so12_present(self):
        # every required .so.12 resolves → no gap
        gap = self.pp.detect_cuda12_abi_gap(
            is_linux=True, has_nvidia=True,
            find_lib=lambda name: f"/usr/lib/{name}" if name.endswith(".12") else None,
        )
        self.assertIsNone(gap)

    def test_gap_when_so12_missing_so13_present(self):
        def find_lib(name):
            return f"/opt/cuda/lib64/{name}" if name.endswith(".13") else None
        gap = self.pp.detect_cuda12_abi_gap(is_linux=True, has_nvidia=True, find_lib=find_lib)
        self.assertIsNotNone(gap)
        self.assertEqual(set(gap.missing), {"libcublasLt.so.12", "libcublas.so.12"})
        self.assertEqual(gap.so13_by_target["libcublasLt.so.12"], "/opt/cuda/lib64/libcublasLt.so.13")
        self.assertIn("CUDA 13", gap.remediation)
        self.assertIn("libcublasLt.so.12", gap.remediation)
        # 091yp: remediation must NOT suggest the (broken) soname symlink, and must
        # point at the real fix (build from source / await a CUDA-13 wheel).
        self.assertNotIn("ln -s", gap.remediation)
        self.assertIn("VERNEED", gap.remediation)
        self.assertIn("build", gap.remediation.lower())

    def test_partial_gap_only_missing_lib(self):
        # libcublasLt.so.12 present, libcublas.so.12 missing (.13 present) → gap for the one
        def find_lib(name):
            if name == "libcublasLt.so.12":
                return "/usr/lib/libcublasLt.so.12"
            if name == "libcublas.so.13":
                return "/opt/cuda/lib64/libcublas.so.13"
            return None
        gap = self.pp.detect_cuda12_abi_gap(is_linux=True, has_nvidia=True, find_lib=find_lib)
        self.assertIsNotNone(gap)
        self.assertEqual(gap.missing, ("libcublas.so.12",))

class AccelCuda12WarnTests(unittest.TestCase):
    def setUp(self):
        self.accel = load_accel()
        self.accel._cuda12_gap_warned = False

    def _fake_pp(self, gap):
        # No ensure_cuda12_abi_shim — the symlink shim was removed (091yp).
        return types.SimpleNamespace(detect_cuda12_abi_gap=lambda **kw: gap)

    def test_no_gap_is_silent(self):
        with patch.dict(sys.modules, {"provider_policy": self._fake_pp(None)}):
            with patch("sys.stderr") as err:
                err.write = MagicMock()
                self.accel._warn_cuda12_gap_if_present()
                err.write.assert_not_called()

    def test_gap_warns_once_no_shim(self):
        gap = types.SimpleNamespace(remediation="CUDA 13 gap — build onnxruntime-gpu from source")
        out = []
        with patch.dict(sys.modules, {"provider_policy": self._fake_pp(gap)}):
            with patch("sys.stderr") as err:
                err.write = lambda s: out.append(s)
                self.accel._warn_cuda12_gap_if_present()
                self.accel._warn_cuda12_gap_if_present()  # once-guard
        joined = "".join(out)
        self.assertIn("CUDA 13 gap", joined)
        self.assertEqual(joined.count("CUDA 13 gap"), 1, "warning must fire at most once")

    def test_shim_helper_is_gone(self):
        # 091yp: the symlink shim must not exist on either module.
        self.assertFalse(hasattr(self.accel, "_handle_cuda12_gap"))
        self.assertFalse(hasattr(self.accel, "_onnxruntime_lib_dir"))
        self.assertFalse(hasattr(load_provider_policy(), "ensure_cuda12_abi_shim"))


if __name__ == "__main__":
    unittest.main()


class CoreMLCacheKeyTests(unittest.TestCase):
    """Compile only into a private directory for the exact static graph."""

    MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    def setUp(self):
        self.ae = load_accel()
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.cache = self.tmp / "coreml"
        self.cache.mkdir()
        patcher = patch.object(self.ae, "_COREML_CACHE", self.cache)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)
        self.graph = self.tmp / "rerank_static_40x512.onnx"
        self.graph.write_bytes(b"graph v1")

    def _variant(self, model=None):
        return self.cache / self.ae._safe(model or self.MODEL) / "MLProgram_ALL"

    def test_the_key_carries_the_runtime_version_and_graph_digest(self):
        first = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        self.assertEqual(first.parent, self._variant())
        self.assertTrue(first.name.startswith("ort-1.27.0-"))
        self.assertTrue(first.is_dir())
        self.assertEqual(self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0"), first)
        other_runtime = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.26.0")
        self.assertNotEqual(other_runtime, first)
        self.graph.write_bytes(b"graph v2, rebuilt")
        other_graph = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.26.0")
        self.assertNotEqual(other_graph, other_runtime)

    def test_a_new_key_preserves_other_compiles_and_unrelated_entries(self):
        variant = self._variant()
        legacy = variant / "10771544046940853843"
        (legacy / "0_dynamic_mlprogram").mkdir(parents=True)
        (legacy / "model.txt").write_text("/x/rerank_static_40x512.onnx")
        older_key = variant / "ort-1.20.0-0123456789abcdef"
        older_key.mkdir()
        (variant / "stray.bin").write_bytes(b"x")
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "keep.txt").write_text("keep")
        (variant / "linked").symlink_to(outside, target_is_directory=True)
        neighbour = self._variant("Snowflake/snowflake-arctic-embed-s") / "123"
        neighbour.mkdir(parents=True)

        key = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")

        self.assertEqual({p.name for p in variant.iterdir()},
                         {key.name, legacy.name, older_key.name, "linked", "stray.bin"})
        self.assertTrue((legacy / "model.txt").is_file())
        self.assertEqual((outside / "keep.txt").read_text(), "keep")
        self.assertTrue(neighbour.is_dir())

    def test_an_existing_key_does_not_prune(self):
        key = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        late = self._variant() / "999"
        late.mkdir()
        self.assertEqual(self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0"), key)
        self.assertTrue(late.is_dir())

    def test_only_a_cold_key_requires_a_private_write(self):
        with patch.object(tempfile, "TemporaryFile", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        key = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        self.assertEqual(list(key.iterdir()), [])
        (key / "model.txt").write_text("cached")
        with patch.object(os, "mkdir", side_effect=PermissionError), \
             patch.object(tempfile, "TemporaryFile", side_effect=PermissionError):
            self.assertEqual(self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0"), key)

    def test_an_escaping_model_or_runtime_is_rejected_before_creation(self):
        # _safe only replaces "/", so ".." would resolve outside the cache root.
        escaped = self.cache.parent / "MLProgram_ALL"
        (escaped / "precious").mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.ae._coreml_cache_dir("..", self.graph, "1.27.0")
        with self.assertRaises(ValueError):
            self.ae._coreml_cache_dir(self.MODEL, self.graph, "a/../../other")
        self.assertEqual(list(self.cache.iterdir()), [])
        self.assertEqual(list(escaped.iterdir()), [escaped / "precious"])

    def test_a_symlinked_variant_directory_gets_no_writes(self):
        elsewhere = self.tmp / "elsewhere"
        (elsewhere / "precious").mkdir(parents=True)
        model_dir = self.cache / self.ae._safe(self.MODEL)
        model_dir.mkdir()
        (model_dir / "MLProgram_ALL").symlink_to(elsewhere, target_is_directory=True)
        with self.assertRaises(OSError):
            self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        self.assertEqual(list(elsewhere.iterdir()), [elsewhere / "precious"])

    def test_a_hardlinked_partition_file_is_rejected(self):
        key = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        partition = key / "partition"
        partition.mkdir()
        (partition / "model.txt").hardlink_to(self.graph)
        with self.assertRaises(OSError):
            self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        self.assertEqual(self.graph.read_bytes(), b"graph v1")

    def test_redirected_cache_root_model_key_and_partition_are_rejected(self):
        ae = self.ae
        outside = self.tmp / "outside"
        outside.mkdir(mode=0o700)
        key = ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        for path in (self.cache, self._variant().parent, key, key / "partition"):
            with self.subTest(path=path):
                saved = path.with_suffix(".original")
                if path.exists():
                    path.rename(saved)
                path.symlink_to(outside, target_is_directory=True)
                with self.assertRaises(OSError):
                    ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
                self.assertEqual(list(outside.iterdir()), [])
                path.unlink()
                if saved.exists():
                    saved.rename(path)

    @unittest.skipUnless(sys.platform == "darwin", "macOS system aliases")
    def test_system_temp_aliases_allow_the_first_private_mkdir(self):
        for alias in ("/tmp", "/var"):
            path = Path(alias) / (self.tmp.name + "-missing")
            with self.subTest(alias=alias), patch.object(Path, "mkdir", side_effect=PermissionError) as mkdir:
                with self.assertRaises(PermissionError):
                    self.ae._cache_directory(path)
                mkdir.assert_called_once_with(mode=0o700, exist_ok=True)

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_private_cache_never_adopts_or_repairs_shared_key(self):
        key = self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        self.assertEqual(key.stat().st_mode & 0o777, 0o700)
        with patch.object(os, "geteuid", return_value=key.stat().st_uid + 1):
            with self.assertRaises(PermissionError):
                self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        key.chmod(0o755)
        with self.assertRaises(PermissionError):
            self.ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        self.assertEqual(key.stat().st_mode & 0o777, 0o755)

    def test_same_size_and_mtime_cannot_hide_graph_or_options_change(self):
        ae = self.ae
        first = ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        info = self.graph.stat()
        self.graph.write_bytes(b"graph v2")
        os.utime(self.graph, ns=(info.st_atime_ns, info.st_mtime_ns))
        second = ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0")
        self.assertNotEqual(first, second)
        with patch.object(ae, "_COREML_UNITS", "CPUAndGPU"):
            self.assertNotEqual(second, ae._coreml_cache_dir(self.MODEL, self.graph, "1.27.0"))

    def test_source_revision_bytes_and_shape_separate_identical_static_bytes(self):
        ae = self.ae

        def publish(source, destination, **kwargs):
            Path(destination).write_bytes(b"identical static bytes")

        def resolve(batch=32, tokenizer="rev/tok.json"):
            path, identity = ae._gpu_static_graph(self.MODEL, str(self.graph), tokenizer, ae.COREML_PROVIDER, batch=batch)
            return path, ae._coreml_cache_dir(self.MODEL, path, "1.27.0", source_identity=identity)

        with patch.object(ae, "_ONNX_CACHE", self.tmp / "onnx"), \
             patch.object(ae, "build_static_onnx", side_effect=publish) as build, \
             patch.object(ae, "_canonical_revision_for", return_value="v1") as revision:
            first = resolve()
            self.assertEqual(resolve(), first)
            build.assert_called_once()
            revision.return_value = "v2"
            second = resolve()
            self.graph.write_bytes(b"graph v2")
            third = resolve()
            fourth = resolve(batch=16)
            fifth = resolve(tokenizer="other-rev/tok.json")
            for paths in zip(first, second, third, fourth, fifth):
                self.assertEqual(len(set(paths)), 5)
                self.assertTrue(all(path.exists() for path in paths))
            third[0].unlink()
            third[0].symlink_to(self.graph)
            with self.assertRaises(OSError):
                resolve()

    def test_read_only_legacy_reranker_requires_exact_pin_and_keeps_revision_key(self):
        try:
            import onnx
            from onnx import helper, TensorProto
        except ImportError:
            self.skipTest("onnx unavailable")
        ae = self.ae
        cache = self.tmp / "onnx"
        batch = ae.RERANK_STATIC_BATCH
        legacy = cache / ae._safe(self.MODEL) / f"rerank_static_{batch}x{ae.STATIC_SEQ}.onnx"
        x = helper.make_tensor_value_info("input_ids", TensorProto.FLOAT, ["batch", "seq"])
        y = helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["batch", 1])
        node = helper.make_node("ReduceMean", ["input_ids"], ["logits"], axes=[1])
        model = helper.make_model(helper.make_graph([node], "original", [x], [y]))
        onnx.save(model, str(self.graph))
        ae.build_static_onnx(str(self.graph), str(legacy), batch=batch, output_is_logit=True)
        original = legacy.read_bytes()

        def resolve():
            with patch.object(os, "mkdir", side_effect=PermissionError), \
                 patch.object(ae, "build_static_onnx", side_effect=AssertionError("unexpected ONNX write")):
                return ae._gpu_static_graph(self.MODEL, str(self.graph), "rev/tok.json",
                                            ae.COREML_PROVIDER, batch=batch, output_is_logit=True)

        with patch.object(ae, "_ONNX_CACHE", cache), \
             patch.object(ae, "_canonical_revision_for", return_value="v1") as revision:
            path, identity = resolve()
            self.assertEqual(path, legacy)
            self.assertEqual(list(legacy.parent.iterdir()), [legacy])
            key = ae._coreml_cache_dir(self.MODEL, path, "1.30.0", source_identity=identity)
            revision.return_value = "v2"
            other, other_id = resolve()
            self.assertNotEqual(key, ae._coreml_cache_dir(self.MODEL, other, "1.30.0", source_identity=other_id))
            revision.return_value = "v1"
            ae.build_static_onnx(str(self.graph), str(legacy), batch=batch - 1, output_is_logit=True)
            with self.assertRaises(PermissionError):
                resolve()
            legacy.write_bytes(original)
            model.graph.name = "other source"
            onnx.save(model, str(self.graph))
            with self.assertRaises(PermissionError):
                resolve()
            model.graph.name = "original"
            onnx.save(model, str(self.graph))
            target = self.tmp / "outside.onnx"
            legacy.rename(target)
            legacy.symlink_to(target)
            with self.assertRaisesRegex(OSError, "Unsafe static ONNX"):
                resolve()
            legacy.unlink()
            legacy.write_bytes(original)
            current = legacy.parent / identity / legacy.name
            current.parent.mkdir(mode=0o700)
            current.write_bytes(original)
            with patch.object(ae, "_pinned_onnx", side_effect=AssertionError("unnecessary pin")):
                self.assertEqual(resolve(), (current, identity))
            self.assertEqual(key, ae._coreml_cache_dir(self.MODEL, current, "1.30.0"))

    def test_static_graph_redirect_rejected_before_publication(self):
        ae = self.ae
        outside = self.tmp / "outside"
        outside.mkdir()
        cache = self.tmp / "onnx"
        cache.symlink_to(outside, target_is_directory=True)
        with patch.object(ae, "_ONNX_CACHE", cache), patch.object(ae, "build_static_onnx") as build:
            with self.assertRaises(OSError):
                ae._gpu_static_graph(self.MODEL, str(self.graph), "tok.json", ae.COREML_PROVIDER, batch=32)
        build.assert_not_called()
        self.assertEqual(list(outside.iterdir()), [])

    def _construct(self, cls, model, provider, resolver, static_name):
        ae = self.ae
        ort = MagicMock()
        ort.__version__ = "1.27.0"
        session = MagicMock()
        session.get_inputs.return_value = [type("I", (), {"name": "input_ids"})]
        session.get_outputs.return_value = [type("O", (), {"name": "logits"})]
        ort.InferenceSession.return_value = session
        onnx_cache = self.tmp / "onnx"

        def publish(source, destination, **kwargs):
            Path(destination).parent.mkdir(parents=True, exist_ok=True)
            Path(destination).write_bytes(b"static graph")

        with patch.dict(sys.modules, {"onnxruntime": ort, "tokenizers": MagicMock()}), \
             patch.object(ae, "_coreml_static_probe_passes", return_value=True), \
             patch.object(ae, resolver, return_value=(str(self.graph), "tok.json")), \
             patch.object(ae, "_ONNX_CACHE", onnx_cache), \
             patch.object(ae, "build_static_onnx", side_effect=publish), \
             patch.object(ae, "_coreml_cache_dir", wraps=ae._coreml_cache_dir) as keyed:
            cls(model, [provider, "CPUExecutionProvider"])
        providers = ort.InferenceSession.call_args.kwargs["providers"]
        static_path = Path(ort.InferenceSession.call_args.args[0])
        self.assertTrue(static_path.is_relative_to(onnx_cache / ae._safe(model)))
        self.assertEqual(static_path.name, static_name)
        return providers, keyed, static_path

    def test_both_classes_hand_the_keyed_directory_to_coreml(self):
        ae = self.ae
        for cls, model, static_name in (
            (ae.StaticShapeReranker, self.MODEL, f"rerank_static_{ae.RERANK_STATIC_BATCH}x{ae.STATIC_SEQ}.onnx"),
            (ae.StaticShapeEmbedder, "Snowflake/snowflake-arctic-embed-s", f"static_{ae.STATIC_BATCH}x{ae.STATIC_SEQ}.onnx"),
        ):
            with self.subTest(cls=cls.__name__):
                providers, keyed, static_path = self._construct(
                    cls, model, ae.COREML_PROVIDER, "_resolve_model_files", static_name
                )
                name, options = providers[0]
                self.assertEqual(name, ae.COREML_PROVIDER)
                self.assertEqual(options["ModelFormat"], "MLProgram")
                self.assertEqual(options["MLComputeUnits"], "ALL")
                keyed.assert_called_once_with(model, static_path, "1.27.0", source_identity=static_path.parent.name)
                expected = self._variant(model) / f"ort-1.27.0-{ae._static_graph_digest(static_path)}"
                self.assertEqual(options["ModelCacheDirectory"], str(expected))
                self.assertTrue(expected.is_dir())

    def test_other_gpu_providers_get_no_cache_directory(self):
        ae = self.ae
        providers, keyed, _ = self._construct(
            ae.StaticShapeReranker, self.MODEL, ae.CUDA_PROVIDER, "_resolve_model_files",
            f"rerank_static_{ae.RERANK_STATIC_BATCH}x{ae.STATIC_SEQ}.onnx",
        )
        self.assertEqual(providers, [ae.CUDA_PROVIDER, "CPUExecutionProvider"])
        keyed.assert_not_called()
