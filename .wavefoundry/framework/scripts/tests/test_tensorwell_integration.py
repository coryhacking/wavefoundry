"""Real Wavefoundry entry points with isolated, qualified service fixtures."""
from __future__ import annotations
import asyncio
import contextlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))
import tensorwell_client as tc
import test_tensorwell_client as fixtures
import server_tools_support as support

_REGISTERED_RELOAD_DRIVER = r"""
import asyncio, json, os, sys, threading
from pathlib import Path
scripts, root = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(scripts))
import server
import tensorwell_client as tc
started, release = threading.Event(), threading.Event()
calls = []
def pending(root):
    calls.append(str(root))
    started.set()
    release.wait(5)
tc._startup = pending
tc._policy_reason = lambda: None
mcp = server.build_server(root)
async def run():
    async with mcp._mcp_server.lifespan(mcp._mcp_server):
        assert await asyncio.to_thread(started.wait, 2)
        worker, lock, probe, status = tc._startup_worker, tc._lock, tc._probe_lock, tc._status
        generation = tc._generation
        class HeldModel:
            pass
        held = HeldModel()
        tc.observe_owner('docs_embedding', held, tc.EMBEDDING_MODEL)
        token = tc.attempt('query_embedding', held)
        tc.finish_attempt(token, returned=True, accepted=True)
        scope_before = tc.inference_status_snapshot()['scope']
        tc._pair, tc._cache_until, tc._backoff_until = object(), 1e20, 1e20
        source_path = scripts / 'tensorwell_client.py'
        source = source_path.read_text()
        old_pin = tc.EMBEDDING_IDENTITY
        new_pin = 'sha256:' + '9' * 64
        source = source.replace('EMBEDDING_IDENTITY = "' + old_pin + '"',
                                'EMBEDDING_IDENTITY = "' + new_pin + '"', 1)
        source_path.write_text(source + '\nRELOAD_PROBE = "fresh source"\n')
        content, result = await mcp.call_tool('wf_reload_mcp', {})
        if result is None:
            result = json.loads(next(item.text for item in content if item.type == 'text'))
        assert result['status'] == 'ok', result
        assert tc.RELOAD_PROBE == 'fresh source'
        assert tc.EMBEDDING_IDENTITY == new_pin
        assert tc._generation == generation + 1
        assert tc._pair is None and tc._cache_until == 0 and tc._backoff_until == 0
        assert tc._lock is lock and tc._probe_lock is probe and tc._status is status
        assert tc._startup_scheduled and tc._startup_worker is worker and worker.is_alive()
        tc.finish_attempt(token, returned=True, accepted=True)
        def forbidden(*args, **kwargs):
            raise AssertionError('status-triggered service work')
        tc._discovery, tc._cli = forbidden, forbidden
        content, result = await mcp.call_tool('wf_server_info', {})
        if result is None:
            result = json.loads(next(item.text for item in content if item.type == 'text'))
        info = result['data']['inference']
        assert info['scope']['pid'] == scope_before['pid']
        assert info['scope']['observation_started_at'] == scope_before['observation_started_at']
        assert info['scope']['epoch'] > scope_before['epoch']
        assert info['roles']['query_embedding']['last_success'] is None
        assert info['local_models']['docs_embedding']['state'] == 'loaded'
        del held
        assert tc.inference_status_snapshot()['local_models']['docs_embedding']['state'] == 'unknown'
        # A mutant resetting the once flag must remain a synthetic worker,
        # never an attempt to run the real service after code is refreshed.
        tc._startup = pending
        tc._policy_reason = lambda: None
        tc.start_background(root)
        assert tc._startup_worker is worker and len(calls) == 1
        release.set()
        worker.join(2)
        assert not worker.is_alive()
        assert 'wf_server_info' in [tool.name for tool in await mcp.list_tools()]
try:
    asyncio.run(run())
finally:
    release.set()
print(json.dumps({'registered_reload': 'ok', 'fresh_source_and_pin': True,
                  'retained_worker_and_locks': True, 'starts': len(calls)}))
"""



def _null_read_snapshot(testcase):
    """Wave 248lb fixture rule: a mock index with no store reads through a null
    snapshot. Patches the module instance the handlers load, not the public
    import; production code never makes the snapshot optional."""
    import contextlib
    import wf_server.server_impl as server_impl
    patcher = patch.object(server_impl._load_script("sqlite_vector_store"), "read_snapshot",
                           lambda index_dir: contextlib.nullcontext())
    patcher.start()
    testcase.addCleanup(patcher.stop)

class MemoryQualityOracleTests(unittest.TestCase):
    def test_quality_gate_rejects_losses_false_matches_precision_loss_and_unjudged_returns(self):
        from oracle.tensorwell_memory_parity import evaluate_quality
        # Small synthetic labels exercise the oracle independently of any
        # checkout's historical wave corpus or native model availability.
        cases = [
            {"id": "answer", "candidate_ids": ["direct", "adjacent", "unknown"],
             "relevant_ids": ["direct"], "labels": {"direct": "direct_support", "adjacent": "adjacent_context"},
             "historical_scores": [-3., -5., -6.]},
            {"id": "negative", "candidate_ids": ["irrelevant"], "relevant_ids": [],
             "labels": {"irrelevant": "irrelevant"}, "historical_scores": [-8.]},
        ]
        baseline = {c["id"]: c["historical_scores"] for c in cases}
        self.assertTrue(evaluate_quality(cases, baseline, baseline)["pass"])
        for answer, negative, failed_field in (
            ([-5., -5., -6.], [-8.], "useful_support_losses"),
            ([-3., -5., -6.], [-4.], "negative_case_returns"),
            ([-3., -4., -6.], [-8.], "non_regression"),
            ([-3., -5., -4.], [-8.], "unjudged_returns"),
        ):
            with self.subTest(failure=failed_field):
                result = evaluate_quality(cases, baseline, {"answer": answer, "negative": negative})
                self.assertFalse(result["pass"])
                if failed_field == "non_regression":
                    self.assertFalse(result[failed_field]["direct_support_precision"])
                else:
                    self.assertTrue(result[failed_field])
        for malformed in ([True, -5., -6.], [float("nan"), -5., -6.], [], ["-3", -5., -6.]):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                evaluate_quality(cases, baseline, {"answer": malformed, "negative": [-8.]})


@unittest.skipIf(os.name == "nt", "Private POSIX service fixtures; native Windows service use remains unsupported")
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ClientTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.enterContext(patch.dict(os.environ, {"ORT_DISABLE_TELEMETRY": "1", "HF_HUB_OFFLINE": "1"}))
        import accel_embedder
        for name in ("StaticShapeEmbedder", "StaticShapeReranker"):
            self.enterContext(patch.object(accel_embedder, name,
                              side_effect=AssertionError("native model forbidden in service fixture")))
        import indexer
        self.indexer = indexer
        self.srv = support.load_server()
        self.fixture.fake_ready()

    def bare_index(self, versions=None):
        obj = self.srv.WaveIndex.__new__(self.srv.WaveIndex)
        obj._meta = {"project": {"model_versions": versions or {"docs": "model@full", "code": "model@full"}}}
        obj._embedders = {}
        obj._reranker = None
        obj._reranker_lock = threading.Lock()
        obj.root = self.fixture.home
        obj._indexer_module = lambda: self.indexer
        obj._indexer_constant = lambda key: getattr(self.indexer, key)
        return obj

    def memory_index(self, count=7):
        from test_memory_records import _MemoryCase
        memory = _MemoryCase()
        memory.setUp()
        self.addCleanup(memory.doCleanups)
        paths = [memory._add(f"mem-{i}", "review_finding") for i in range(count)]
        obj = self.bare_index()
        obj.root = memory.root
        obj._ensure_loaded = lambda: None
        obj._docs_vector_layer = "docs"
        # Only vector storage is synthetic: real eligibility, RRF, getter,
        # adapter, score validation and public response consume these candidates.
        scores = {path.relative_to(memory.root).as_posix(): 1 - i / 100
                  for i, path in enumerate(paths)}
        _null_read_snapshot(self)
        obj.index_dir = memory.root / ".wavefoundry" / "index"
        obj._memory_query_vector = lambda query: None
        obj._memory_dense_scores = lambda *args, **kwargs: {"complete": True, "scores": scores}
        return obj

    def test_status_records_all_service_roles_and_selected_without_execution(self):
        obj = self.memory_index()
        obj._get_embedder(self.indexer.DOCS_MODEL)
        obj._agent_rerank("private-query", [])
        roles = tc.inference_status_snapshot()["roles"]
        for role in ("query_embedding", "search_reranking"):
            self.assertEqual(roles[role]["selection"]["provider"], "tensorwell")
            self.assertIsNone(roles[role]["last_attempt"])
            self.assertIsNone(roles[role]["last_success"])
        obj._embed_query("private-query", self.indexer.DOCS_MODEL)
        self.assertTrue(obj._agent_rerank("private-query", [{"text": "private-document"}]))
        obj._rerank("private-query", [{"text": "a"}, {"text": "b"}], 1)
        response = self.srv.memory_search_response(obj.root, query="semantic-only", index=obj)
        self.assertEqual(response["data"]["retrieval"]["qualification"], "model_relevance")
        status = self.srv.wf_server_info_response(obj.root)["data"]
        for role in tc._ROLES:
            entry = status["inference"]["roles"][role]
            self.assertEqual(entry["last_attempt"]["provider_outcome"], "returned")
            self.assertEqual(entry["last_attempt"]["caller_outcome"], "accepted")
            self.assertEqual(entry["last_success"]["provider"], "tensorwell")
        encoded = json.dumps({key: status[key] for key in ("inference", "tensorwell")})
        for private in ("private-query", "private-document", fixtures.TOKEN, str(self.fixture.state)):
            self.assertNotIn(private, encoded)

    def test_server_info_explains_host_policy_and_independent_role_observations(self):
        obj = self.memory_index()
        for system, machine, disabled, expected in (
            ("Linux", "aarch64", "0", "unsupported_host"),
            ("Windows", "AMD64", "0", "unsupported_host"),
            ("Darwin", "x86_64", "0", "unsupported_host"),
            ("Darwin", "arm64", "1", "disabled"),
            ("Darwin", "arm64", "0", None),
        ):
            with self.subTest(system=system, machine=machine, disabled=disabled), \
                 patch.object(tc.platform, "system", return_value=system), \
                 patch.object(tc.platform, "machine", return_value=machine), \
                 patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_TENSORWELL": disabled}):
                selected = tc.select_embedder(tc.EMBEDDING_MODEL)
                self.assertEqual(selected is None, expected is not None)
                with patch.object(tc, "_discovery", side_effect=AssertionError("status performed discovery")):
                    status = self.srv.wf_server_info_response(obj.root)["data"]["tensorwell"]
                self.assertEqual(status["supported_hosts"], ["macOS on Apple Silicon (arm64)"])
                self.assertEqual(status["availability"]["reason"], expected or "qualified_pair")
                self.assertIn("query embedding — unassessed", status["retrieval_summary"])

        local = SimpleNamespace(provider="CPUExecutionProvider")
        tc.observe_selection("query_embedding", local, "index_precision_mismatch")
        tc.observe_selection("search_reranking", None, "local_model_unavailable")
        attempt = tc.attempt("memory_reranking", selected)
        tc.finish_attempt(attempt, returned=False, accepted=False, reason="inference_failed")
        summary = self.srv.wf_server_info_response(obj.root)["data"]["tensorwell"]["retrieval_summary"]
        self.assertIn("query embedding — in-process model (last selection)", summary)
        self.assertIn("search reranking — unavailable (last selection)", summary)
        self.assertIn("memory reranking — tensorwell (last attempt degraded)", summary)
        tc.observe_selection("memory_reranking", local, "disabled")
        summary = self.srv.wf_server_info_response(obj.root)["data"]["tensorwell"]["retrieval_summary"]
        self.assertIn("memory reranking — in-process model (last selection)", summary)

    def test_local_status_preserves_compatible_service_and_shared_owned_models(self):
        import numpy as np
        class Local:
            def __init__(self, provider, model):
                self.provider, self.model_name = provider, model
            def embed(self, texts):
                return iter([np.zeros(384, dtype=np.float32)])
            def rerank(self, query, texts):
                return [0.0] * len(texts)
        tc.select_embedder(tc.EMBEDDING_MODEL)
        compatible = tc.status_snapshot()["availability"]
        obj = self.memory_index()
        obj._meta = {"project": {"model_versions": {"docs": "model@int8", "code": "model@int8"}}}
        embedder = Local("CPUExecutionProvider", self.indexer.DOCS_MODEL)
        obj._embedders[self.indexer.DOCS_MODEL] = embedder
        obj._embed_query("raw", self.indexer.DOCS_MODEL)
        self.assertEqual(tc.status_snapshot()["availability"], compatible)
        role = tc.inference_status_snapshot()["roles"]["query_embedding"]
        self.assertEqual(role["selection"]["reason"], "index_precision_mismatch")
        self.assertEqual(role["last_success"]["provider"], "in_process")
        # Reranking can be accelerated locally. Memory separately keeps CPU singleton qualification.
        with patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_TENSORWELL": "1"}):
            obj._reranker = Local("CoreMLExecutionProvider", self.indexer.RERANKER_MODEL)
            self.assertTrue(obj._agent_rerank("q", [{"text": "a"}]))
            self.assertEqual(tc.inference_status_snapshot()["roles"]["search_reranking"]["last_success"]["accelerator"],
                             "CoreMLExecutionProvider")
            cpu = Local("CPUExecutionProvider", self.indexer.RERANKER_MODEL)
            obj._reranker = cpu
            response = self.srv.memory_search_response(obj.root, query="semantic-only", index=obj)
            self.assertEqual(response["data"]["retrieval"]["qualification"], "model_relevance")
            models = tc.inference_status_snapshot()["local_models"]
            self.assertEqual(models["search_reranking"]["shared_with"], ["memory_reranking"])
            self.assertEqual(models["memory_reranking"]["state"], "loaded")
        obj._meta = {"project": {"model_versions": {"docs": "model@full", "code": "model@full"}}}
        obj._get_embedder(self.indexer.DOCS_MODEL)
        self.assertEqual(tc.inference_status_snapshot()["local_models"]["docs_embedding"]["state"], "loaded")
        self.assertIs(obj._embedders[self.indexer.DOCS_MODEL], embedder)

    def test_provider_return_rejected_by_each_rerank_caller_preserves_success(self):
        obj = self.memory_index()
        self.assertTrue(obj._agent_rerank("q", [{"text": "a"}]))
        self.srv.memory_search_response(obj.root, query="semantic-only", index=obj)
        successes = {role: tc.inference_status_snapshot()["roles"][role]["last_success"]
                     for role in ("search_reranking", "memory_reranking")}
        model = SimpleNamespace(is_tensorwell=True, rerank=lambda query, texts: [-1000.] * len(texts))
        with patch.object(obj, "_get_reranker", return_value=model):
            self.assertFalse(obj._agent_rerank("q", [{"text": "a"}]))
            entry = tc.inference_status_snapshot()["roles"]["search_reranking"]
            self.assertEqual((entry["last_attempt"]["provider_outcome"], entry["last_attempt"]["caller_outcome"]),
                             ("returned", "degraded"))
            model.rerank = lambda query, texts: [object()] * len(texts)
            candidates = [{"text": "a"}, {"text": "b"}]
            self.assertEqual(obj._rerank("q", candidates, 1), candidates[:1])
        model.rerank = lambda query, texts: [True] * len(texts)
        with patch.object(obj, "_get_memory_reranker", return_value=model):
            response = self.srv.memory_search_response(obj.root, query="semantic-only", index=obj)
            self.assertEqual(response["data"]["retrieval"]["method"], "lexical_policy")
        for role, success in successes.items():
            entry = tc.inference_status_snapshot()["roles"][role]
            self.assertEqual(entry["last_success"], success)
            self.assertEqual(entry["last_attempt"]["reason"], "caller_rejected")

    def test_selected_service_failure_records_no_local_retry_for_all_roles(self):
        obj = self.memory_index()
        embedding = tc.select_embedder(self.indexer.DOCS_MODEL)
        reranking = tc.select_reranker(self.indexer.RERANKER_MODEL)
        with patch.object(obj, "_get_embedder", return_value=embedding), \
             patch.object(obj, "_get_reranker", return_value=reranking), \
             patch.object(obj, "_get_memory_reranker", return_value=reranking), \
             patch.object(tc, "_http", side_effect=RuntimeError("secret-failure-text")):
            with self.assertRaises(self.srv.SemanticModelUnavailableOfflineError):
                obj._embed_query("secret-input", self.indexer.DOCS_MODEL)
            self.assertFalse(obj._agent_rerank("q", [{"text": "a"}]))
            response = self.srv.memory_search_response(obj.root, query="semantic-only", index=obj)
            self.assertEqual(response["data"]["retrieval"]["method"], "lexical_policy")
        snapshot = tc.inference_status_snapshot()
        for role in tc._ROLES:
            entry = snapshot["roles"][role]
            self.assertEqual(entry["last_attempt"]["provider"], "tensorwell")
            self.assertEqual(entry["last_attempt"]["provider_outcome"], "failed")
            self.assertIsNone(entry["last_success"])
        self.assertNotIn("secret-failure-text", json.dumps(snapshot))

    def test_classified_failures_survive_real_consumer_recovery_and_attempt_records(self):
        for status, reason in ((429, 'overloaded'), (504, 'deadline_exceeded'),
                               (400, 'invalid_request')):
            with self.subTest(status=status):
                obj = self.memory_index()
                embedding = tc.select_embedder(self.indexer.DOCS_MODEL)
                reranking = tc.select_reranker(self.indexer.RERANKER_MODEL)
                def fail(snapshot, path, deadline, body=None, **kwargs):
                    if body is not None:
                        raise tc._HTTPFailure(status)
                    return self.fixture.answer(snapshot, path, deadline, body, **kwargs)
                with patch.object(obj, '_get_embedder', return_value=embedding), \
                     patch.object(obj, '_get_reranker', return_value=reranking), \
                     patch.object(obj, '_get_memory_reranker', return_value=reranking), \
                     patch.object(tc, '_http', side_effect=fail), \
                     patch.object(tc, 'OVERLOAD_FLOOR_SECONDS', .001), \
                     patch.object(tc, 'OVERLOAD_CEILING_SECONDS', .001), \
                     patch.object(tc, 'OVERLOAD_JITTER_SECONDS', 0):
                    with self.assertRaises(self.srv.SemanticModelUnavailableOfflineError):
                        obj._embed_query('private-query', self.indexer.DOCS_MODEL)
                    self.assertFalse(obj._agent_rerank('private-query', [{'text': 'private-document'}]))
                    result = self.srv.memory_search_response(obj.root, query='semantic-only', index=obj)
                    self.assertEqual(result['data']['retrieval']['method'], 'lexical_policy')
                bundle = tc.status_bundle_snapshot()
                for role in tc._ROLES:
                    attempt = bundle['inference']['roles'][role]['last_attempt']
                    self.assertEqual(attempt['reason'], reason)
                    self.assertEqual(attempt['provider_outcome'], 'failed')
                self.assertEqual(bundle['tensorwell']['reason'], reason)
                # Busy, deadline and bad-request outcomes do not invalidate the pair.
                self.assertIsNotNone(tc.select_embedder(self.indexer.DOCS_MODEL))
                self.assertNotIn('private-query', json.dumps(bundle))
                self.assertNotIn('private-document', json.dumps(bundle))

    def test_registered_status_during_inference_is_detached_and_does_no_work(self):
        runner = support.load_thin_runner()
        mcp = runner.build_server(self.fixture.home)
        obj = self.bare_index()
        started, release = threading.Event(), threading.Event()
        class Local:
            def rerank(self, query, texts):
                started.set()
                if not release.wait(5):
                    raise RuntimeError("fixture release missing")
                return [0.] * len(texts)
        local = Local()
        local.provider, local.model_name = "CPUExecutionProvider", self.indexer.RERANKER_MODEL
        obj._reranker = local
        with patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_TENSORWELL": "1"}):
            worker = threading.Thread(target=obj._agent_rerank, args=("q", [{"text": "a"}]))
            worker.start()
            try:
                self.assertTrue(started.wait(3))
                tc._probe_lock.acquire()
                obj._reranker_lock.acquire()
                try:
                    with contextlib.ExitStack() as stack:
                        traps = [stack.enter_context(patch.object(tc, name, side_effect=AssertionError("status work")))
                                 for name in ("_discovery", "_http", "_cli", "start_background", "select_embedder", "select_reranker", "attempt")]
                        traps.extend(stack.enter_context(patch.object(self.srv.WaveIndex, name,
                                     side_effect=AssertionError("status model getter")))
                                     for name in ("_get_embedder", "_get_reranker", "_get_memory_reranker"))
                        async def call():
                            content, result = await asyncio.wait_for(mcp.call_tool("wf_server_info", {}), 3)
                            return result or json.loads(next(item.text for item in content if item.type == "text"))
                        result = asyncio.run(call())
                        self.assertEqual(result["status"], "ok", result)
                        entry = result["data"]["inference"]["roles"]["search_reranking"]
                        self.assertEqual(entry["last_attempt"]["provider_outcome"], "running")
                        self.assertFalse(release.is_set())
                        for trap in traps:
                            trap.assert_not_called()
                finally:
                    obj._reranker_lock.release()
                    tc._probe_lock.release()
            finally:
                release.set()
                worker.join(3)
                self.assertFalse(worker.is_alive())

    def test_registered_status_compatible_unused_and_blocked_construction(self):
        import accel_embedder
        runner = support.load_thin_runner()
        mcp = runner.build_server(self.fixture.home)
        tc.select_embedder(self.indexer.DOCS_MODEL)
        async def call():
            content, result = await asyncio.wait_for(mcp.call_tool("wf_server_info", {}), 3)
            return result or json.loads(next(item.text for item in content if item.type == "text"))
        unused = asyncio.run(call())["data"]
        self.assertEqual(unused["tensorwell"]["availability"]["state"], "ready_compatible")
        for row in unused["inference"]["roles"].values():
            self.assertIsNone(row["last_attempt"])
            self.assertIsNone(row["last_success"])
        obj = self.bare_index()
        started, release = threading.Event(), threading.Event()
        class Local:
            pass
        local = Local()
        local.provider, local.model_name = "CPUExecutionProvider", self.indexer.RERANKER_MODEL
        def building(*args):
            started.set()
            if not release.wait(5):
                raise AssertionError("missing build release")
            return local
        with patch.object(tc, "select_reranker", return_value=None), \
             patch.object(accel_embedder, "StaticShapeReranker", side_effect=building) as build:
            worker = threading.Thread(target=obj._get_memory_reranker)
            worker.start()
            try:
                self.assertTrue(started.wait(3))
                result = asyncio.run(call())
                self.assertEqual(result["data"]["inference"]["local_models"]["memory_reranking"]["state"], "unknown")
                self.assertFalse(release.is_set())
                self.assertEqual(build.call_count, 1)
            finally:
                release.set()
                worker.join(3)
                self.assertFalse(worker.is_alive())
        self.assertEqual(tc.inference_status_snapshot()["local_models"]["memory_reranking"]["state"], "loaded")

    def test_registered_expired_cache_contention_reports_each_local_selection_reason(self):
        runner = support.load_thin_runner()
        mcp = runner.build_server(self.fixture.home)
        self.assertIsNotNone(tc.select_reranker(tc.RERANKER_MODEL))
        obj = self.bare_index()
        class Local:
            pass
        embedder, reranker = Local(), Local()
        embedder.provider, embedder.model_name = "CPUExecutionProvider", tc.EMBEDDING_MODEL
        reranker.provider, reranker.model_name = "CPUExecutionProvider", tc.RERANKER_MODEL
        obj._embedders[self.indexer.DOCS_MODEL] = embedder
        obj._reranker = reranker
        # Exercise the unchanged five-second cache and two-second discovery deadline.
        time.sleep(tc.CACHE_SECONDS + 0.05)
        started, release = threading.Event(), threading.Event()
        original = tc._discovery
        def held(deadline):
            started.set()
            if not release.wait(8):
                raise AssertionError("fixture discovery release missing")
            return original(deadline)
        chosen, errors = {}, []
        def select(role, getter):
            try:
                chosen[role] = getter()
            except Exception as exc:
                errors.append(type(exc).__name__)
        with patch.object(tc, "_discovery", side_effect=held):
            discovery = threading.Thread(target=tc._qualified_pair)
            discovery.start()
            workers = []
            try:
                self.assertTrue(started.wait(3))
                for role, getter in (("query_embedding", lambda: obj._get_embedder(self.indexer.DOCS_MODEL)),
                                     ("search_reranking", obj._get_reranker),
                                     ("memory_reranking", obj._get_memory_reranker)):
                    thread = threading.Thread(target=select, args=(role, getter))
                    thread.start()
                    workers.append(thread)
                for thread in workers:
                    thread.join(tc.DISCOVERY_SECONDS + 3)
                    self.assertFalse(thread.is_alive())
                self.assertEqual(errors, [])
                self.assertIs(chosen["query_embedding"], embedder)
                self.assertIs(chosen["search_reranking"], reranker)
                self.assertIs(chosen["memory_reranking"], reranker)
                async def status():
                    content, result = await mcp.call_tool("wf_server_info", {})
                    return result or json.loads(next(item.text for item in content if item.type == "text"))
                data = asyncio.run(status())["data"]
                for role in tc._ROLES:
                    row = data["inference"]["roles"][role]
                    self.assertEqual(row["selection"]["provider"], "in_process")
                    self.assertEqual(row["selection"]["reason"], "discovery_contended")
                    self.assertIsNone(row["last_attempt"])
                self.assertEqual(data["tensorwell"]["availability"]["state"], "ready_compatible")
                self.assertTrue(data["tensorwell"]["availability"]["stale"])
                self.assertFalse(release.is_set())
            finally:
                release.set()
                discovery.join(3)
                for thread in workers:
                    thread.join(3)

    def test_overlapping_selection_does_not_replace_another_invocations_reason(self):
        class Local:
            pass
        for role, selector in (("query_embedding", "select_embedder"),
                               ("search_reranking", "select_reranker"),
                               ("memory_reranking", "select_reranker")):
            with self.subTest(role=role):
                obj = self.bare_index()
                local = Local()
                local.provider = "CPUExecutionProvider"
                local.model_name = tc.EMBEDDING_MODEL if role == "query_embedding" else tc.RERANKER_MODEL
                obj._embedders[self.indexer.DOCS_MODEL] = local
                obj._reranker = local
                original = getattr(tc, selector)
                returned, release = threading.Event(), threading.Event()
                def waiting(*args, **kwargs):
                    model = original(*args, **kwargs)
                    if threading.current_thread().name == "first-selector":
                        returned.set()
                        if not release.wait(3):
                            raise AssertionError("first selector release missing")
                    return model
                getter = (lambda: obj._get_embedder(self.indexer.DOCS_MODEL)) if role == "query_embedding" else (
                    obj._get_reranker if role == "search_reranking" else obj._get_memory_reranker)
                chosen = []
                tc._probe_lock.acquire()
                with patch.object(tc, "DISCOVERY_SECONDS", 0.04), patch.object(tc, selector, side_effect=waiting):
                    worker = threading.Thread(name="first-selector", target=lambda: chosen.append(getter()))
                    worker.start()
                    try:
                        self.assertTrue(returned.wait(3))
                        second = {}
                        with patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_TENSORWELL": "1"}):
                            self.assertIsNone(getattr(tc, selector)(local.model_name, diagnostic=second))
                        self.assertEqual(second["reason"], "disabled")
                        self.assertEqual(tc.status_snapshot()["reason"], "disabled")
                        release.set()
                        worker.join(3)
                        self.assertFalse(worker.is_alive())
                        self.assertEqual(chosen, [local])
                        selection = tc.inference_status_snapshot()["roles"][role]["selection"]
                        self.assertEqual(selection["reason"], "discovery_contended")
                    finally:
                        release.set()
                        tc._probe_lock.release()
                        worker.join(3)

    def test_all_query_models_use_service_without_local_construction(self):
        import accel_embedder
        obj = self.memory_index()
        obj._memory_reranker_failed_model = self.indexer.RERANKER_MODEL
        obj._memory_reranker = SimpleNamespace(provider="CPUExecutionProvider",
                                               model_name=self.indexer.RERANKER_MODEL)
        obj._reranker_disabled = True
        with contextlib.ExitStack() as stack:
            constructors = [stack.enter_context(patch.object(accel_embedder, name,
                            side_effect=AssertionError("local model construction")))
                            for name in ("StaticShapeEmbedder", "StaticShapeReranker",
                                         "make_embedder", "make_reranker")]
            constructors.append(stack.enter_context(patch.object(
                self.indexer, "_text_embedding_cached_first",
                side_effect=AssertionError("local embedding construction"))))
            self.assertEqual(obj._embed_query("raw query", self.indexer.DOCS_MODEL).shape, (384,))
            self.assertEqual(obj._get_reranker().rerank("raw", ["a", "b"]), [-2.5, -1.5])
            response = self.srv.memory_search_response(obj.root, query="semantic-only", index=obj, limit=20)
            self.assertEqual(response["data"]["retrieval"]["qualification"], "model_relevance")
            self.assertEqual([r["memory_id"] for r in response["data"]["records"]],
                             [f"mem-{i}" for i in range(5)])
            self.assertEqual(self.fixture.requests[-1][1]["documents"],
                             [f"Lesson from mem-{i}." for i in range(5)])
            for constructor in constructors:
                constructor.assert_not_called()

    def test_memory_service_scores_preserve_cutoff_order_cap_and_no_refill(self):
        obj = self.memory_index()
        def scores(path, body):
            if path == "/v1/rerank":
                return {"instance_id": fixtures.INSTANCE, "model": fixtures.descriptor("reranking"),
                        "data": [{"index": i, "score": score} for i, score in enumerate(
                            [-4.0, -4.0001, -3.9999, -10.0, -5.0])]}
        self.fixture.reply = scores
        response = self.srv.memory_search_response(obj.root, query="semantic-only", index=obj, limit=20)
        self.assertEqual([r["memory_id"] for r in response["data"]["records"]], ["mem-0", "mem-2"])
        self.assertEqual(response["data"]["retrieval"]["checked_candidates"], 5)
        self.assertFalse(response["data"]["retrieval"]["support_verified"])
        self.assertEqual(self.fixture.requests[-1][1]["documents"],
                         [f"Lesson from mem-{i}." for i in range(5)])

    def test_memory_service_late_failure_discards_partial_scores_without_local_retry(self):
        import accel_embedder
        obj = self.memory_index()
        requests = []
        def late_failure(path, body):
            if path == "/v1/rerank":
                requests.append(body)
                if len(requests) == 2:
                    return {"instance_id": fixtures.INSTANCE, "model": fixtures.descriptor("reranking"),
                            "data": []}
        self.fixture.reply = late_failure
        with patch.object(tc, "MAX_ITEMS", 1), patch.object(accel_embedder, "StaticShapeReranker",
                side_effect=AssertionError("local retry")) as local:
            response = self.srv.memory_search_response(obj.root, query="semantic-only", index=obj)
        self.assertEqual(len(requests), 2)
        self.assertEqual(response["data"]["records"], [])
        self.assertEqual(response["data"]["retrieval"]["qualification"], "unavailable")
        self.assertEqual(response["data"]["retrieval"]["method"], "lexical_policy")
        self.assertEqual(response["data"]["retrieval"]["checked_candidates"], 0)
        self.assertIn("memory_query_fallback", [d["code"] for d in response["diagnostics"]])
        local.assert_not_called()

    def test_memory_disable_and_unavailable_service_preserve_cpu_cache(self):
        import accel_embedder
        obj = self.bare_index()
        for value in ("1", "true", "YES", " on "):
            with self.subTest(disable=value), patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_RERANKER": value}), \
                 patch.object(tc, "select_reranker") as select, \
                 patch.object(accel_embedder, "StaticShapeReranker") as local:
                self.assertIsNone(obj._get_memory_reranker())
                select.assert_not_called()
                local.assert_not_called()
        cpu = SimpleNamespace(provider="CPUExecutionProvider", model_name=self.indexer.RERANKER_MODEL)
        for policy in ({"WAVEFOUNDRY_DISABLE_TENSORWELL": "1"}, {"WAVEFOUNDRY_EMBED_PROVIDER": "cpu"}):
            with self.subTest(policy=policy), patch.dict(os.environ, policy), \
                 patch.object(tc, "_discovery") as discovery, \
                 patch.object(accel_embedder, "StaticShapeReranker", return_value=cpu) as local:
                obj = self.bare_index()
                self.assertIs(obj._get_memory_reranker(), cpu)
                self.assertIs(obj._get_memory_reranker(), cpu)
                local.assert_called_once_with(self.indexer.RERANKER_MODEL, ["CPUExecutionProvider"])
                discovery.assert_not_called()
        for unavailable in ("absent", "incompatible"):
            with self.subTest(unavailable=unavailable):
                obj = self.bare_index()
                tc._pair, tc._cache_until, tc._backoff_until = None, 0, 0
                if unavailable == "absent":
                    (self.fixture.state / "endpoint.json").unlink()
                else:
                    self.fixture.endpoint()
                    self.fixture.models = []
                with patch.object(accel_embedder, "StaticShapeReranker", return_value=cpu) as local:
                    self.assertIs(obj._get_memory_reranker(), cpu)
                    self.assertIs(obj._get_memory_reranker(), cpu)
                    local.assert_called_once()

    def test_small_build_resident_before_local_provider_or_cache(self):
        with patch.object(self.indexer, "_predicted_precision_class", return_value="full"), \
             patch.object(self.indexer, "_onnx_providers", side_effect=AssertionError("local provider selection")), \
             patch.object(self.indexer, "_EMBEDDER_CACHE", {self.indexer.DOCS_MODEL: object()}):
            embedder = self.indexer._get_embedder(self.indexer.DOCS_MODEL, n_chunks=1)
            vectors = self.indexer._embed_texts(embedder, ["small raw document"])
        self.assertEqual(vectors.shape, (1, 384))
        request = self.fixture.requests[-1][1]
        self.assertEqual(request["role"], "document")
        self.assertEqual(request["input"], ["small raw document"])

    def test_real_consumers_derive_workload_without_call_site_changes(self):
        obj = self.memory_index(count=4)
        obj._embed_query('raw query', self.indexer.DOCS_MODEL)
        self.assertEqual(self.fixture.requests[-1][1]['workload'], 'interactive')
        self.assertEqual(self.fixture.requests[-1][1]['timeout_ms'], 30000)
        self.assertTrue(self.fixture.requests[-1][1]['include_timing'])
        adapter = tc.select_embedder(self.indexer.DOCS_MODEL)
        before = len(self.fixture.requests)
        self.indexer._embed_texts(adapter, ['document'] * 65)
        batches = [body for path, body in self.fixture.requests[before:]
                   if path == '/v1/embeddings']
        self.assertEqual([len(body['input']) for body in batches], [32, 32, 1])
        self.assertTrue(all(body['workload'] == 'batch' and body['timeout_ms'] == 300000
                            and body['include_timing'] for body in batches))
        self.assertTrue(obj._agent_rerank('q', [{'text': str(i)} for i in range(40)]))
        self.assertEqual(len(self.fixture.requests[-1][1]['documents']), 40)
        self.assertEqual(self.fixture.requests[-1][1]['workload'], 'interactive')
        obj._rerank('q', [{'text': 'a'}, {'text': 'b'}], 1)
        self.assertEqual(self.fixture.requests[-1][1]['workload'], 'interactive')
        result = self.srv.memory_search_response(obj.root, query='semantic-only', index=obj)
        self.assertEqual(result['data']['retrieval']['qualification'], 'model_relevance')
        self.assertEqual(self.fixture.requests[-1][1]['workload'], 'interactive')
        self.assertEqual(self.fixture.requests[-1][1]['timeout_ms'], 30000)

    def test_registered_capacity_and_timing_snapshot_is_allowlisted_and_no_http(self):
        profile_ids = ('arctic-fp16-coreml', 'minilm-fp16-coreml')
        count_names = ('configured_sessions', 'resident_sessions', 'ready_sessions',
                       'active_sessions', 'known_clients_active', 'known_clients_queued',
                       'unknown_active_requests', 'unknown_queued_requests', 'load_count')
        def reply(path, body):
            if path == '/v1/stats':
                return {'instance_id': fixtures.INSTANCE, 'schema_version': 3,
                        'status': 'ready', 'policy': 'dedicated-adaptive',
                        'suppression_reason': 'hidden-root-policy',
                        'models': [{'model': {'id': name, 'load_count': 1},
                                    **dict.fromkeys(count_names[:-1], 1),
                                    'optional_state': 'absent' if name == profile_ids[0] else None,
                                    'suppression_reason': None,
                                    'untrusted_extra': 'hidden service detail'}
                                   for name in reversed(profile_ids)]}
            if path not in ('/v1/embeddings', '/v1/rerank'):
                return None
            embedding = path == '/v1/embeddings'
            values = body['input' if embedding else 'documents']
            return {'instance_id': fixtures.INSTANCE,
                    'model': fixtures.descriptor('embedding' if embedding else 'reranking'),
                    'metadata': {'workload': body['workload'],
                                 'timing': {'queue_ms': 1, 'execution_ms': 2, 'total_ms': 3}},
                    'data': [{'index': i, 'embedding': [1.] + [0.] * 383} if embedding
                             else {'index': i, 'score': 0.} for i, _ in enumerate(values)]}
        self.fixture.reply = reply
        obj = self.memory_index(count=4)
        obj._embed_query('private-query', self.indexer.DOCS_MODEL)
        obj._agent_rerank('private-query', [{'text': 'private-document'}])
        self.srv.memory_search_response(obj.root, query='semantic-only', index=obj)
        # The fixture replaces _http before header construction; exercise the
        # private allocation boundary explicitly. Real header delivery is covered
        # by the client socket fixture, not claimed by this cached-status test.
        tc._client_session_hint()
        runner = support.load_thin_runner()
        mcp = runner.build_server(self.fixture.home)
        with patch.object(tc, '_http', side_effect=AssertionError('status must not contact service')):
            async def status():
                content, result = await mcp.call_tool('wf_server_info', {})
                return result or json.loads(next(item.text for item in content if item.type == 'text'))
            result = asyncio.run(status())
        tw = result['data']['tensorwell']
        self.assertEqual(tw['capabilities']['schema'], 2)
        self.assertTrue(tw['capabilities']['client_session_hint'])
        self.assertTrue(tw['capabilities']['session_hint_in_use'])
        self.assertIsInstance(tw['last_readiness_at'], (int, float))
        self.assertGreaterEqual(tw['counters']['succeeded'], 3)
        self.assertEqual(set(tw['stats']['models']), set(profile_ids))
        self.assertEqual(tw['stats']['schema_version'], 3)
        for name, value in tw['stats']['models'].items():
            expected = set(count_names) | ({'optional_state'} if name == profile_ids[0] else set())
            self.assertEqual(set(value), expected)
            self.assertEqual(value['load_count'], 1)
        for role in tc._ROLES:
            self.assertEqual(tw['timing'][role], {'workload': 'interactive', 'queue_ms': 1,
                                                'execution_ms': 2, 'total_ms': 3})
        encoded = json.dumps({'tensorwell': tw, 'inference': result['data']['inference']})
        for private in ('private-query', 'private-document', fixtures.TOKEN,
                        'hidden service detail', 'hidden-root-policy', str(self.fixture.state)):
            self.assertNotIn(private, encoded)

    def test_registered_query_raw_prefix_precision_and_rerank(self):
        obj = self.bare_index()
        obj._embedders[self.indexer.DOCS_MODEL] = object()
        obj._reranker_disabled = True  # a prior local failure does not hide ready service
        prefix = self.indexer.query_embedding_prefix(self.indexer.DOCS_MODEL)
        text = prefix + "this prefix is user input"
        vector = obj._embed_query(text, self.indexer.DOCS_MODEL)
        self.assertEqual(vector.shape, (384,))
        self.assertEqual(self.fixture.requests[-1][1]["input"], [text])
        self.assertEqual(self.fixture.requests[-1][1]["role"], "query")
        self.assertEqual(obj._get_reranker().rerank("raw", ["a", "b"]), [-2.5, -1.5])
        with patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_RERANKER": "1"}):
            self.assertIsNone(obj._get_reranker())
        for versions in ({"docs": "model@int8", "code": "model@int8"},
                         {"docs": "model@int8", "code": "model@full"}):
            obj = self.bare_index(versions)
            sentinel = object()
            obj._embedders[self.indexer.DOCS_MODEL] = sentinel
            with patch.object(tc, "select_embedder", wraps=tc.select_embedder) as select:
                self.assertIs(obj._get_embedder(self.indexer.DOCS_MODEL), sentinel)
                if len(set(versions.values())) > 1: select.assert_not_called()
                else: self.assertEqual(select.call_args.args[1], "int8")

    def test_selected_query_failure_explicit_no_local_retry(self):
        obj = self.bare_index()
        local = object()
        obj._embedders[self.indexer.DOCS_MODEL] = local
        adapter = tc.select_embedder(self.indexer.DOCS_MODEL)
        with patch.object(obj, "_get_embedder", return_value=adapter), \
             patch.object(tc, "_http", side_effect=RuntimeError("raw hidden error")):
            with self.assertRaises(self.srv.SemanticModelUnavailableOfflineError) as caught:
                obj._embed_query("private input", self.indexer.DOCS_MODEL)
        self.assertNotIn("private input", str(caught.exception))
        self.assertNotIn("raw hidden", str(caught.exception))
        self.assertIs(obj._embedders[self.indexer.DOCS_MODEL], local)

    def test_float32_representability_in_actual_query_build_and_rerank(self):
        import numpy as np
        for value in (1.0, tc.FLOAT32_MAX, -tc.FLOAT32_MAX, 1e100, -1e100):
            with self.subTest(value=value):
                tc._pair, tc._cache_until, tc._backoff_until = None, 0, 0
                self.fixture.reply = None
                embedder = tc.select_embedder(self.indexer.DOCS_MODEL)
                reranker = tc.select_reranker(self.indexer.RERANKER_MODEL)
                def response(path, body):
                    embedding = path == "/v1/embeddings"
                    return {"instance_id": fixtures.INSTANCE,
                            "model": fixtures.descriptor("embedding" if embedding else "reranking"),
                            "data": [{"index": 0, "embedding": [value] + [0.] * 383} if embedding
                                     else {"index": 0, "score": value}]}
                self.fixture.reply = response
                obj = self.bare_index()
                with patch.object(obj, "_get_embedder", return_value=embedder):
                    if abs(value) > tc.FLOAT32_MAX:
                        with self.assertRaises(self.srv.SemanticModelUnavailableOfflineError):
                            obj._embed_query("raw", self.indexer.DOCS_MODEL)
                        with self.assertRaises(tc.TensorwellUnavailable):
                            self.indexer._embed_texts(embedder, ["raw"])
                        with self.assertRaises(tc.TensorwellUnavailable): reranker.rerank("q", ["raw"])
                    else:
                        self.assertTrue(np.isfinite(obj._embed_query("raw", self.indexer.DOCS_MODEL)).all())
                        self.assertTrue(np.isfinite(self.indexer._embed_texts(embedder, ["raw"])).all())
                        self.assertTrue(np.isfinite(np.asarray(reranker.rerank("q", ["raw"]), dtype=np.float32)).all())

    def test_setup_and_optional_downloads_avoid_native_construction(self):
        import setup_index
        import accel_embedder
        with patch.object(setup_index, "_load_indexer_module", return_value=self.indexer), \
             patch.object(self.indexer, "_predicted_precision_class", return_value="full"), \
             patch.object(setup_index, "_indexer_models", return_value=[self.indexer.DOCS_MODEL]), \
             patch.object(setup_index, "_prewarm_required_model", side_effect=AssertionError("local weights")) as warm, \
             patch.object(accel_embedder, "make_embedder", side_effect=AssertionError("local embedding")), \
             patch.object(accel_embedder, "make_reranker", side_effect=AssertionError("local reranking")), \
             patch.object(setup_index.provider_policy, "select_embedding_providers", side_effect=AssertionError("probe")):
            setup_index.prewarm_models(include_code=True)
            warm.assert_not_called()
            self.assertEqual(setup_index._prewarm_gpu_accel([self.indexer.DOCS_MODEL]), [])
        obj = self.bare_index()
        obj._model_downloads_started = False
        with patch.dict(os.environ, {"HF_HUB_OFFLINE": "0"}), \
             patch.object(self.srv, "_ensure_model_cached", side_effect=AssertionError("optional download")) as ensure, \
             patch("threading.Thread") as worker:
            worker.side_effect = lambda **kwargs: type("Worker", (), {"start": lambda self: kwargs["target"]()})()
            obj._start_background_model_downloads()
            ensure.assert_not_called()

    def test_initial_provisioning_preserves_mixed_and_ineligible_workloads(self):
        import setup_index
        model = self.indexer.DOCS_MODEL
        for precision, disabled, available, expected in (
            ("full", False, True, ["unsupported-fixture-model"]),
            ("int8", False, True, [model, "unsupported-fixture-model"]),
            ("full", True, True, [model, "unsupported-fixture-model"]),
            ("full", False, False, [model, "unsupported-fixture-model"]),
        ):
            with self.subTest(precision=precision, disabled=disabled, available=available), contextlib.ExitStack() as stack:
                stack.enter_context(patch.object(setup_index, "_indexer_models", return_value=[model, "unsupported-fixture-model"]))
                stack.enter_context(patch.object(setup_index, "_load_indexer_module", return_value=self.indexer))
                stack.enter_context(patch.object(self.indexer, "_predicted_precision_class", return_value=precision))
                stack.enter_context(patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_TENSORWELL": "1" if disabled else "0"}))
                if not available:
                    stack.enter_context(patch.object(tc, "_qualified_pair", return_value=None))
                warm = stack.enter_context(patch.object(setup_index, "_prewarm_required_model"))
                setup_index.prewarm_models(include_code=True)
                self.assertEqual([call.args[0] for call in warm.call_args_list], expected)

    def _setup_main(self, models, *, local_probe=False, child_available=True,
                    parent_available=True, precision="full"):
        """Run real setup dispatch and child-env construction, with no index/model I/O."""
        import setup_index
        import model_bundle
        import accel_embedder
        import inference_profile
        import io
        root = self.fixture.home / "setup-project"
        root.mkdir(exist_ok=True)
        output = io.StringIO()
        popen = subprocess.Popen
        # Only the indexer payload is substituted: the actual launch path builds
        # the environment and streams/reaps a real Python child. The child's
        # bounded qualification boundary is synthetic; selection/policy are real.
        driver = """
import json, sys
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import tensorwell_client as tc, inference_provider, inference_profile
available = sys.argv[2] == 'True'
precision, inference_profile.PROVIDER = sys.argv[4:6]
def qualified(**kwargs):
    if not available or tc._policy_reason() is not None:
        return None
    return SimpleNamespace(embedding={})
with patch.object(tc.platform, 'system', return_value='Darwin'), \\
     patch.object(tc.platform, 'machine', return_value='arm64'), \\
     patch.object(tc, '_qualified_pair', side_effect=qualified):
    results = [inference_provider.select_embedder(model, precision) is not None for model in json.loads(sys.argv[3])]
print('CHILD_SELECTION=' + json.dumps(results))
"""
        def launch(cmd, **kwargs):
            self.assertEqual(Path(cmd[1]).name, "indexer.py")
            proc = popen([sys.executable, "-B", "-c", driver, str(SCRIPTS_ROOT),
                          str(child_available), json.dumps(models), precision,
                          inference_profile.PROVIDER], **kwargs)
            self.addCleanup(proc.stdout.close)
            return proc
        with contextlib.ExitStack() as stack:
            for name in ("ensure_deps", "_reexec_with_venv_if_needed", "_optimize_after_build"):
                stack.enter_context(patch.object(setup_index, name))
            stack.enter_context(patch.object(model_bundle, "find_local_bundle", return_value=None))
            stack.enter_context(patch.object(model_bundle, "local_model_set_status", return_value="missing"))
            stack.enter_context(patch.object(model_bundle, "attest_online_cache", return_value=False))
            stack.enter_context(patch("sqlite_runtime.preflight"))
            stack.enter_context(patch.object(setup_index, "_indexer_models", return_value=models))
            stack.enter_context(patch.object(setup_index, "_indexer_reranker_model", return_value=tc.RERANKER_MODEL))
            stack.enter_context(patch.object(setup_index, "_load_indexer_module", return_value=self.indexer))
            stack.enter_context(patch.object(self.indexer, "_predicted_precision_class", return_value=precision))
            if not parent_available:
                stack.enter_context(patch.object(tc, "_qualified_pair", return_value=None))
            warm = stack.enter_context(patch.object(setup_index, "_prewarm_required_model"))
            native = stack.enter_context(patch.object(accel_embedder, "make_embedder", return_value=None))
            stack.enter_context(patch.object(accel_embedder, "make_reranker", return_value=None))
            stack.enter_context(patch.object(setup_index.provider_policy, "available_onnx_providers",
                                           return_value=["CoreMLExecutionProvider", "CPUExecutionProvider"]))
            probe = stack.enter_context(patch.object(setup_index, "_probe_embedding_provider",
                side_effect=(lambda provider, **kwargs: setup_index.provider_policy.ProviderProbeResult(
                    provider, False, "synthetic probe refused")) if local_probe else AssertionError("unused local probe")))
            stack.enter_context(patch.object(setup_index.subprocess, "Popen", side_effect=launch))
            stack.enter_context(contextlib.redirect_stdout(output))
            self.assertEqual(setup_index.main(["--root", str(root)]), 0)
        self.assertFalse(list(root.rglob("*.sqlite")))
        return output.getvalue(), warm, native, probe

    def test_setup_main_service_only_skips_local_probe_and_child_keeps_service(self):
        output, warm, native, probe = self._setup_main([tc.EMBEDDING_MODEL])
        warm.assert_not_called()
        native.assert_not_called()
        probe.assert_not_called()
        self.assertIn("CHILD_SELECTION=[true]", output)
        self.assertNotIn("Embedding provider: selected=", output)
        self.assertFalse(any(path == "/v1/embeddings" for path, _ in self.fixture.requests))

    def test_setup_main_mixed_cpu_probe_does_not_veto_covered_child_model(self):
        output, warm, native, probe = self._setup_main(
            [tc.EMBEDDING_MODEL, "unsupported-fixture-model"], local_probe=True)
        self.assertEqual([c.args[0] for c in warm.call_args_list], ["unsupported-fixture-model"])
        self.assertEqual([c.args[0] for c in native.call_args_list], ["unsupported-fixture-model"])
        self.assertEqual(probe.call_args.kwargs["model_name"], "unsupported-fixture-model")
        self.assertIn("CHILD_SELECTION=[true, false]", output)
        self.assertIn("selected=CPUExecutionProvider", output)

    def test_setup_child_rechecks_service_availability(self):
        output, warm, native, probe = self._setup_main([tc.EMBEDDING_MODEL], child_available=False)
        self.assertIn("CHILD_SELECTION=[false]", output)
        warm.assert_not_called()
        probe.assert_not_called()

    def test_setup_main_explicit_cpu_and_framework_local_keep_local_preparation(self):
        import inference_profile
        for env, mode in (({"WAVEFOUNDRY_EMBED_PROVIDER": "cpu"}, "tensorwell"),
                          ({}, "local")):
            with self.subTest(env=env, mode=mode), patch.dict(os.environ, env), \
                 patch.object(inference_profile, "PROVIDER", mode):
                output, warm, native, probe = self._setup_main([tc.EMBEDDING_MODEL], local_probe=True)
                self.assertEqual([c.args[0] for c in warm.call_args_list], [tc.EMBEDDING_MODEL])
                self.assertEqual([c.args[0] for c in native.call_args_list], [tc.EMBEDDING_MODEL])
                self.assertIn("CHILD_SELECTION=[false]", output)

    def test_setup_main_unavailable_disabled_and_int8_keep_local_preparation(self):
        cases = (({}, {"parent_available": False}),
                 ({"WAVEFOUNDRY_DISABLE_TENSORWELL": "1"}, {}),
                 ({}, {"precision": "int8"}))
        for env, kwargs in cases:
            with self.subTest(env=env, kwargs=kwargs), patch.dict(os.environ, env), \
                 patch.dict(os.environ, {"WAVEFOUNDRY_EMBED_PROVIDER_SELECTED": ""}):
                output, warm, native, probe = self._setup_main(
                    [tc.EMBEDDING_MODEL], local_probe=True, **kwargs)
                self.assertEqual([c.args[0] for c in warm.call_args_list], [tc.EMBEDDING_MODEL])
                self.assertEqual([c.args[0] for c in native.call_args_list], [tc.EMBEDDING_MODEL])
                self.assertEqual(probe.call_args.kwargs["model_name"], tc.EMBEDDING_MODEL)

    def test_native_prewarm_preserves_int8_eligibility(self):
        import setup_index
        import accel_embedder
        with patch.object(setup_index, "_load_indexer_module", return_value=self.indexer), \
             patch.object(self.indexer, "_predicted_precision_class", return_value="int8"), \
             patch.object(setup_index.provider_policy, "select_embedding_providers", return_value=SimpleNamespace(providers=["CPUExecutionProvider"])), \
             patch.object(accel_embedder, "make_embedder", return_value=None) as local, \
             patch.object(accel_embedder, "make_reranker", side_effect=AssertionError("qualified reranker")):
            setup_index._prewarm_gpu_accel([self.indexer.DOCS_MODEL])
            local.assert_called_once_with(self.indexer.DOCS_MODEL, ["CPUExecutionProvider"])

    def test_failed_incremental_build_preserves_published_vectors_and_file_meta(self):
        import test_indexer as ix_tests
        import index_state_store
        import sqlite_vector_store
        root = self.fixture.home / "repo"
        root.mkdir()
        ix_tests._make_repo(root, {"docs/guide.md": "# Guide\n\nOriginal synthetic text.\n"})
        with patch.object(self.indexer, "_get_embedder", return_value=ix_tests._make_embedder_mock()), \
             patch.object(self.indexer, "_predicted_precision_class", return_value="full"):
            initial = self.indexer.build_index(root, full=True, content="docs", verbose=False)
        self.assertFalse(initial.get("failed"), initial)
        index_dir = root / self.indexer.INDEX_DIR_NAME
        before_rows = sqlite_vector_store.payload_rows(index_dir, "docs")
        before_meta = index_state_store.export_meta_snapshot(index_dir)
        import sqlite_runtime
        def vector_bytes():
            with sqlite_runtime.connect(index_dir / "index.sqlite", read_only=True) as connection:
                return list(connection.execute("SELECT chunk_id,embedding FROM vectors_docs ORDER BY chunk_id"))
        before_vectors = vector_bytes()
        self.assertTrue(before_vectors)
        (root / "docs/guide.md").write_text("# Guide\n\n" + "".join(
            f"## Synthetic section {i}\n\nChanged content {i} café 🌊 " + (f"words {i} " * 60) + "\n\n"
            for i in range(6)))
        requests = []
        def late_failure(path, body):
            if path == "/v1/embeddings":
                requests.append(body)
                if len(requests) == 2:
                    return {"instance_id": fixtures.INSTANCE, "model": fixtures.descriptor("embedding"), "data": []}
        self.fixture.reply = late_failure
        with patch.object(tc, "MAX_ITEMS", 1), \
             patch.object(self.indexer, "_predicted_precision_class", return_value="full"), \
             patch.object(self.indexer, "_onnx_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.object(self.indexer, "_text_embedding_cached_first", side_effect=AssertionError("local retry")), \
             patch.object(self.indexer.accel_embedder, "make_embedder", side_effect=AssertionError("native retry")):
            try:
                result = self.indexer.build_index(root, content="docs", verbose=False)
            except tc.TensorwellUnavailable:
                result = {"failed": True}
        self.assertTrue(result.get("failed"), result)
        self.assertEqual(len(requests), 2)
        self.assertEqual(len(requests[0]["input"]), 1)
        self.assertEqual(sqlite_vector_store.payload_rows(index_dir, "docs"), before_rows)
        self.assertEqual(vector_bytes(), before_vectors)
        after_meta = index_state_store.export_meta_snapshot(index_dir)
        self.assertEqual(after_meta["file_meta"], before_meta["file_meta"])
        self.assertEqual(after_meta["model_versions"], before_meta["model_versions"])

        # Recovery must publish the changed source after the failed pass, rather
        # than treating preservation of the old epoch as completed indexing.
        self.fixture.reply = None
        with patch.object(tc, "_backoff_until", 0), \
             patch.object(self.indexer, "_predicted_precision_class", return_value="full"), \
             patch.object(self.indexer, "_onnx_providers", return_value=["CoreMLExecutionProvider"]), \
             patch.object(self.indexer, "_text_embedding_cached_first", side_effect=AssertionError("local retry")), \
             patch.object(self.indexer.accel_embedder, "make_embedder", side_effect=AssertionError("native retry")):
            recovered = self.indexer.build_index(root, content="docs", verbose=False)
        self.assertFalse(recovered.get("failed"), recovered)
        self.assertNotEqual(sqlite_vector_store.payload_rows(index_dir, "docs"), before_rows)
        self.assertNotEqual(vector_bytes(), before_vectors)
        recovered_meta = index_state_store.export_meta_snapshot(index_dir)
        self.assertNotEqual(recovered_meta["file_meta"], before_meta["file_meta"])
        self.assertEqual(recovered_meta["model_versions"], before_meta["model_versions"])

    def test_actual_fastmcp_lifespan_build_reload_and_status(self):
        runner = support.load_thin_runner()
        with patch.object(tc, "start_background") as start:
            mcp = runner.build_server(self.fixture.home)
            start.assert_not_called()
            async def serving():
                async with mcp._mcp_server.lifespan(mcp._mcp_server):
                    self.assertEqual(start.call_count, 1)
                    tools = await mcp.list_tools()
                    self.assertIn("wf_server_info", [tool.name for tool in tools])
                    result = runner.perform_mcp_reload(notify="defer")
                    self.assertEqual(result.get("status"), "ok", result)
                    self.assertEqual(start.call_count, 1)
            asyncio.run(serving())
            self.assertEqual(start.call_count, 1)
        with patch.object(tc, "_discovery", side_effect=AssertionError("status I/O")):
            result = runner.server_impl.wf_server_info_response(self.fixture.home)
        self.assertIn("tensorwell", result["data"])

    def test_registered_reload_refreshes_client_preserves_pending_start(self):
        scratch = self.fixture.home / "scratch-scripts"
        shutil.copytree(SCRIPTS_ROOT, scratch,
                        ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc"))
        root = self.fixture.home / "reload-root"
        root.mkdir()
        result = subprocess.run([sys.executable, "-B", "-c", _REGISTERED_RELOAD_DRIVER, str(scratch), str(root)],
                                cwd=self.fixture.home, env=dict(os.environ, PYTHONPATH=str(scratch)),
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr[-6000:])
        report = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(report, {"registered_reload": "ok", "fresh_source_and_pin": True,
                                  "retained_worker_and_locks": True, "starts": 1})


if __name__ == "__main__":
    unittest.main()
