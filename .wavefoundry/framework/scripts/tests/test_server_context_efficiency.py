from __future__ import annotations

import ast
import copy
import json
import os
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from upstream_fixture_support import tool_contract_rel


SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))
from framework_files import source_path  # wf_server-aware source locations (wave 1yzd0)

import context_efficiency as ce
import index_state_store
import review_evidence
import server_impl as srv
import wf_server.context_efficiency_handlers as ce_handlers
import score_context_efficiency_pairs as pair_scorer
import record_paths
import vocabulary_profile
from declaration_support import RecordingFastMCP, base_declaration  # shared FastMCP-backed double (change 1zim4)
from perf_budget_policy import timing_budget  # change 242yq: distribution bypass

# Record locations and markers follow the loaded profile (wave 1zim5).
_WAVES_REL = record_paths.WAVES_ROOT
_RECORD = vocabulary_profile.RECORD_FILENAME
_TITLE = vocabulary_profile.RECORD_TITLE
_ID_KEY = vocabulary_profile.ID_KEY
_CONTAINER = vocabulary_profile.CONTAINER_NAME


def _waves_dir(root: Path) -> Path:
    """The configured waves root under ``root``."""
    return Path(root).joinpath(*_WAVES_REL.split("/"))


RETRIEVAL_TOOLS = {
    "code_ask",
    "code_search",
    "code_lexical",
    "docs_search",
    "code_keyword",
    "code_pattern",
    "code_constants",
    "code_read",
    "code_outline",
    "code_definition",
    "code_references",
    "code_callhierarchy",
    "code_impact",
    "code_dependencies",
    "code_callgraph",
    "code_graph_path",
    "code_graph_community",
    "code_commit_provenance",
    "code_hover",
    "code_risk_score",
}
LIFECYCLE_TOOLS = {
    "wf_create_wave",
    "wf_prepare_wave",
    "wf_implement_wave",
    "wf_review_wave",
    "wf_close_wave",
}
# The AST census inspects the implementation functions before wire-name mapping.
SERIALIZED_WAVE_WRITERS = {
    "wf_create_wave",
    "wf_add_change",
    "wf_remove_change",
    "wf_prepare_wave",
    "wf_pause_wave",
    "wf_implement_wave",
    "wf_reopen_wave",
    "wf_close_wave",
    "wf_close_change",
    "wf_garden_docs",
}


def _repo(root: Path) -> None:
    (root / "docs" / "workflow-config.json").parent.mkdir(
        parents=True, exist_ok=True
    )
    (root / "docs" / "workflow-config.json").write_text(
        json.dumps(
            {
                "lifecycle_id_policy": {
                    "epoch_utc": "2020-01-01T00:00:00Z",
                    "hour_offset": 0,
                }
            }
        ),
        encoding="utf-8",
    )


class ContextEfficiencyServerIntegrationTests(unittest.TestCase):
    def test_registered_code_read_excludes_sqlite_and_preserves_text_accounting(self):
        """Real producer reads reject database baselines but retain call costs."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            database = root / ".wavefoundry/index/index.sqlite"
            database.parent.mkdir(parents=True)
            with sqlite3.connect(database) as conn:
                conn.execute("CREATE TABLE source (body TEXT)")
                conn.execute("INSERT INTO source VALUES (?)", ("source text",))
            renamed = root / "renamed.txt"
            renamed.write_bytes(database.read_bytes())
            source = root / "control.py"
            source.write_text(
                'def control():\n    return "valid source"\n' + "# text control\n" * 200,
                encoding="utf-8",
            )
            telemetry = ce.ProcessTelemetry(root)
            self.addCleanup(telemetry.close)
            handler = SimpleNamespace(root=root, cache={}, telemetry=telemetry)
            registry = RecordingFastMCP()
            srv.register_mcp_surface(registry, lambda: handler)

            for path, expected_credit in (
                (".wavefoundry/index/index.sqlite", 0),
                ("renamed.txt", 0),
                ("control.py", (source.stat().st_size + 3) // 4),
                ("control.py", 0),
            ):
                with self.subTest(path=path, expected_credit=expected_credit):
                    result = registry.tools["code_read"](
                        path=path, start_line=1, end_line=1
                    )
                    self.assertEqual(result["status"], "ok")
                    metric = result["data"]["context_avoided"]
                    self.assertEqual(metric["estimated_source_tokens"], expected_credit)
                    self.assertEqual(metric["source_files_credited"], int(expected_credit > 0))
                    self.assertGreater(metric["estimated_request_tokens"], 0)
                    self.assertGreater(metric["estimated_returned_tokens"], 0)
                    self.assertEqual(metric["persistence"], "durable")
            telemetry.close()

    @staticmethod
    def _p95(samples: list[float]) -> float:
        ordered = sorted(samples)
        return ordered[max(0, ((95 * len(ordered) + 99) // 100) - 1)]

    @staticmethod
    def _contention_probe() -> float:
        """Wall/cpu ratio of a fixed pure-python busy loop (wave 1uzwi, 1v1c6).

        Measures scheduler contention on this machine at this instant,
        independently of the code under test: preemption stretches wall
        time but not thread cpu time, so a ratio near 1.0 means an
        uncontended time slice. The budget test interleaves this probe
        with its timed samples and scales each nominal budget by the p95
        of the pooled ratios, so wall-clock assertions stop failing when
        the parallel suite loads the machine. The probe runs outside the
        measured calls, so a slowdown injected into a measured path
        cannot move it: the calibrated budget keeps its teeth against
        real regressions (measured under a 12-worker busy-loop load
        generator; quiet-machine ratios read 1.005 to 1.014).
        """
        started_wall = time.perf_counter()
        started_cpu = time.thread_time()
        x = 1
        for _ in range(20000):
            x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        wall = time.perf_counter() - started_wall
        cpu = time.thread_time() - started_cpu
        if cpu <= 0.0:
            return 1.0
        return max(1.0, wall / cpu)

    def test_registered_envelope_census_is_exact(self):
        tree = ast.parse(
            source_path("server_impl.py").read_text(encoding="utf-8")
        )
        register = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "register_mcp_surface"
        )
        nested = {
            node.name: node
            for node in register.body
            if isinstance(node, ast.FunctionDef)
        }

        wired_retrieval = set()
        wired_lifecycle = set()
        milestone_gated = set()
        serialized_writers = set()
        observational_annotations = set()
        for name, node in nested.items():
            calls = [
                call
                for call in ast.walk(node)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Name)
            ]
            if any(
                call.func.id == "_record_retrieval_context" for call in calls
            ):
                wired_retrieval.add(name)
            if any(
                call.func.id == "_lifecycle_context_result" for call in calls
            ):
                wired_lifecycle.add(name)
            if any(
                call.func.id == "_lifecycle_milestone_completed"
                for call in calls
            ):
                milestone_gated.add(name)
            if any(
                call.func.id == "project_state_publication_lock" for call in calls
            ):
                serialized_writers.add(name)
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                for keyword in decorator.keywords:
                    if (
                        keyword.arg == "annotations"
                        and isinstance(keyword.value, ast.Name)
                        and keyword.value.id == "_OBSERVATIONAL_TOOL"
                    ):
                        observational_annotations.add(name)

        self.assertEqual(wired_retrieval, RETRIEVAL_TOOLS)
        self.assertEqual(wired_lifecycle, LIFECYCLE_TOOLS)
        self.assertEqual(
            milestone_gated,
            {
                "wf_create_wave",
                "wf_prepare_wave",
                "wf_implement_wave",
                "wf_close_wave",
            },
        )
        self.assertEqual(
            serialized_writers & SERIALIZED_WAVE_WRITERS,
            SERIALIZED_WAVE_WRITERS,
        )
        self.assertEqual(
            observational_annotations,
            RETRIEVAL_TOOLS | {"wf_review_wave"},
        )

    def test_mcp_reload_evicts_context_efficiency_dependency(self):
        source = source_path("server_impl.py").read_text(
            encoding="utf-8"
        )
        # Check membership in the eviction set independent of comments and order.
        import ast
        tree = ast.parse(source)
        groups = [
            {item.value for item in node.comparators[0].elts if isinstance(item, ast.Constant)}
            for node in ast.walk(tree)
            if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name)
            and node.left.id == "_wll_key" and isinstance(node.ops[0], ast.In)
            and isinstance(node.comparators[0], ast.Set)
        ]
        required = {
            "review_evidence", "review_policy", "lifecycle_lock", "publication_control", "artifact_publication",
            "context_efficiency", "setup_requirements", "public_contract",
        }
        self.assertTrue(any(required <= group for group in groups), groups)

    def test_reload_and_upgrade_both_enforce_projection_barrier(self):
        runner = (SCRIPTS_ROOT / "server.py").read_text(encoding="utf-8")
        implementation = source_path("server_impl.py").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "projection = server_impl.project_pending_context_efficiency(_get_handler())",
            runner,
        )
        self.assertIn(
            "projection = project_pending_context_efficiency(handler)",
            implementation,
        )
        self.assertIn(
            "context_efficiency_projection_failed",
            runner,
        )
        self.assertIn(
            "context_efficiency_projection_failed",
            implementation,
        )

    def test_projection_barrier_publishes_all_pending_waves(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            for wave_id in ("1aaaa first", "1aaab second"):
                wave_md = _waves_dir(root) / wave_id / _RECORD
                wave_md.parent.mkdir(parents=True)
                wave_md.write_text(
                    f"{_TITLE}\n\n{_ID_KEY}: {wave_id}\n\noperator prose\n",
                    encoding="utf-8",
                )
                telemetry.set_focus(wave_id, "review", new_phase=True)
                telemetry.record_retrieval(
                    {
                        "estimated_request_tokens": 1,
                        "estimated_returned_tokens": 2,
                        "estimated_source_tokens": 0,
                        "estimated_avoided_tokens": 0,
                        "source_files_counted": 0,
                        "source_files_verified": 0,
                        "source_files_estimated": 0,
                        "captured": True,
                        "persistence": "pending",
                        "method": ce.RETRIEVAL_METHOD,
                    },
                    event_id=f"event-{wave_id}",
                )
            handler = SimpleNamespace(root=root, telemetry=telemetry)
            projected = srv.project_pending_context_efficiency(handler)
            self.assertTrue(projected["ok"])
            self.assertEqual(
                projected["projected"], ["1aaaa first", "1aaab second"]
            )
            for wave_id in projected["projected"]:
                wave_md = _waves_dir(root) / wave_id / _RECORD
                text = wave_md.read_text(encoding="utf-8")
                self.assertIn("operator prose", text)
                self.assertIn("## Context Efficiency", text)
                self.assertFalse(
                    ce.read_wave_snapshot(root, wave_id)["pending"]
                )

    def test_projection_skips_phantom_wave_keys_instead_of_refusing(self):
        """1t59p hardening (operator-approved): a pending phase attributed to
        a wave key with no wave record on disk (the live '1t6ow' phantom: a
        change ID focused by a stale-code session) must not brick the
        reload/upgrade projection barrier. Real waves still project; the
        phantom is surfaced in skipped_unknown_waves and left pending."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            real = "1aaaa real"
            wave_md = _waves_dir(root) / real / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\n{_ID_KEY}: {real}\n\noperator prose\n", encoding="utf-8"
            )
            for wave_id in (real, "1zzzz-phantom-change-id"):
                telemetry.set_focus(wave_id, "review", new_phase=True)
                telemetry.record_retrieval(
                    {
                        "estimated_request_tokens": 1,
                        "estimated_returned_tokens": 2,
                        "estimated_source_tokens": 0,
                        "estimated_avoided_tokens": 0,
                        "source_files_counted": 0,
                        "source_files_verified": 0,
                        "source_files_estimated": 0,
                        "captured": True,
                        "persistence": "pending",
                        "method": ce.RETRIEVAL_METHOD,
                    },
                    event_id=f"event-{wave_id}",
                )
            handler = SimpleNamespace(root=root, telemetry=telemetry)
            projected = srv.project_pending_context_efficiency(handler)
            self.assertTrue(projected["ok"], projected)
            self.assertEqual(projected["projected"], [real])
            skipped = projected.get("skipped_unknown_waves", [])
            self.assertEqual([s["wave_id"] for s in skipped], ["1zzzz-phantom-change-id"])
            self.assertFalse(ce.read_wave_snapshot(root, real)["pending"])

    def test_quiet_period_projects_only_after_unchanged_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa quiet-projection"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `{wave_id}`\n",
                encoding="utf-8",
            )
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 2,
                    "estimated_returned_tokens": 3,
                    "estimated_source_tokens": 1,
                    "estimated_avoided_tokens": 4,
                    "source_files_counted": 1,
                    "source_files_verified": 1,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="quiet-seed",
            )
            observed: dict[str, tuple[int, float]] = {}

            first = srv._maybe_project_context_efficiency(root, observed, now=100.0)
            early = srv._maybe_project_context_efficiency(root, observed, now=219.9)
            projected = srv._maybe_project_context_efficiency(root, observed, now=220.0)

            self.assertEqual(first["reason"], "quiet_period_pending")
            self.assertEqual(early["reason"], "quiet_period_pending")
            self.assertFalse(first["triggered"])
            self.assertTrue(projected["triggered"], projected)
            self.assertEqual(projected["projected"], [wave_id])
            snapshot = ce.read_wave_snapshot(root, wave_id)
            self.assertFalse(snapshot["pending"])
            self.assertIn("## Context Efficiency", wave_md.read_text(encoding="utf-8"))

    def test_quiet_period_restarts_when_generation_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa changing-generation"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `{wave_id}`\n",
                encoding="utf-8",
            )
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)

            def record(event_id: str) -> None:
                telemetry.record_retrieval(
                    {
                        "estimated_request_tokens": 1,
                        "estimated_returned_tokens": 1,
                        "estimated_source_tokens": 0,
                        "estimated_avoided_tokens": 0,
                        "source_files_counted": 0,
                        "source_files_verified": 0,
                        "source_files_estimated": 0,
                        "captured": True,
                        "persistence": "pending",
                        "method": ce.RETRIEVAL_METHOD,
                    },
                    event_id=event_id,
                )

            record("first")
            observed: dict[str, tuple[int, float]] = {}
            srv._maybe_project_context_efficiency(root, observed, now=10.0)
            record("second")
            reset = srv._maybe_project_context_efficiency(root, observed, now=130.0)
            still_early = srv._maybe_project_context_efficiency(root, observed, now=249.9)
            projected = srv._maybe_project_context_efficiency(root, observed, now=250.0)

            self.assertFalse(reset["triggered"])
            self.assertFalse(still_early["triggered"])
            self.assertTrue(projected["triggered"])

    def _drive_monitor(self, root, generations, responses, ticks):
        """Run monitor ticks over patched pending generations and per-wave results.

        ``generations`` and ``responses`` may be mutated between ticks by a
        ``ticks`` entry of ``(now, callback)``; returns the attempted wave ids
        per tick. A response that is an exception is raised by the attempt.
        """
        observed: dict[str, tuple[int, float]] = {}
        attempts: list[list[str]] = []

        def project(_root, wave_id, **_kwargs):
            attempts[-1].append(wave_id)
            response = responses[wave_id]
            if isinstance(response, BaseException):
                raise response
            return response

        with patch.object(
            srv.context_efficiency,
            "pending_wave_ids",
            side_effect=lambda _root: {"ok": True, "pending": list(generations)},
        ), patch.object(
            srv.context_efficiency,
            "read_wave_snapshot",
            side_effect=lambda _root, wave_id: {"generation": generations[wave_id]},
        ), patch(
            "wf_server.context_efficiency_handlers._project_context_efficiency_wave",
            side_effect=project,
        ):
            for now, before in ticks:
                if before is not None:
                    before()
                attempts.append([])
                try:
                    srv._maybe_project_context_efficiency(root, observed, now=now)
                except Exception:  # noqa: BLE001 - the monitor loop records monitor_error
                    pass
        return attempts

    _CLOSED = {
        "persistence": "durable",
        "projection": "pending",
        "reason": "closed_wave_requires_hard_boundary",
    }
    _UNKNOWN = {"persistence": "failed", "projection": "wave_not_found"}
    _BUSY = {"persistence": "durable", "projection": "pending", "reason": "index_source_busy"}

    def test_terminal_waves_are_attempted_once_per_generation(self):
        # Wave 21s91 (21s90) AC-1: closed and unknown waves park after one attempt.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            generations = {"1aaaa closed": 4, "1zzzz-phantom": 2}
            responses = {"1aaaa closed": self._CLOSED, "1zzzz-phantom": self._UNKNOWN}
            attempts = self._drive_monitor(
                root, generations, responses,
                [(0.0, None), (120.0, None), (135.0, None), (300.0, None), (900.0, None)],
            )
            self.assertEqual(attempts[0], [])
            self.assertEqual(sorted(attempts[1]), ["1aaaa closed", "1zzzz-phantom"])
            self.assertEqual(attempts[2:], [[], [], []])

    def test_mixed_pass_parks_only_the_terminal_wave(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            generations = {"1aaaa closed": 4, "1aaab busy": 7}
            responses = {"1aaaa closed": self._CLOSED, "1aaab busy": self._BUSY}
            attempts = self._drive_monitor(
                root, generations, responses,
                [(0.0, None), (120.0, None), (135.0, None), (240.0, None), (360.0, None)],
            )
            self.assertEqual(sorted(attempts[1]), ["1aaaa closed", "1aaab busy"])
            self.assertEqual(attempts[2], [])
            self.assertEqual(attempts[3], ["1aaab busy"])
            self.assertEqual(attempts[4], ["1aaab busy"])

    def test_parked_wave_rearms_when_its_generation_changes(self):
        # AC-2 (regression guard): new telemetry re-arms a parked wave once.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            generations = {"1aaaa closed": 4}
            responses = {"1aaaa closed": self._CLOSED}

            def new_event():
                generations["1aaaa closed"] = 5

            attempts = self._drive_monitor(
                root, generations, responses,
                [(0.0, None), (120.0, None), (200.0, new_event), (319.0, None),
                 (320.0, None), (600.0, None)],
            )
            self.assertEqual(attempts[1], ["1aaaa closed"])
            self.assertEqual(attempts[2:4], [[], []])
            self.assertEqual(attempts[4], ["1aaaa closed"])
            self.assertEqual(attempts[5], [])

    def test_retryable_failure_and_raise_wait_out_the_quiet_period(self):
        # AC-3: neither a non-terminal failure nor a raised pass retries next tick.
        for response in (self._BUSY, ValueError("Multiple wave records match '1aaaa'")):
            with self.subTest(response=type(response).__name__), \
                    tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                _repo(root)
                generations = {"1aaaa": 3}
                responses = {"1aaaa": response}
                attempts = self._drive_monitor(
                    root, generations, responses,
                    [(0.0, None), (120.0, None), (135.0, None), (239.0, None), (240.0, None)],
                )
                self.assertEqual(attempts[1], ["1aaaa"])
                self.assertEqual(attempts[2:4], [[], []])
                self.assertEqual(attempts[4], ["1aaaa"])

    def test_parked_closed_wave_stays_pending_for_the_hard_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa parked-closed"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: closed\n\n{_ID_KEY}: `{wave_id}`\n",
                encoding="utf-8",
            )
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="parked-seed",
            )
            observed: dict[str, tuple[int, float]] = {}
            srv._maybe_project_context_efficiency(root, observed, now=0.0)
            srv._maybe_project_context_efficiency(root, observed, now=120.0)
            from wf_server import server_impl as impl
            with patch.object(impl, "_find_wave_md", wraps=impl._find_wave_md) as lookup:
                parked = srv._maybe_project_context_efficiency(root, observed, now=300.0)
            self.assertEqual(lookup.call_count, 0)
            self.assertFalse(parked["triggered"])
            self.assertTrue(ce.read_wave_snapshot(root, wave_id)["pending"])

            hard_boundary = srv.project_pending_context_efficiency_root(root)
            self.assertTrue(hard_boundary["ok"], hard_boundary)
            self.assertEqual(hard_boundary["projected"], [wave_id])
            self.assertFalse(ce.read_wave_snapshot(root, wave_id)["pending"])

    _DAY = 24 * 60 * 60

    def _orphan_fixture(self, root, *, stale=(), recent=(), real=True):
        """Wave 21s1u (21s1t): unknown ids with backdated telemetry, plus one real wave."""
        _repo(root)
        if real:
            wave_md = _waves_dir(root) / "1aaaa real" / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `1aaaa real`\n",
                encoding="utf-8",
            )
        telemetry = ce.ProcessTelemetry(root)
        now = time.time()

        def record(wave_id: str, at: float) -> None:
            with patch.object(ce.time, "time", return_value=at):
                telemetry.set_focus(wave_id, "review", new_phase=True)
                telemetry.record_retrieval(
                    {
                        "estimated_request_tokens": 1,
                        "estimated_returned_tokens": 1,
                        "estimated_source_tokens": 0,
                        "estimated_avoided_tokens": 0,
                        "source_files_counted": 0,
                        "source_files_verified": 0,
                        "source_files_estimated": 0,
                        "captured": True,
                        "persistence": "pending",
                        "method": ce.RETRIEVAL_METHOD,
                    },
                    event_id=f"orphan-{wave_id}-{at}",
                )

        if real:
            record("1aaaa real", now)
        for wave_id in stale:
            record(wave_id, now - 40 * self._DAY)
        for wave_id in recent:
            record(wave_id, now - 5 * self._DAY)
        return record

    def _event_count(self, root, wave_id):
        conn = sqlite3.connect(ce.store_path(root))
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM telemetry_event WHERE wave_id=?", (wave_id,)
            ).fetchone()[0]
        finally:
            conn.close()

    def test_hard_boundary_retires_idle_unknown_rows_and_keeps_telemetry(self):
        # AC-1: an idle unknown id leaves the pending census; its events stay.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._orphan_fixture(root, stale=["1zzzz-gone"])
            result = srv.project_pending_context_efficiency_root(root)
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["projected"], ["1aaaa real"])
            self.assertEqual(result["retired_orphan_waves"], ["1zzzz-gone"])
            self.assertNotIn("skipped_unknown_waves", result)
            self.assertNotIn("1zzzz-gone", ce.pending_wave_ids(root)["pending"])
            self.assertEqual(self._event_count(root, "1zzzz-gone"), 1)

    def test_retirement_spares_recent_existing_sealed_and_moved_rows(self):
        # AC-2: each negative sits in a pass where a stale unknown row retires.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._orphan_fixture(
                root, stale=["1zzzz-gone", "1zzzx-sealed"], recent=["1zzzy-recent"]
            )
            conn = sqlite3.connect(ce.store_path(root))
            try:
                conn.execute("UPDATE wave_state SET sealed=1 WHERE wave_id='1zzzx-sealed'")
                conn.commit()
            finally:
                conn.close()
            result = srv.project_pending_context_efficiency_root(root)
            self.assertEqual(result["retired_orphan_waves"], ["1zzzz-gone"])
            self.assertEqual(
                sorted(entry["wave_id"] for entry in result["skipped_unknown_waves"]),
                ["1zzzx-sealed", "1zzzy-recent"],
            )
            self.assertEqual(result["projected"], ["1aaaa real"])
            pending = ce.pending_wave_ids(root)["pending"]
            self.assertIn("1zzzx-sealed", pending)
            self.assertIn("1zzzy-recent", pending)

    def test_retirement_skips_a_row_whose_generation_moved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._orphan_fixture(root, stale=["1zzzz-gone", "1zzzw-moved"], real=False)
            observed = {
                wave_id: int(ce.read_wave_snapshot(root, wave_id)["generation"])
                for wave_id in ("1zzzz-gone", "1zzzw-moved")
            }
            observed["1zzzw-moved"] -= 1
            self.assertEqual(ce.retire_orphan_pending_waves(root, observed), ["1zzzz-gone"])
            self.assertIn("1zzzw-moved", ce.pending_wave_ids(root)["pending"])

    def test_recent_phase_activity_keeps_an_unknown_row(self):
        # 21S1U-DEL-PHASE-ACTIVITY: a recent phase_state row counts as activity.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._orphan_fixture(root, stale=["1zzzz-gone", "1zzzu-phase"], real=False)
            conn = sqlite3.connect(ce.store_path(root))
            try:
                conn.execute(
                    "INSERT INTO phase_state(wave_id,phase_id,stage,ordinal,created_at) "
                    "VALUES(?,?,?,(SELECT COALESCE(MAX(ordinal),0)+1 FROM phase_state "
                    "WHERE wave_id=?),?)",
                    ("1zzzu-phase", "review-recent", "review", "1zzzu-phase",
                     time.time() - 5 * self._DAY),
                )
                conn.commit()
            finally:
                conn.close()
            observed = {
                wave_id: int(ce.read_wave_snapshot(root, wave_id)["generation"])
                for wave_id in ("1zzzz-gone", "1zzzu-phase")
            }
            self.assertEqual(ce.retire_orphan_pending_waves(root, observed), ["1zzzz-gone"])
            self.assertIn("1zzzu-phase", ce.pending_wave_ids(root)["pending"])

    def test_unreliable_resolution_retires_nothing(self):
        from wf_server import server_impl as impl

        original = impl._find_wave_md_detailed

        def unreadable_for_orphan(root, wave_id, wave_dirs=None):
            if wave_id == "1zzzz-gone":
                broken = (_waves_dir(root) / "1bbbb broken" / _RECORD).relative_to(root)
                return None, None, [{"path": broken.as_posix()}]
            return original(root, wave_id, wave_dirs)

        def raising(root, wave_id, wave_dirs=None):
            # Only the retirement pass supplies its discovered wave_dirs.
            if wave_id == "1zzzz-gone" and wave_dirs is not None:
                raise ValueError("Multiple wave records match '1zzzz-gone'")
            return original(root, wave_id, wave_dirs)

        for label, real, side_effect in (
            ("unreadable record", True, unreadable_for_orphan),
            ("resolution raises", True, raising),
            ("no wave folders", False, None),
        ):
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._orphan_fixture(root, stale=["1zzzz-gone", "1zzzv-gone"], real=real)
                if side_effect is None:
                    result = srv.project_pending_context_efficiency_root(root)
                else:
                    with patch.object(impl, "_find_wave_md_detailed", side_effect=side_effect):
                        result = srv.project_pending_context_efficiency_root(root)
                self.assertNotIn("retired_orphan_waves", result)
                pending = ce.pending_wave_ids(root)["pending"]
                self.assertIn("1zzzz-gone", pending)
                self.assertIn("1zzzv-gone", pending)

    def test_hard_boundary_retires_a_short_id_alias_row(self):
        # Wave 21s8v (21s8u) AC-2: a recent alias retires; the canonical row does not.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = self._orphan_fixture(root)
            record("1aaaa", time.time())
            result = srv.project_pending_context_efficiency_root(root)
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["retired_alias_waves"], ["1aaaa"])
            self.assertNotIn("retired_orphan_waves", result)
            self.assertIn("1aaaa real", result["projected"])
            pending = ce.pending_wave_ids(root)["pending"]
            self.assertNotIn("1aaaa", pending)
            self.assertEqual(self._event_count(root, "1aaaa"), 1)
            self.assertEqual(self._event_count(root, "1aaaa real"), 1)

    def test_alias_retirement_guards_with_positive_controls(self):
        # AC-3: each guarded pass retires nothing; the same fixture unguarded retires.
        from wf_server import server_impl as impl

        original = impl._find_wave_md_detailed

        def unreadable(root, wave_id, wave_dirs=None):
            # The alias still resolves; only the unreadable sibling may stop it.
            wave_md, read_error, siblings = original(root, wave_id, wave_dirs)
            if wave_id == "1aaaa" and wave_dirs is not None:
                broken = (_waves_dir(root) / "1bbbb broken" / _RECORD).relative_to(root)
                return wave_md, read_error, [*siblings, {"path": broken.as_posix()}]
            return wave_md, read_error, siblings

        def raising(root, wave_id, wave_dirs=None):
            if wave_id == "1aaaa" and wave_dirs is not None:
                raise ValueError("Multiple wave records match '1aaaa'")
            return original(root, wave_id, wave_dirs)

        for label in ("unreadable record", "resolution raises", "automatic path"):
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                record = self._orphan_fixture(root)
                record("1aaaa", time.time())
                if label == "automatic path":
                    guarded = srv.project_pending_context_efficiency_root(root, automatic=True)
                else:
                    side_effect = unreadable if label == "unreadable record" else raising
                    with patch.object(impl, "_find_wave_md_detailed", side_effect=side_effect):
                        guarded = srv.project_pending_context_efficiency_root(root)
                self.assertNotIn("retired_alias_waves", guarded)
                self.assertIn("1aaaa", ce.pending_wave_ids(root)["pending"])
                unguarded = srv.project_pending_context_efficiency_root(root)
                self.assertEqual(unguarded.get("retired_alias_waves"), ["1aaaa"])

    def test_automatic_pass_never_retires(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._orphan_fixture(root, stale=["1zzzz-gone"])
            result = srv.project_pending_context_efficiency_root(root, automatic=True)
            self.assertNotIn("retired_orphan_waves", result)
            self.assertIn("1zzzz-gone", ce.pending_wave_ids(root)["pending"])

    def test_retired_id_is_pending_again_after_new_telemetry(self):
        # AC-3 (regression guard): retirement never hides later activity.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = self._orphan_fixture(root, stale=["1zzzz-gone"])
            retired = srv.project_pending_context_efficiency_root(root)
            self.assertEqual(retired["retired_orphan_waves"], ["1zzzz-gone"])
            record("1zzzz-gone", time.time())
            self.assertIn("1zzzz-gone", ce.pending_wave_ids(root)["pending"])
            self.assertEqual(self._event_count(root, "1zzzz-gone"), 2)

    def test_automatic_projector_is_accounting_and_focus_neutral(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa neutral-projector"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `{wave_id}`\n",
                encoding="utf-8",
            )
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "review", new_phase=True)
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 2,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="neutral-seed",
            )
            before = ce.read_wave_snapshot(root, wave_id)
            focus_before = (telemetry.focus.wave_id, telemetry.focus.stage, telemetry.focus.phase_id)
            with patch.object(srv.context_efficiency.ProcessTelemetry, "flush", side_effect=AssertionError("flush called")), \
                 patch.object(srv, "_attempt_focus_state", side_effect=AssertionError("focus changed")):
                result = srv._project_context_efficiency_wave(
                    root, wave_id, automatic=True
                )
            after = ce.read_wave_snapshot(root, wave_id)

            self.assertEqual(result["projection"], "published")
            self.assertEqual(after["generation"], before["generation"])
            self.assertEqual(after["stages"], before["stages"])
            self.assertEqual(
                (telemetry.focus.wave_id, telemetry.focus.stage, telemetry.focus.phase_id),
                focus_before,
            )
            source = source_path("context_efficiency_handlers.py").read_text(encoding="utf-8")
            tree = ast.parse(source)
            projector = next(
                node
                for node in tree.body
                if isinstance(node, ast.FunctionDef)
                and node.name == "_project_context_efficiency_wave"
            )
            segment = ast.get_source_segment(source, projector) or ""
            self.assertNotIn(".flush(", segment)
            self.assertNotIn("transfer_general", segment)
            self.assertNotIn("set_focus", segment)

    def test_no_pending_projection_does_not_rewrite_wave(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa no-op"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `{wave_id}`\n",
                encoding="utf-8",
            )
            before = wave_md.stat().st_mtime_ns
            result = srv.project_pending_context_efficiency_root(root, automatic=True)
            self.assertTrue(result["ok"])
            self.assertEqual(result["projected"], [])
            self.assertEqual(wave_md.stat().st_mtime_ns, before)

    def test_new_generation_during_projection_remains_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa projection-race"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `{wave_id}`\n",
                encoding="utf-8",
            )
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)

            def record(event_id: str) -> None:
                telemetry.record_retrieval(
                    {
                        "estimated_request_tokens": 1,
                        "estimated_returned_tokens": 1,
                        "estimated_source_tokens": 0,
                        "estimated_avoided_tokens": 0,
                        "source_files_counted": 0,
                        "source_files_verified": 0,
                        "source_files_estimated": 0,
                        "captured": True,
                        "persistence": "pending",
                        "method": ce.RETRIEVAL_METHOD,
                    },
                    event_id=event_id,
                )

            record("before-projection")
            original_replace = srv._atomic_replace_text

            def replace_then_advance(*args, **kwargs):
                original_replace(*args, **kwargs)
                record("during-projection")

            with patch.object(srv, "_atomic_replace_text", side_effect=replace_then_advance):
                first = srv._project_context_efficiency_wave(
                    root, wave_id, automatic=True
                )
            raced = ce.read_wave_snapshot(root, wave_id)
            self.assertEqual(first["projection"], "pending")
            self.assertTrue(raced["pending"])
            second = srv._project_context_efficiency_wave(
                root, wave_id, automatic=True
            )
            self.assertEqual(second["projection"], "published")
            self.assertFalse(ce.read_wave_snapshot(root, wave_id)["pending"])

    def test_superseded_wave_skips_automatic_projection_and_live_accounting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa replaced"
            path = _waves_dir(root) / wave_id / _RECORD
            path.parent.mkdir(parents=True)
            original = f"{_TITLE}\n\nStatus: `superseded`\n{_ID_KEY}: `{wave_id}`\n"
            path.write_text(original, encoding="utf-8")
            result = srv._project_context_efficiency_wave(root, wave_id, automatic=True)
            self.assertEqual(result.get("reason"), "closed_wave_requires_hard_boundary", result)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertNotIn(wave_id, ce._non_closed_wave_ids(root))
            listed = {"status": "ok", "data": {"waves": [
                {"status": "superseded", "path": "historical.md"},
                {"status": "planned", "path": "planned.md"},
            ]}}
            self.assertEqual(srv._state_sources_live_waves(root, listed), ["planned.md"])

    def test_close_status_is_reread_inside_publication_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa close-race"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `{wave_id}`\n",
                encoding="utf-8",
            )
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="close-race",
            )

            @contextmanager
            def close_before_enter(_root, *, wait=True):
                self.assertFalse(wait)
                wave_md.write_text(
                    wave_md.read_text(encoding="utf-8").replace(
                        "Status: implementing", "Status: closed"
                    ),
                    encoding="utf-8",
                )
                conn = sqlite3.connect(ce.store_path(root))
                try:
                    conn.execute(
                        "UPDATE wave_state SET sealed=1,pending=1 WHERE wave_id=?",
                        (wave_id,),
                    )
                    conn.commit()
                finally:
                    conn.close()
                yield

            with patch.object(
                srv, "project_state_publication_lock", close_before_enter
            ):
                result = srv._project_context_efficiency_wave(
                    root, wave_id, automatic=True
                )

            self.assertEqual(result["projection"], "pending")
            self.assertEqual(result["reason"], "closed_wave_requires_hard_boundary")
            conn = sqlite3.connect(ce.store_path(root))
            try:
                row = conn.execute(
                    "SELECT sealed,pending FROM wave_state WHERE wave_id=?",
                    (wave_id,),
                ).fetchone()
            finally:
                conn.close()
            self.assertEqual(row, (1, 1))

    def test_idle_projection_poll_is_bounded_and_does_not_scan_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            observed: dict[str, tuple[int, float]] = {}
            with patch.object(
                srv.context_efficiency,
                "pending_wave_ids",
                return_value={"ok": True, "pending": []},
            ), patch.object(
                srv,
                "run_validate",
                side_effect=AssertionError("idle poll scanned docs"),
            ):
                started = time.perf_counter()
                for index in range(1000):
                    result = srv._maybe_project_context_efficiency(
                        root, observed, now=float(index)
                    )
                elapsed = time.perf_counter() - started
            self.assertEqual(result["reason"], "nothing_pending")
            timing_budget(self, "1000 idle projection polls", lambda: self.assertLess(elapsed, 2.0))

    def test_automatic_pass_does_not_starve_later_waves_after_retryable_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pending = ["1aaaa closed", "1aaab current"]
            responses = {
                "1aaaa closed": {
                    "persistence": "durable",
                    "projection": "pending",
                    "reason": "closed_wave_requires_hard_boundary",
                },
                "1aaab current": {
                    "persistence": "durable",
                    "projection": "published",
                },
            }
            with patch.object(
                srv.context_efficiency,
                "pending_wave_ids",
                return_value={"ok": True, "pending": pending},
            ), patch(
                # Change 1zltu: patch through sys.modules; server_impl reaches
                # this handler module at call time, after any eviction.
                "wf_server.context_efficiency_handlers._project_context_efficiency_wave",
                side_effect=lambda _root, wave_id, **_kwargs: responses[wave_id],
            ) as project:
                automatic = srv.project_pending_context_efficiency_root(
                    root, automatic=True
                )
            self.assertFalse(automatic["ok"])
            self.assertEqual(automatic["failed_wave"], "1aaaa closed")
            self.assertEqual(automatic["projected"], ["1aaab current"])
            self.assertEqual(project.call_count, 2)

            with patch.object(
                srv.context_efficiency,
                "pending_wave_ids",
                return_value={"ok": True, "pending": pending},
            ), patch(
                # Change 1zltu: patch through sys.modules; server_impl reaches
                # this handler module at call time, after any eviction.
                "wf_server.context_efficiency_handlers._project_context_efficiency_wave",
                side_effect=lambda _root, wave_id, **_kwargs: responses[wave_id],
            ) as project:
                hard_boundary = srv.project_pending_context_efficiency_root(root)
            self.assertFalse(hard_boundary["ok"])
            self.assertEqual(hard_boundary["projected"], [])
            self.assertEqual(project.call_count, 1)

    def test_lifecycle_focus_never_set_from_unresolved_wave_argument(self):
        """1t59p hardening: _lifecycle_context_result must leave the process
        focus untouched (not set, not cleared) when the wave argument does not
        resolve to a wave record — the phantom-key writer path."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            real = "1aaaa real"
            wave_md = _waves_dir(root) / real / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\n{_ID_KEY}: {real}\n\noperator prose\n", encoding="utf-8"
            )
            telemetry.set_focus(real, "implement", new_phase=True)
            handler = SimpleNamespace(root=root, telemetry=telemetry, index=None, cache=None)
            response = {"status": "ok", "data": {"wave_id": "1zzzz-phantom"}}
            srv._lifecycle_context_result(
                handler, "wf_review_wave", "1zzzz-phantom", response,
                focus_stage="review",
            )
            self.assertEqual(telemetry.focus.wave_id, real)
            self.assertEqual(telemetry.focus.stage, "implement")

    def test_prepare_create_activation_advances_focus_to_implement(self):
        """1t551: a prepare that OPENED the wave is an activation boundary, so
        focus must advance to implement; every non-transitioning prepare
        outcome stays on plan (live-caught on wave 1t550, where all
        implementation retrieval attributed to plan)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa focus-activation"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f"{_TITLE}\n", encoding="utf-8")
            telemetry = ce.ProcessTelemetry(root)
            handler = SimpleNamespace(root=root, cache={}, telemetry=telemetry)

            mcp = RecordingFastMCP()
            srv.register_mcp_surface(mcp, lambda: handler)
            cases = [
                (
                    "dry_run",
                    {"wave_id": wave_id, "mode": "dry_run"},
                    "plan",
                ),
                (
                    "ready",
                    {
                        "wave_id": wave_id,
                        "mode": "ready",
                        "readied": True,
                        "transitioned_to_active": False,
                    },
                    "plan",
                ),
                (
                    "create",
                    {
                        "wave_id": wave_id,
                        "mode": "create",
                        "readied": False,
                        "transitioned_to_active": False,
                    },
                    "plan",
                ),
                (
                    "create",
                    {
                        "wave_id": wave_id,
                        "mode": "create",
                        "transitioned_to_active": True,
                    },
                    "implement",
                ),
            ]
            for mode, data, expected_stage in cases:
                with self.subTest(mode=mode, expected=expected_stage):
                    core = {"status": "ok", "data": data, "diagnostics": []}
                    with patch.object(
                        srv, "wf_prepare_wave_response", return_value=core
                    ):
                        mcp.tools["wf_prepare_wave"](wave_id, mode=mode)
                    self.assertEqual(telemetry.focus.wave_id, wave_id)
                    self.assertEqual(telemetry.focus.stage, expected_stage)

    def test_public_paired_evaluation_authority_recomputes_contained_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus("1wave", "review", new_phase=True)
            phase_id = telemetry.focus.phase_id
            assert phase_id is not None
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 5,
                    "estimated_returned_tokens": 10,
                    "estimated_source_tokens": 265,
                    "estimated_avoided_tokens": 250,
                    "source_files_counted": 1,
                    "source_files_verified": 1,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                    "_source_credits": [
                        {
                            "source_id": "evaluation-source",
                            "version_id": "v1",
                            "tokens": 265,
                            "classification": "verified",
                            "credit_kind": "content",
                        }
                    ],
                },
                event_id="evaluation-ledger",
            )
            applicability = {
                "wave_id": "1wave",
                "phase_id": phase_id,
                "stage": "review",
                "task_spec_digest": "task",
                "repository_snapshot_digest": "repo",
                "model_id": "model",
                "model_version": "version",
                "tool_configuration_digest": "tools",
            }
            incomplete = {
                key: value
                for key, value in applicability.items()
                if key not in {"wave_id", "phase_id", "stage"}
            }
            rejected = srv.wf_context_efficiency_eval_response(
                root,
                "1wave",
                phase_id,
                mode="register",
                applicability=incomplete,
            )
            self.assertEqual(rejected["status"], "error")
            self.assertIn("incomplete", rejected["data"]["error"])
            mismatched = dict(applicability)
            mismatched.update(
                wave_id="other-wave",
                phase_id="other-phase",
                stage="implement",
            )
            rejected = srv.wf_context_efficiency_eval_response(
                root,
                "1wave",
                phase_id,
                mode="register",
                applicability=mismatched,
            )
            self.assertEqual(rejected["status"], "error")
            self.assertIn("authoritative phase", rejected["data"]["error"])
            registered = srv.wf_context_efficiency_eval_response(
                root,
                "1wave",
                phase_id,
                mode="register",
                applicability=applicability,
            )
            self.assertEqual(registered["status"], "ok")
            pairs = []
            quality = {
                "correctness": 3,
                "completeness": 3,
                "evidence": 3,
                "maintainability": 3,
            }
            for index in range(pair_scorer.MIN_QUALIFYING_PAIRS):
                arm = {
                    "input_tokens": 1000,
                    "output_tokens": 500,
                    "tool_calls": 20,
                    "completed": True,
                    "usage_source": "provider_reported",
                    "quality_scored_blind": True,
                    "quality": quality,
                }
                assisted = dict(arm)
                assisted.update(
                    input_tokens=700, output_tokens=300, tool_calls=9
                )
                pairs.append(
                    {
                        "pair_id": f"pair-{index}",
                        "baseline": arm,
                        "assisted": assisted,
                        "assisted_direct_net": 250,
                    }
                )
            artifact = root / "evaluation.json"
            artifact.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "evaluation_id": "eval-1",
                        "supersedes_evaluation_id": None,
                        "applicability": applicability,
                        "pairs": pairs,
                    }
                ),
                encoding="utf-8",
            )
            attached = srv.wf_context_efficiency_eval_response(
                root,
                "1wave",
                phase_id,
                mode="attach",
                report_path="evaluation.json",
            )
            self.assertEqual(attached["status"], "ok")
            self.assertEqual(
                attached["data"]["scorer"]["matched_pair_residual"], 250
            )

    def test_scaffold_derives_from_scorer_constants_and_gates_hold(self):
        """Wave 1t72b (1t72a) AC-1/AC-2: the scaffold's shape derives from the
        scorer's own canonical constants; the unfilled scaffold is REJECTED by
        the scorer, and the same skeleton genuinely filled attaches cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus("1wave", "review", new_phase=True)
            phase_id = telemetry.focus.phase_id
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 5,
                    "estimated_returned_tokens": 10,
                    "estimated_source_tokens": 265,
                    "estimated_avoided_tokens": 250,
                    "source_files_counted": 1,
                    "source_files_verified": 1,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                    "_source_credits": [
                        {"source_id": "s", "version_id": "v1", "tokens": 265,
                         "classification": "verified", "credit_kind": "content"},
                    ],
                },
                event_id="scaffold-ledger",
            )
            applicability = {
                "wave_id": "1wave", "phase_id": phase_id, "stage": "review",
                "task_spec_digest": "task", "repository_snapshot_digest": "repo",
                "model_id": "model", "model_version": "version",
                "tool_configuration_digest": "tools",
            }
            # Scaffold before register: must fail with guidance.
            early = srv.wf_context_efficiency_eval_response(
                root, "1wave", phase_id, mode="scaffold", report_path="pairs.json"
            )
            self.assertEqual(early["status"], "error")
            self.assertIn("register", early["data"]["error"])
            registered = srv.wf_context_efficiency_eval_response(
                root, "1wave", phase_id, mode="register",
                applicability=applicability,
            )
            self.assertEqual(registered["status"], "ok")
            scaffolded = srv.wf_context_efficiency_eval_response(
                root, "1wave", phase_id, mode="scaffold", report_path="pairs.json"
            )
            self.assertEqual(scaffolded["status"], "ok")
            skeleton = json.loads((root / "pairs.json").read_text(encoding="utf-8"))
            self.assertEqual(skeleton["applicability"], applicability)
            self.assertEqual(len(skeleton["pairs"]), pair_scorer.MIN_QUALIFYING_PAIRS)
            for pair in skeleton["pairs"]:
                self.assertEqual(set(pair), set(pair_scorer.PAIR_KEYS))
                for arm_key in ("baseline", "assisted"):
                    self.assertEqual(set(pair[arm_key]), set(pair_scorer.ARM_KEYS))
                    self.assertEqual(
                        set(pair[arm_key]["quality"]), set(pair_scorer.QUALITY_KEYS)
                    )
            # AC-2 first half: unfilled placeholders never qualify.
            with self.assertRaises(ValueError):
                pair_scorer.score_pairs(skeleton)
            # Refusing to overwrite an existing scaffold.
            again = srv.wf_context_efficiency_eval_response(
                root, "1wave", phase_id, mode="scaffold", report_path="pairs.json"
            )
            self.assertEqual(again["status"], "error")
            # AC-2 second half: genuinely filled, the same skeleton attaches.
            skeleton["evaluation_id"] = "eval-scaffold"
            quality = {k: 3 for k in pair_scorer.QUALITY_KEYS}
            for index, pair in enumerate(skeleton["pairs"]):
                pair["pair_id"] = f"pair-{index}"
                pair["baseline"].update(
                    input_tokens=1000, output_tokens=500, tool_calls=20,
                    completed=True, quality=dict(quality),
                )
                pair["assisted"].update(
                    input_tokens=700, output_tokens=300, tool_calls=9,
                    completed=True, quality=dict(quality),
                )
                pair["assisted_direct_net"] = 250
            (root / "pairs.json").write_text(
                json.dumps(skeleton), encoding="utf-8"
            )
            attached = srv.wf_context_efficiency_eval_response(
                root, "1wave", phase_id, mode="attach", report_path="pairs.json"
            )
            self.assertEqual(attached["status"], "ok")
            self.assertEqual(
                attached["data"]["scorer"]["matched_pair_residual"], 250
            )

    def test_review_evidence_tool_description_names_repeatable_terminal_states(self):
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        self.assertIn("truthful ``not_issue`` /", source)
        self.assertIn("``dont_do_later`` reclassification", source)
        self.assertIn(
            "Repeat same-cycle lane reverifications and later aggregate repair cycles",
            source,
        )

    def test_index_metadata_reader_is_one_bounded_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "state.sqlite"
            conn = sqlite3.connect(db)
            conn.execute(
                "CREATE TABLE build_file_meta("
                "path TEXT PRIMARY KEY, hash TEXT, mtime REAL, size INTEGER, "
                "inode INTEGER, chunks_emitted INTEGER)"
            )
            conn.executemany(
                "INSERT INTO build_file_meta VALUES(?,?,?,?,?,?)",
                [
                    ("a.py", "a", 1.0, 10, 11, 1),
                    ("b.py", "b", 2.0, 20, 22, 1),
                    ("c.py", "c", 3.0, 30, 33, 1),
                ],
            )
            conn.commit()
            conn.close()
            with patch.object(
                index_state_store,
                "open_read_only",
                side_effect=lambda _index_dir: sqlite3.connect(db),
            ):
                rows = index_state_store.read_build_file_meta(
                    Path(tmp), ["b.py", "a.py", "a.py"]
                )
            self.assertEqual(
                rows,
                {
                    "a.py": {"mtime": 1.0, "size": 10, "inode": 11},
                    "b.py": {"mtime": 2.0, "size": 20, "inode": 22},
                },
            )

    def test_retrieval_metric_is_written_through_and_visible_immediately(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            source = root / "src" / "thing.py"
            source.parent.mkdir(parents=True)
            source.write_text("answer = 42\n", encoding="utf-8")
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            core = {
                "status": "ok",
                "data": {
                    "results": [
                        {"path": "src/thing.py", "text": "answer = 42"}
                    ]
                },
            }

            result = srv._record_retrieval_context(
                handler, "code_keyword", core
            )
            state = srv._context_efficiency_state(handler, [])

            metric = result["data"]["context_avoided"]
            self.assertTrue(metric["captured"])
            self.assertEqual(metric["persistence"], "durable")
            self.assertEqual(metric["source_files_counted"], 1)
            self.assertEqual(metric["source_files_verified"], 0)
            self.assertEqual(metric["source_files_estimated"], 1)
            self.assertEqual(state["current_process"]["pending_events"], 0)
            self.assertEqual(state["durable_general"]["calls"], 1)
            self.assertTrue(ce.store_path(root).exists())

    def test_retrieval_rejections_keep_contract_without_buffering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )

            invalid = srv._ensure_no_extra_args(
                "code_keyword", {"unsupported": True}
            )
            rebuilding = srv._index_rebuilding_response(
                "code_search", {"query": "thing"}
            )
            assert invalid is not None
            for response in (invalid, rebuilding):
                metric = response["data"]["context_avoided"]
                self.assertFalse(metric["captured"])
                self.assertEqual(metric["persistence"], "failed")
                self.assertEqual(metric["estimated_avoided_tokens"], 0)

            ordinary_error = {
                "status": "error",
                "data": {"query": ""},
                "diagnostics": [],
            }
            result = srv._record_retrieval_context(
                handler, "code_keyword", ordinary_error
            )
            failure_metric = result["data"]["context_avoided"]
            self.assertTrue(failure_metric["captured"])
            self.assertEqual(failure_metric["persistence"], "durable")
            self.assertEqual(failure_metric["source_files_counted"], 0)
            self.assertEqual(ce.read_general_totals(root)["calls"], 1)

    def test_undurable_event_and_poison_failure_withholds_core_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            logs = root / ".wavefoundry" / "logs"
            logs.parent.mkdir(parents=True)
            logs.write_text("not a directory", encoding="utf-8")
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            result = srv._record_retrieval_context(
                handler,
                "code_keyword",
                {
                    "status": "ok",
                    "data": {"results": []},
                    "diagnostics": [],
                },
                request_arguments={"queries": ["needle"]},
            )
            self.assertEqual(result["status"], "error")
            self.assertEqual(
                result["data"]["error_code"],
                "telemetry_persistence_failed",
            )

    def test_retrieval_exception_poison_or_fatal_is_never_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            core = {
                "status": "ok",
                "data": {"results": []},
                "diagnostics": [],
            }
            telemetry = SimpleNamespace(
                record_retrieval=lambda *_args, **_kwargs: (_ for _ in ()).throw(
                    RuntimeError("forced precommit failure")
                )
            )
            handler = SimpleNamespace(root=root, telemetry=telemetry)
            with patch.object(
                srv.context_efficiency,
                "poison_accounting_gap",
                return_value=True,
            ):
                poisoned = srv._record_retrieval_context(
                    handler, "code_keyword", dict(core)
                )
            self.assertEqual(poisoned["status"], "ok")
            self.assertEqual(
                poisoned["data"]["context_avoided"]["persistence"],
                "poisoned",
            )
            with patch.object(
                srv.context_efficiency,
                "poison_accounting_gap",
                return_value=False,
            ):
                fatal = srv._record_retrieval_context(
                    handler, "code_keyword", dict(core)
                )
            self.assertEqual(fatal["status"], "error")
            self.assertEqual(
                fatal["data"]["error_code"], "telemetry_persistence_failed"
            )

    def test_instrumentation_failure_records_its_reason_in_the_gap(self):
        # Wave 1z2m4: the sentinel names why instrumentation poisoned the store.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            core = {"status": "ok", "data": {"results": []}, "diagnostics": []}
            telemetry = SimpleNamespace(
                record_retrieval=lambda *_args, **_kwargs: (_ for _ in ()).throw(
                    RuntimeError("forced precommit failure")
                )
            )
            handler = SimpleNamespace(root=root, telemetry=telemetry)
            srv._record_retrieval_context(handler, "code_keyword", dict(core))
            reason = ce.read_gap_reason(root)
            self.assertEqual(reason["operation"], "instrumentation")
            self.assertEqual(reason["error_type"], "RuntimeError")
            # Instrumentation exception text can echo response values; it is dropped.
            self.assertEqual(reason["message"], "")
            ce.gap_path(root).unlink()
            with patch.object(
                srv.context_efficiency,
                "retrieval_context_avoided",
                return_value=srv._retrieval_failure_metric(core),
            ):
                srv._record_retrieval_context(
                    SimpleNamespace(root=root, telemetry=ce.ProcessTelemetry(root)),
                    "code_keyword",
                    dict(core),
                )
            self.assertEqual(
                ce.read_gap_reason(root)["message"], "metric_not_captured"
            )

    def test_retrieval_metric_builder_failure_is_poisoned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            handler = SimpleNamespace(
                root=root,
                telemetry=ce.ProcessTelemetry(root),
            )
            core = {
                "status": "ok",
                "data": {"results": []},
                "diagnostics": [],
            }
            failed_metric = srv._retrieval_failure_metric(core)
            with (
                patch.object(
                    srv.context_efficiency,
                    "retrieval_context_avoided",
                    return_value=failed_metric,
                ),
                patch.object(
                    srv.context_efficiency,
                    "poison_accounting_gap",
                    return_value=True,
                ),
            ):
                result = srv._record_retrieval_context(
                    handler, "code_keyword", core
                )
            self.assertEqual(
                result["data"]["context_avoided"]["persistence"],
                "poisoned",
            )

    def test_workflow_exception_poison_or_fatal_is_never_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa lifecycle"
            telemetry = SimpleNamespace(
                record_workflow=lambda *_args, **_kwargs: (_ for _ in ()).throw(
                    RuntimeError("forced workflow precommit failure")
                )
            )
            handler = SimpleNamespace(root=root, telemetry=telemetry)
            core = {
                "status": "ok",
                "data": {"wave_id": wave_id},
                "diagnostics": [],
            }
            with patch.object(
                srv.context_efficiency,
                "poison_accounting_gap",
                return_value=True,
            ):
                poisoned = srv._record_workflow_context(
                    handler,
                    "wf_prepare_wave",
                    wave_id,
                    dict(core),
                    milestone_completed=True,
                )
            self.assertEqual(poisoned["status"], "ok")
            self.assertEqual(
                poisoned["data"]["workflow_instruction_proxy"]["persistence"],
                "poisoned",
            )
            with patch.object(
                srv.context_efficiency,
                "poison_accounting_gap",
                return_value=False,
            ):
                fatal = srv._record_workflow_context(
                    handler,
                    "wf_prepare_wave",
                    wave_id,
                    dict(core),
                    milestone_completed=True,
                )
            self.assertEqual(fatal["status"], "error")
            self.assertEqual(
                fatal["data"]["error_code"], "telemetry_persistence_failed"
            )

    def test_workflow_metric_builder_failure_is_poisoned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            handler = SimpleNamespace(
                root=root,
                telemetry=ce.ProcessTelemetry(root),
            )
            wave_id = "1aaaa lifecycle"
            core = {
                "status": "ok",
                "data": {"wave_id": wave_id},
                "diagnostics": [],
            }
            failed_metric = srv._workflow_failure_metric(core)
            with (
                patch.object(
                    srv.context_efficiency,
                    "workflow_instruction_proxy",
                    return_value=failed_metric,
                ),
                patch.object(
                    srv.context_efficiency,
                    "poison_accounting_gap",
                    return_value=True,
                ),
            ):
                result = srv._record_workflow_context(
                    handler,
                    "wf_prepare_wave",
                    wave_id,
                    core,
                    milestone_completed=True,
                )
            self.assertEqual(
                result["data"]["workflow_instruction_proxy"]["persistence"],
                "poisoned",
            )

    def test_indexed_tool_uses_one_batched_metadata_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            source = root / "src" / "thing.py"
            source.parent.mkdir(parents=True)
            source.write_text("answer = 42\n", encoding="utf-8")
            graph_only = root / "src" / "large-neighbor.py"
            graph_only.write_text("x" * 200_000, encoding="utf-8")
            stat = source.stat()
            calls: list[list[str]] = []

            def read_meta(_index_dir: Path, paths: list[str]):
                calls.append(list(paths))
                return {
                    "src/thing.py": {
                        "mtime": stat.st_mtime,
                        "size": stat.st_size,
                        "inode": stat.st_ino,
                    }
                }

            fake_store = SimpleNamespace(read_build_file_meta=read_meta)
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry()
            )
            core = {
                "status": "ok",
                "data": {
                    "results": [
                        {"path": "src/thing.py", "text": "answer = 42"},
                        {"path": "src/thing.py", "text": "duplicate chunk"},
                    ],
                    "graph_neighbors": [
                        {
                            "source_file": "src/large-neighbor.py",
                            "label": "reference-only",
                        }
                    ],
                },
            }
            with patch.object(srv, "_load_script", return_value=fake_store):
                result = srv._record_retrieval_context(
                    handler,
                    "code_search",
                    core,
                    indexed_epoch_stable=True,
                )

            metric = result["data"]["context_avoided"]
            self.assertEqual(calls, [["src/thing.py"]])
            self.assertEqual(metric["source_files_counted"], 1)
            self.assertEqual(metric["source_files_verified"], 1)
            self.assertEqual(metric["source_files_estimated"], 0)
            self.assertLess(metric["estimated_source_tokens"], 100)

    def test_missing_indexed_source_retains_results_without_source_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            metadata = {
                "src/removed.py": {
                    "mtime": 1.0,
                    "size": 400,
                    "inode": 0,
                }
            }
            fake_store = SimpleNamespace(
                read_build_file_meta=lambda _index_dir, _paths: metadata
            )
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry()
            )
            core = {
                "status": "ok",
                "data": {
                    "results": [
                        {
                            "path": "src/removed.py",
                            "text": "captured indexed chunk",
                        }
                    ]
                },
            }
            with patch.object(srv, "_load_script", return_value=fake_store):
                result = srv._record_retrieval_context(
                    handler,
                    "code_search",
                    core,
                    indexed_epoch_stable=True,
                )

            metric = result["data"]["context_avoided"]
            self.assertEqual(metric["estimated_source_tokens"], 0)
            self.assertEqual(metric["source_files_counted"], 0)
            self.assertEqual(metric["source_files_verified"], 0)
            self.assertEqual(metric["source_files_estimated"], 0)
            self.assertEqual(result["data"]["results"], core["data"]["results"])
            self.assertGreater(metric["estimated_returned_tokens"], 0)
            self.assertNotIn("source_files_unavailable", metric)
            self.assertNotIn("source_files_unmeasured", metric)

    def test_content_source_census_is_explicit_and_graph_metadata_is_inert(self):
        cases = {
            "code_ask": (
                {"citations": [{"path": "a.py", "excerpt": "x"}]},
                ["a.py"],
            ),
            "code_pattern": (
                {"matches": [{"file": "b.py", "text": "match"}]},
                ["b.py"],
            ),
            "code_constants": (
                {"results": [{"file": "c.py", "value": 0}]},
                ["c.py"],
            ),
            "code_read": ({"path": "d.py", "content": ""}, ["d.py"]),
            "code_hover": (
                {"file": "hv.py", "symbol": {"name": "f", "kind": "function"}},
                ["hv.py"],
            ),
            "code_outline": (
                {"file": "e.py", "symbols": [{"name": "E"}]},
                ["e.py"],
            ),
            "code_definition": (
                {"definitions": [{"path": "f.py", "snippet": "def f"}]},
                ["f.py"],
            ),
            "code_references": (
                {"references": [{"path": "g.py", "snippet": "f()"}]},
                ["g.py"],
            ),
            "code_callhierarchy": (
                {
                    "definition_file": "metadata-only.py",
                    "context": [{"source_file": "context-only.py"}],
                    "outgoing": [
                        {"file": "callee.py", "snippet": None,
                         "call_site": {"file": "caller.py", "line": 32, "snippet": "helper()"}},
                        {"file": "null-site.py", "call_site": None},
                        {"file": "empty-site.py", "call_site": {"file": "empty.py", "snippet": ""}},
                        {"file": "external", "call_site": {"file": "external", "snippet": "x"}},
                        {"file": "malformed.py", "call_site": "wrong shape"},
                    ],
                    "incoming": [
                        {"file": "h.py", "snippet": "caller()"},
                        {"file": "no-snippet.py", "snippet": None},
                    ],
                },
                ["caller.py", "h.py"],
            ),
            "code_commit_provenance": (
                {
                    "provenance": [
                        {"path": "wave.md", "rationale": "why"},
                        {"path": "change.md", "excerpt": "decision"},
                        {"path": "empty.md", "relevance": "wave_level"},
                    ]
                },
                ["change.md", "wave.md"],
            ),
        }
        for tool_name, (data, expected) in cases.items():
            with self.subTest(tool=tool_name):
                data["graph_neighbors"] = [
                    {"source_file": "graph-only.py", "path": "also-graph.py"}
                ]
                self.assertEqual(
                    srv._context_source_paths(
                        tool_name, {"status": "ok", "data": data}
                    ),
                    expected,
                )

    def test_structural_source_census_uses_only_documented_fields(self):
        cases = {
            "code_dependencies": (
                {"path": "seed.py", "dependencies": [{"path": "ignored.py"}]},
                ["seed.py"],
            ),
            "code_impact": (
                {
                    "path": "seed.py",
                    "importers": [{"file": "importer.py"}],
                    "affected": [{"source_file": "affected.py"}],
                    "graph_neighbors": [{"source_file": "ignored.py"}],
                },
                ["affected.py", "importer.py", "seed.py"],
            ),
            "code_callgraph": (
                {
                    "nodes": [{"source_file": "caller.py"}],
                    "edges": [{"source_file": "ignored.py"}],
                },
                ["caller.py"],
            ),
            "code_graph_path": (
                {
                    "path_nodes": [{"source_file": "path.py"}],
                    "nodes": [{"source_file": "ignored.py"}],
                },
                ["path.py"],
            ),
            "code_graph_community": (
                {
                    "nodes": [{"source_file": "community.py"}],
                    "members": [{"source_file": "ignored.py"}],
                },
                ["community.py"],
            ),
            "code_risk_score": (
                {
                    "results": [
                        {"source_file": "risky.py", "score": 0.9},
                        {"source_file": "also.py", "score": 0.4},
                    ],
                    "scope": "ignored-scope",
                },
                ["also.py", "risky.py"],
            ),
        }
        for tool_name, (data, expected) in cases.items():
            with self.subTest(tool=tool_name):
                self.assertEqual(
                    srv._context_structural_paths(
                        tool_name, {"status": "ok", "data": data}
                    ),
                    expected,
                )

    def test_mutating_boundary_flushes_general_and_projects_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa context-telemetry"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: planned\n\n## Notes\n\nkeep-me\n",
                encoding="utf-8",
            )
            prompt = root / vocabulary_profile.prompt_doc("prepare-wave")  # the profile's path (2134q)
            prompt.parent.mkdir(parents=True)
            prompt.write_text("prepare instructions " * 200, encoding="utf-8")
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            handler.telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 5,
                    "estimated_source_tokens": 105,
                    "estimated_avoided_tokens": 99,
                    "source_files_counted": 1,
                    "source_files_verified": 1,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                    "_source_credits": [
                        {
                            "source_id": "general-source",
                            "version_id": "v1",
                            "tokens": 105,
                            "classification": "verified",
                            "credit_kind": "content",
                        }
                    ],
                }
            )
            core = {
                "status": "ok",
                "data": {"wave_id": wave_id, "mode": "ready"},
                "diagnostics": [],
            }

            result = srv._lifecycle_context_result(
                handler,
                "wf_prepare_wave",
                wave_id,
                core,
                focus_stage="plan",
                flush=True,
                transfer_general=True,
            )

            proxy = result["data"]["workflow_instruction_proxy"]
            self.assertTrue(proxy["credited"])
            self.assertEqual(proxy["persistence"], "durable")
            snapshot = ce.read_wave_snapshot(root, wave_id)
            self.assertEqual(
                snapshot["stages"]["plan"]["content_source_credit"], 105
            )
            # 1t3ld: the adopted general event and the prepare-tool proxy event
            # now share the single canonical `plan` stage.
            self.assertEqual(snapshot["stages"]["plan"]["calls"], 2)
            second_core = {
                "status": "ok",
                "data": {"wave_id": wave_id, "mode": "ready"},
                "diagnostics": [],
            }
            second_result = srv._lifecycle_context_result(
                handler,
                "wf_prepare_wave",
                wave_id,
                second_core,
                focus_stage="plan",
                credit=True,
                flush=True,
            )
            second_proxy = second_result["data"]["workflow_instruction_proxy"]
            self.assertTrue(second_proxy["credited"])
            self.assertNotEqual(
                second_proxy["invocation_id"], proxy["invocation_id"]
            )
            snapshot = ce.read_wave_snapshot(root, wave_id)
            self.assertEqual(snapshot["stages"]["plan"]["calls"], 3)
            rendered = wave_md.read_text(encoding="utf-8")
            self.assertIn("keep-me", rendered)
            self.assertIn("## Context Efficiency", rendered)
            self.assertNotIn("Combined savings", rendered)
            self.assertIn("| **Total** | **3** |", rendered)
            self.assertFalse(snapshot["pending"])

    def test_dry_run_and_incomplete_review_set_focus_without_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa lifecycle-credit"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f"{_TITLE}\n", encoding="utf-8")
            prompt = root / vocabulary_profile.prompt_doc("prepare-wave")  # the profile's path (2134q)
            prompt.parent.mkdir(parents=True)
            prompt.write_text("prepare " * 100, encoding="utf-8")
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            dry = {
                "status": "dry_run",
                "data": {"wave_id": wave_id, "mode": "dry_run"},
                "diagnostics": [],
            }
            result = srv._lifecycle_context_result(
                handler,
                "wf_prepare_wave",
                wave_id,
                dry,
                focus_stage="plan",
                credit=False,
                flush=False,
            )
            self.assertEqual(handler.telemetry.focus.stage, "plan")
            proxy = result["data"]["workflow_instruction_proxy"]
            self.assertTrue(proxy["captured"])
            self.assertEqual(proxy["prompt_surface_tokens"], 0)
            self.assertEqual(proxy["persistence"], "durable")
            self.assertEqual(
                ce.read_wave_snapshot(root, wave_id)["stages"]["plan"][
                    "calls"
                ],
                1,
            )

            incomplete = {
                "status": "ok",
                "data": {
                    "phase": "implementation",
                    "lint_passed": True,
                    "lane_results": [
                        {"lane": "operator", "recorded_signoff": False}
                    ],
                    "council_results": [],
                },
            }
            complete = {
                "status": "ok",
                "data": {
                    "phase": "implementation",
                    "lint_passed": True,
                    "lane_results": [
                        {"lane": "operator", "recorded_signoff": True}
                    ],
                    "council_results": [
                        {
                            "signoff_key": "wave-council-delivery",
                            "recorded_signoff": True,
                        }
                    ],
                },
            }
            self.assertFalse(srv._implementation_review_complete(incomplete))
            self.assertTrue(srv._implementation_review_complete(complete))

    def test_failed_mutating_lifecycle_does_not_transfer_general(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa failed"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: planned\n", encoding="utf-8"
            )
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            handler.telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 10,
                    "estimated_avoided_tokens": 8,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="general",
            )
            failed = {
                "status": "error",
                "data": {"wave_id": wave_id, "failed": True},
                "diagnostics": [],
            }
            srv._lifecycle_context_result(
                handler,
                "wf_prepare_wave",
                wave_id,
                failed,
                focus_stage="plan",
                credit=False,
                flush=True,
                transfer_general=True,
            )
            self.assertEqual(
                ce.read_general_totals(root, handler.telemetry.producer_id)[
                    "calls"
                ],
                1,
            )
            # 1t3ld: the failed call's own proxy event lands in `plan`; the
            # unattributed general event must NOT have been transferred, so the
            # stage holds exactly one call.
            self.assertEqual(
                ce.read_wave_snapshot(root, wave_id)["stages"]["plan"]["calls"], 1
            )
            handler.telemetry.close()

    def test_incomplete_error_review_still_sets_review_focus_without_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa review-focus"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f"{_TITLE}\n", encoding="utf-8")
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            response = {
                "status": "error",
                "data": {
                    "wave_id": wave_id,
                    "phase": "implementation",
                    "lane_results": [
                        {"lane": "qa-reviewer", "recorded_signoff": False}
                    ],
                },
                "diagnostics": [],
            }
            result = srv._lifecycle_context_result(
                handler,
                "wf_review_wave",
                wave_id,
                response,
                focus_stage="review",
                credit=False,
                flush=False,
            )
            self.assertEqual(handler.telemetry.focus.stage, "review")
            proxy = result["data"]["workflow_instruction_proxy"]
            self.assertEqual(proxy["prompt_surface_tokens"], 0)
            self.assertEqual(proxy["persistence"], "durable")

    def test_implementation_review_that_ran_publishes_checkpoint(self):
        """Wave 1t3ek (1t22z) AC-1/AC-2: an implementation-phase review that RAN
        (structured lane summary present) publishes the checkpoint even when its
        status is error with pending signoffs — the normal pre-close state."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa review-flush"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n", encoding="utf-8"
            )
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            handler.telemetry.set_focus(wave_id, "implement", new_phase=True)
            handler.telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 2,
                    "estimated_returned_tokens": 5,
                    "estimated_source_tokens": 100,
                    "estimated_avoided_tokens": 93,
                    "source_files_counted": 1,
                    "source_files_verified": 1,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                    "_source_credits": [
                        {
                            "source_id": "impl-src",
                            "version_id": "v1",
                            "tokens": 100,
                            "classification": "verified",
                            "credit_kind": "content",
                        }
                    ],
                },
                event_id="impl-work",
            )
            response = {
                "status": "error",
                "data": {
                    "wave_id": wave_id,
                    "phase": "implementation",
                    "lane_results": [
                        {"lane": "operator", "recorded_signoff": False}
                    ],
                },
                "diagnostics": [],
            }
            before_events = (wave_md.parent / "events.jsonl")
            result = srv._lifecycle_context_result(
                handler,
                "wf_review_wave",
                wave_id,
                response,
                focus_stage="review",
                credit=False,
                flush=True,
            )
            rendered = wave_md.read_text(encoding="utf-8")
            self.assertIn("## Context Efficiency", rendered)
            self.assertIn("| implement |", rendered)
            self.assertEqual(
                result["data"]["context_efficiency_persistence"]["projection"],
                "published",
            )
            # AC-3: no wave-state mutation beyond the checkpoint blocks.
            self.assertIn("Status: implementing", rendered)
            self.assertFalse(before_events.exists())
            handler.telemetry.close()

    def test_review_that_could_not_run_does_not_publish(self):
        """Wave 1t3ek (1t22z) AC-2: an error response with no structured lane
        summary (review never ran) publishes nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa review-norun"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: implementing\n", encoding="utf-8"
            )
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            response = {
                "status": "error",
                "data": {"wave_id": wave_id},
                "diagnostics": [],
            }
            srv._lifecycle_context_result(
                handler,
                "wf_review_wave",
                wave_id,
                response,
                focus_stage="review",
                credit=False,
                flush=True,
            )
            self.assertNotIn(
                "## Context Efficiency", wave_md.read_text(encoding="utf-8")
            )
            handler.telemetry.close()

    def test_review_registration_flushes_only_implementation_phase(self):
        """Wave 1t3ek (1t22z): the wf_review_wave registration passes
        flush=is_implementation_phase — prepare-phase reviews stay
        non-publishing. Verified structurally against the registration source.

        The window is delimited by the end of the registration call rather than
        a fixed character count: a byte budget silently stops covering the
        assertions it names as soon as anyone adds a comment, which is exactly
        how it broke.

        The derivation itself is pinned to the RESOLVED phase. Pinning the raw
        argument, as this test previously did, pinned a defect: `phase='delivery'`
        is an accepted alias, so deriving from the caller's spelling returned a
        fully green review while publishing nothing, with no diagnostic.
        """
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        idx = source.index('_ensure_no_extra_args("wf_review_wave"')
        end = source.index("focus_stage=\"review\"", idx)
        end = source.index("\n        )", end)
        window = source[idx:end]
        self.assertIn("flush=is_implementation_phase", window)
        self.assertIn("transfer_general=is_implementation_phase", window)
        self.assertIn('_context_data(result).get("phase")', window)
        # Pin the COMPARISON, not just the source of the value. Asserting only
        # that the resolved phase is read leaves the predicate unpinned, so
        # `is not None` or `!= "prepare"` both satisfy the rest of this test
        # while making every prepare-phase review publish the implement-stage
        # accumulation — the exact wave 1t3ek regression this test exists to
        # prevent. The original assertion caught that; its replacement must too.
        self.assertIn('== "implementation"', window)
        self.assertNotIn(
            'is_implementation_phase = (phase or "").strip().lower()',
            window,
            "the wrapper is deriving the phase from the caller's raw spelling, "
            "which silently defeats the accepted `delivery`/`readiness` aliases",
        )

    def _posture_repo(self, tmp, *, wave_id="1aaaa posture-wave"):
        root = Path(tmp)
        _repo(root)
        wave_md = _waves_dir(root) / wave_id / _RECORD
        wave_md.parent.mkdir(parents=True)
        wave_md.write_text(
            f"{_TITLE}\n\nStatus: implementing\n\n"
            "## Review Evidence\n\n- operator-signoff: approved\n",
            encoding="utf-8",
        )
        return root, wave_id, wave_md

    def test_retrieval_posture_directive_is_self_contained(self):
        """Wave 1t3ek (1t230) AC-1: the activation envelope carries the rule,
        the Gapfill escape hatch, and the advisory it clears. Wave 1t69a AC-1:
        the rule's scope names repair/reverification work inside review cycles
        and briefed subagents, with executed probes staying shell work."""
        directive = srv._RETRIEVAL_POSTURE_DIRECTIVE
        self.assertIn("code_*", directive)
        self.assertIn("Gapfill:", directive)
        self.assertIn("retrieval_posture_gap", directive)
        self.assertIn("repair and reverification work inside review cycles", directive)
        self.assertIn("subagent briefed for investigation or verification", directive)
        self.assertIn("executed probes", directive)
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        activation = next(node for node in ast.parse(source).body
                          if isinstance(node, ast.FunctionDef) and node.name == "wf_implement_wave_response")
        self.assertIn(
            '"retrieval_posture": _RETRIEVAL_POSTURE_DIRECTIVE',
            ast.get_source_segment(source, activation),
        )

    def test_retrieval_posture_gap_fires_on_zero_retrieval_with_footprint(self):
        """Wave 1t3ek (1t230) AC-2: zero implement-stage retrieval + non-trivial
        footprint fires the advisory at implementation review without changing
        the review status computation."""
        with tempfile.TemporaryDirectory() as tmp:
            root, wave_id, wave_md = self._posture_repo(tmp)
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)
            telemetry.close()  # store exists; zero retrieval events recorded
            srv._FOOTPRINT_PROVIDER = lambda _root: 12
            try:
                with patch.object(srv, "run_validate", return_value={"passed": True, "errors": [], "warnings": [], "output": ""}):
                    result = srv.wf_review_wave_response(root, wave_id, phase="implementation")
            finally:
                srv._FOOTPRINT_PROVIDER = None
            codes = [d.get("code") for d in result.get("diagnostics", [])]
            self.assertIn("retrieval_posture_gap", codes)
            gap = result["data"]["retrieval_posture_gap"]
            self.assertEqual(gap["implement_stage_retrieval_calls"], 0)
            self.assertEqual(gap["changed_non_docs_files"], 12)

    def test_retrieval_posture_gap_cleared_by_gapfill_and_by_retrieval(self):
        """Wave 1t3ek (1t230) AC-3: a recorded Gapfill entry clears the advisory;
        healthy retrieval or a trivial footprint never fires it."""
        with tempfile.TemporaryDirectory() as tmp:
            root, wave_id, wave_md = self._posture_repo(tmp)
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)
            telemetry.close()
            # Gapfill note clears it.
            (wave_md.parent / "notes.md").write_text(
                "## Progress Log\n\nGapfill: bulk-mechanical rename; scripted edits were the right instrument.\n",
                encoding="utf-8",
            )
            srv._FOOTPRINT_PROVIDER = lambda _root: 12
            try:
                self.assertIsNone(srv._retrieval_posture_gap(root, wave_md))
                # Trivial footprint never fires, even without the note.
                (wave_md.parent / "notes.md").unlink()
                srv._FOOTPRINT_PROVIDER = lambda _root: 2
                self.assertIsNone(srv._retrieval_posture_gap(root, wave_md))
            finally:
                srv._FOOTPRINT_PROVIDER = None

    def test_retrieval_posture_gap_silent_without_store(self):
        """Wave 1t3ek (1t230): sensor stays silent when the store is absent
        (missing data must not fire the advisory)."""
        with tempfile.TemporaryDirectory() as tmp:
            root, wave_id, wave_md = self._posture_repo(tmp)
            srv._FOOTPRINT_PROVIDER = lambda _root: 50
            try:
                self.assertIsNone(srv._retrieval_posture_gap(root, wave_md))
            finally:
                srv._FOOTPRINT_PROVIDER = None

    def test_retrieval_posture_thresholds_configurable(self):
        """Wave 1t3ek (1t230) AC-5: workflow-config sensors.retrieval_posture
        overrides the conservative defaults."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self.assertEqual(srv._retrieval_posture_thresholds(root), (0, 5))
            cfg_path = root / "docs" / "workflow-config.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg["sensors"] = {"retrieval_posture": {"max_retrieval_calls": 2, "min_changed_files": 10}}
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
            self.assertEqual(srv._retrieval_posture_thresholds(root), (2, 10))

    def test_implementation_review_reports_implement_stage_telemetry(self):
        """Wave 1t3ek (1t230) AC-4: the implementation-phase review response
        carries the implement-stage totals and retrieval-call count."""
        with tempfile.TemporaryDirectory() as tmp:
            root, wave_id, wave_md = self._posture_repo(tmp)
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 3,
                    "estimated_returned_tokens": 7,
                    "estimated_source_tokens": 90,
                    "estimated_avoided_tokens": 80,
                    "source_files_counted": 1,
                    "source_files_verified": 1,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                    "_source_credits": [
                        {
                            "source_id": "posture-src",
                            "version_id": "v1",
                            "tokens": 90,
                            "classification": "verified",
                            "credit_kind": "content",
                        }
                    ],
                },
                # 1t67p: the sensor counts the code-retrieval census, so the
                # fixture names a census tool like the real instrumentation.
                tool_name="code_read",
                event_id="posture-work",
            )
            telemetry.close()
            srv._FOOTPRINT_PROVIDER = lambda _root: 12
            try:
                with patch.object(srv, "run_validate", return_value={"passed": True, "errors": [], "warnings": [], "output": ""}):
                    result = srv.wf_review_wave_response(root, wave_id, phase="implementation")
            finally:
                srv._FOOTPRINT_PROVIDER = None
            summary = result["data"]["implement_stage_telemetry"]
            self.assertEqual(summary["retrieval_calls"], 1)
            self.assertEqual(summary["stage_totals"].get("calls"), 1)
            codes = [d.get("code") for d in result.get("diagnostics", [])]
            self.assertNotIn("retrieval_posture_gap", codes)

    def _wrapped_registry(self, root, tool_name, fn):
        """Install fn into a fake FastMCP registry and run the 1t3s7 cost
        wrapping pass against it."""
        class _Tool:
            pass
        class _TM:
            pass
        class _MCP:
            pass
        tool = _Tool(); tool.fn = fn
        tm = _TM(); tm._tools = {tool_name: tool}
        mcp = _MCP(); mcp._tool_manager = tm
        handler = SimpleNamespace(root=root, telemetry=ce.ProcessTelemetry(root))
        srv._wrap_first_party_tool_costs(mcp, lambda: handler)
        return tool.fn, handler

    def test_review_evidence_explicit_wave_attribution_is_targeted_and_sealed_safe(self):
        """The registered wrapper follows the resolved review-evidence target
        across plan/implement/review while preserving ambient focus. A sealed
        target redirects to general without changing its frozen snapshot."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            target = "1aaaa target-wave"
            ambient_wave = "1aaab ambient-wave"
            target_dir = _waves_dir(root) / target
            ambient_dir = _waves_dir(root) / ambient_wave
            target_dir.mkdir(parents=True)
            ambient_dir.mkdir(parents=True)
            target_md = target_dir / _RECORD
            target_md.write_text(
                f"{_TITLE}\n\n{_CONTAINER} ID: {target}\nStatus: planned\n",
                encoding="utf-8",
            )
            events_path = target_dir / "events.jsonl"
            events_path.write_text('{"seed":1}\n', encoding="utf-8")
            (ambient_dir / _RECORD).write_text(
                f"{_TITLE}\n\n{_CONTAINER} ID: {ambient_wave}\nStatus: implementing\n",
                encoding="utf-8",
            )
            calls = {"n": 0}

            def fake_tool(wave_id=target, kwargs=None):
                calls["n"] += 1
                return {
                    "status": "ok",
                    "data": {
                        "mode": "create",
                        "replayed": False,
                        "wave_id": wave_id,
                        "appended_records": [
                            {
                                "request_digest": f"target-{calls['n']}",
                                "body": "x" * 400,
                            }
                        ],
                        "events_path": (
                            f"{_WAVES_REL}/{target}/events.jsonl"
                        ),
                        "path": f"{_WAVES_REL}/{target}/{_RECORD}",
                    },
                }

            wrapped, handler = self._wrapped_registry(
                root, "wf_review_event", fake_tool
            )
            handler.telemetry.set_focus(
                ambient_wave, "implement", new_phase=True
            )
            ambient = handler.telemetry.focus

            wrapped(wave_id=target)
            self.assertEqual(handler.telemetry.focus, ambient)

            target_md.write_text(
                f"{_TITLE}\n\n{_CONTAINER} ID: {target}\nStatus: paused\n",
                encoding="utf-8",
            )
            wrapped(wave_id=target)

            target_md.write_text(
                f"{_TITLE}\n\n{_CONTAINER} ID: {target}\nStatus: implementing\n",
                encoding="utf-8",
            )
            wrapped(wave_id=target)
            events_path.write_text(
                json.dumps(
                    {
                        "record_type": "review_run",
                        "run_kind": "initial_delivery",
                    },
                    separators=(",", ":"),
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            wrapped(wave_id=target)

            handler.telemetry.record_tool_cost(
                "wf_validate_docs",
                request_tokens=1,
                response_tokens=1,
                event_id="ambient-after-target",
            )
            self.assertEqual(handler.telemetry.focus, ambient)

            conn = sqlite3.connect(ce.store_path(root))
            target_rows = [
                tuple(row)
                for row in conn.execute(
                    "SELECT stage,derived_artifact_tokens FROM telemetry_event "
                    "WHERE tool_name='wf_review_event' AND wave_id=? "
                    "ORDER BY created_at",
                    (target,),
                )
            ]
            ambient_row = conn.execute(
                "SELECT wave_id,stage,phase_id FROM telemetry_event "
                "WHERE event_id='ambient-after-target'"
            ).fetchone()
            credited_stages = {
                row[0]
                for row in conn.execute(
                    "SELECT DISTINCT stage FROM source_credit WHERE wave_key=?",
                    (target,),
                )
            }
            conn.close()
            self.assertEqual(
                [row[0] for row in target_rows],
                ["plan", "plan", "implement", "review"],
            )
            self.assertTrue(
                all(row[1] > 0 for row in target_rows), target_rows
            )
            self.assertEqual(
                credited_stages, {"plan", "implement", "review"}
            )
            self.assertEqual(
                ambient_row, (ambient_wave, "implement", ambient.phase_id)
            )

            snapshot = ce.read_wave_snapshot(root, target)
            published = dict(snapshot)
            published["pending"] = False
            generation = int(snapshot["generation"])
            self.assertTrue(
                ce.mark_checkpoint_published(
                    root,
                    target,
                    published,
                    expected_generation=generation,
                    seal=True,
                )
            )
            self.assertTrue(
                ce.compact_published_wave(
                    root, target, expected_generation=generation
                )
            )
            frozen = ce.read_wave_snapshot(root, target)
            target_md.write_text(
                f"{_TITLE}\n\n{_CONTAINER} ID: {target}\nStatus: closed\n",
                encoding="utf-8",
            )
            wrapped(wave_id=target)
            self.assertEqual(ce.read_wave_snapshot(root, target), frozen)
            self.assertEqual(
                ce.read_general_totals(root, handler.telemetry.producer_id)["calls"],
                1,
            )
            self.assertEqual(handler.telemetry.focus, ambient)
            handler.telemetry.close()

    def test_targeted_review_evidence_reuses_latest_target_stage_phase(self):
        """Ambient and targeted paths share one source-credit key for the same
        durable target phase."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            target = "1aaaa target-wave"
            ambient_wave = "1aaab ambient-wave"
            target_dir = _waves_dir(root) / target
            ambient_dir = _waves_dir(root) / ambient_wave
            target_dir.mkdir(parents=True)
            ambient_dir.mkdir(parents=True)
            (target_dir / _RECORD).write_text(
                f"{_TITLE}\n\n{_CONTAINER} ID: {target}\nStatus: implementing\n",
                encoding="utf-8",
            )
            events_path = target_dir / "events.jsonl"
            events_path.write_text('{"seed":1}\n', encoding="utf-8")
            (ambient_dir / _RECORD).write_text(
                f"{_TITLE}\n\n{_CONTAINER} ID: {ambient_wave}\nStatus: implementing\n",
                encoding="utf-8",
            )
            calls = {"n": 0}

            def fake_tool(wave_id=target, kwargs=None):
                calls["n"] += 1
                return {
                    "status": "ok",
                    "data": {
                        "mode": "create",
                        "replayed": False,
                        "wave_id": wave_id,
                        "appended_records": [
                            {
                                "request_digest": f"phase-dedup-{calls['n']}",
                                "body": "x" * 400,
                            }
                        ],
                        "events_path": f"{_WAVES_REL}/{target}/events.jsonl",
                    },
                }

            wrapped, handler = self._wrapped_registry(
                root, "wf_review_event", fake_tool
            )
            handler.telemetry.set_focus(target, "implement", new_phase=True)
            target_phase = handler.telemetry.focus.phase_id
            wrapped(wave_id=target)

            handler.telemetry.set_focus(
                ambient_wave, "implement", new_phase=True
            )
            ambient = handler.telemetry.focus
            wrapped(wave_id=target)
            self.assertEqual(handler.telemetry.focus, ambient)

            conn = sqlite3.connect(ce.store_path(root))
            event_phases = [
                row[0]
                for row in conn.execute(
                    "SELECT phase_id FROM telemetry_event "
                    "WHERE tool_name='wf_review_event' AND wave_id=? "
                    "ORDER BY created_at",
                    (target,),
                )
            ]
            source_rows = conn.execute(
                "SELECT COUNT(*),MIN(phase_id),MAX(phase_id) "
                "FROM source_credit WHERE wave_key=? AND stage='implement'",
                (target,),
            ).fetchone()
            conn.close()
            handler.telemetry.close()

            self.assertEqual(event_phases, [target_phase, target_phase])
            self.assertEqual(source_rows, (1, target_phase, target_phase))

    def test_review_evidence_artifact_credit_and_replay_dedup(self):
        """Wave 1t3ek (1t3s7) AC-1/AC-2: a create-mode wf_review_event result
        credits the derived persisted records minus the caller request, and an
        identical replay derives nothing new."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            records = [{"record_type": "executable_evidence", "request_digest": "d1", "derived": "x" * 400}]
            canned = {"status": "ok", "data": {"mode": "create", "replayed": False, "appended_records": records}}
            def fake_tool(wave_id="1aaaa w", kwargs=None):
                return canned
            wrapped, handler = self._wrapped_registry(root, "wf_review_event", fake_tool)
            wrapped(wave_id="1aaaa w")
            wrapped(wave_id="1aaaa w")  # replay: same artifact event id
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            rows = conn.execute(
                "SELECT event_id, derived_artifact_tokens, request_tokens FROM telemetry_event "
                "WHERE tool_name='wf_review_event'"
            ).fetchall()
            conn.close()
            self.assertEqual(len(rows), 1)
            event_id, artifact, request = rows[0]
            self.assertEqual(event_id, "artifact:d1")
            expected_records = ce.estimate_tokens_utf8(json.dumps(records, sort_keys=True, default=str))
            self.assertEqual(artifact, max(0, expected_records - request))
            self.assertGreater(artifact, 0)

    def test_uninstrumented_tool_records_debit_only(self):
        """Wave 1t3ek (1t3s7) AC-3: a tool without an extractor records
        request/response debits and zero credit."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            def fake_tool(kwargs=None):
                return {"status": "ok", "data": {"passed": True}}
            wrapped, handler = self._wrapped_registry(root, "wf_validate_docs", fake_tool)
            wrapped()
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            row = conn.execute(
                "SELECT derived_artifact_tokens, response_tokens FROM telemetry_event "
                "WHERE tool_name='wf_validate_docs'"
            ).fetchone()
            conn.close()
            self.assertEqual(row[0], 0)
            self.assertGreater(row[1], 0)

    def test_scaffold_artifact_credit_without_prompt_double_count(self):
        """Wave 1t3ek (1t3s7) AC-4: a wf_new_* result credits the generated
        document body with no workflow prompt credit involved."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            doc = root / "docs" / "plans" / "1x-bug sample.md"
            doc.parent.mkdir(parents=True, exist_ok=True)
            doc.write_text("y" * 800, encoding="utf-8")
            def fake_tool(slug="sample", kwargs=None):
                return {"status": "ok", "data": {"path": "docs/plans/1x-bug sample.md"}}
            wrapped, handler = self._wrapped_registry(root, "wf_new_bug", fake_tool)
            wrapped(slug="sample")
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            row = conn.execute(
                "SELECT derived_artifact_tokens, workflow_prompt_tokens FROM telemetry_event "
                "WHERE tool_name='wf_new_bug'"
            ).fetchone()
            conn.close()
            self.assertGreater(row[0], 150)
            self.assertEqual(row[1], 0)

    def test_lifecycle_and_retrieval_tools_are_exempt_from_wrapping(self):
        """Wave 1t3ek (1t3s7): already-instrumented tools keep their original
        functions (no double accounting)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            def fake_tool(kwargs=None):
                return {"status": "ok", "data": {}}
            wrapped, handler = self._wrapped_registry(root, "wf_close_wave", fake_tool)
            self.assertIs(wrapped, fake_tool)
            wrapped2, handler2 = self._wrapped_registry(root, "code_read", fake_tool)
            self.assertIs(wrapped2, fake_tool)
            # 1t15a: newly native-instrumented code tools joined the exempt set.
            wrapped3, handler3 = self._wrapped_registry(root, "code_hover", fake_tool)
            self.assertIs(wrapped3, fake_tool)
            wrapped4, handler4 = self._wrapped_registry(root, "code_risk_score", fake_tool)
            self.assertIs(wrapped4, fake_tool)
            handler.telemetry.close(); handler2.telemetry.close()
            handler3.telemetry.close(); handler4.telemetry.close()

    def test_review_evidence_state_file_source_credit_with_dedup(self):
        """Wave 1t3ek (1t2zq) AC-1/AC-2: a committed create credits the ledger
        and wave record as verified content sources, once per file version; a
        grown ledger earns a fresh credit."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa credit-wave"
            wave_dir = _waves_dir(root) / wave_id
            wave_dir.mkdir(parents=True)
            (wave_dir / _RECORD).write_text(f"{_TITLE}\n\nStatus: implementing\n" + "w" * 400, encoding="utf-8")
            events = wave_dir / "events.jsonl"
            events.write_text('{"seed": 1}\n' + "e" * 400 + "\n", encoding="utf-8")
            canned = {"status": "ok", "data": {
                "mode": "create", "replayed": False,
                "appended_records": [{"request_digest": "s1", "body": "x" * 200}],
                "events_path": f"{_WAVES_REL}/{wave_id}/events.jsonl",
                "path": f"{_WAVES_REL}/{wave_id}/{_RECORD}",
            }}
            calls = {"n": 0}
            def fake_tool(wave_id="w", kwargs=None):
                calls["n"] += 1
                out = json.loads(json.dumps(canned))
                out["data"]["appended_records"][0]["request_digest"] = f"s{calls['n']}"
                return out
            wrapped, handler = self._wrapped_registry(root, "wf_review_event", fake_tool)
            handler.telemetry.set_focus(wave_id, "review", new_phase=True)
            wrapped(wave_id=wave_id)
            # Second call, files unchanged: source credits dedupe to zero new rows.
            wrapped(wave_id=wave_id)
            # Ledger grows: a new version earns a fresh credit.
            events.write_text(events.read_text(encoding="utf-8") + "g" * 800 + "\n", encoding="utf-8")
            wrapped(wave_id=wave_id)
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            rows = conn.execute(
                "SELECT source_id, version_id, tokens, credit_kind FROM source_credit "
                "WHERE wave_key=? ORDER BY tokens",
                (wave_id,),
            ).fetchall()
            conn.close()
            # wave.md once + events.jsonl v1 once + events.jsonl v2 once = 3 rows,
            # with two distinct versions sharing the ledger's source_id.
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r[3] == "content" for r in rows))
            by_source = {}
            for source_id, version_id, tokens, _ in rows:
                by_source.setdefault(source_id, set()).add(version_id)
            self.assertEqual(sorted(len(v) for v in by_source.values()), [1, 2])

    def test_no_read_tools_credit_no_sources(self):
        """Wave 1t3ek (1t2zq) AC-3/AC-4: memory_add and wf_new_* credit no
        sources; unresolvable paths credit nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            def add_tool(kwargs=None):
                return {"status": "ok", "data": {"written": True, "record": {"path": "/outside/etc/passwd"}}}
            wrapped, handler = self._wrapped_registry(root, "memory_add", add_tool)
            wrapped()
            def validate_tool(kwargs=None):
                return {"status": "ok", "data": {"record": {"path": "../escape.md"}}}
            wrapped2, handler2 = self._wrapped_registry(root, "memory_validate", validate_tool)
            wrapped2()
            handler.telemetry.close(); handler2.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            count = conn.execute("SELECT COUNT(*) FROM source_credit").fetchone()[0]
            conn.close()
            self.assertEqual(count, 0)

    def test_code_hover_census_matches_canonical_producer(self):
        """Wave 1t3ek (1t15a, live-caught): the hover envelope names its file
        under "file", not "path" — the census must credit the canonical
        builder's real output, not a hand-modeled shape."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "mod.py"
            src.write_text("def f():\n    \"\"\"doc\"\"\"\n    return 1\n", encoding="utf-8")
            response = srv.code_hover_response(root, "mod.py", 1)
            self.assertEqual(response.get("status"), "ok")
            self.assertEqual(
                srv._context_source_paths("code_hover", response), ["mod.py"]
            )

    def test_get_change_credits_only_conveyed_content(self):
        """Wave 1t3ek (1t15a) AC-2: wf_get_spec credits exactly the
        specs whose content the response conveys — the single spec and
        untruncated bulk rows — never truncated or content-less rows, and a
        replay with unchanged files dedupes to zero new credits."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa get-change"
            plans = root / "docs" / "plans"
            plans.mkdir(parents=True, exist_ok=True)
            (plans / "1x1-enh full.md").write_text("f" * 600, encoding="utf-8")
            (plans / "1x2-enh capped.md").write_text("c" * 600, encoding="utf-8")
            (plans / "1x3-enh bare.md").write_text("b" * 600, encoding="utf-8")
            canned = {"status": "ok", "data": {
                "change": {"change_id": "1x1", "path": "docs/plans/1x1-enh full.md", "content": "f" * 600},
                "changes": [
                    {"id": "1x2", "path": "docs/plans/1x2-enh capped.md", "content": "c" * 100, "truncated": True},
                    {"id": "1x3", "path": "docs/plans/1x3-enh bare.md", "content": None, "truncated": False},
                ],
            }}
            handler = SimpleNamespace(root=root, telemetry=ce.ProcessTelemetry(root))
            self.addCleanup(handler.telemetry.close)
            registry = RecordingFastMCP()
            with base_declaration():
                srv.register_mcp_surface(registry, lambda: handler)
                handler.telemetry.set_focus(wave_id, "implement", new_phase=True)
                with patch.object(srv, "wf_get_change_response", side_effect=[copy.deepcopy(canned), canned]):
                    for _ in range(2):
                        result = registry._tool_manager._tools["wf_get_spec"].fn(spec_id="1x1")
                        self.assertEqual(result["status"], "ok", result)
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            rows = conn.execute(
                "SELECT source_id, credit_kind FROM source_credit WHERE wave_key=?",
                (wave_id,),
            ).fetchall()
            conn.close()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][1], "content")

    def test_wave_listings_credit_live_working_set_only(self):
        """Wave 1t3ek (1t15a, operator-directed middle ground): wave listings
        credit exactly the non-closed rows they enumerate — the live working
        set — never the closed-history tail, so credit is bounded by work in
        flight rather than repository age."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            live_dir = _waves_dir(root) / "1aaaa live"
            live_dir.mkdir(parents=True)
            (live_dir / _RECORD).write_text("Status: active\n" + "w" * 900, encoding="utf-8")
            closed_dir = _waves_dir(root) / "1aaab closed"
            closed_dir.mkdir(parents=True)
            (closed_dir / _RECORD).write_text("Status: closed\n" + "z" * 900, encoding="utf-8")
            wave_id = "1aaaa listing-credit"
            def fake_tool(kwargs=None):
                return {"status": "ok", "data": {"waves": [
                    {"wave_id": "1aaaa", "status": "active",
                     "path": f"{_WAVES_REL}/1aaaa live/{_RECORD}"},
                    {"wave_id": "1aaab", "status": "closed",
                     "path": f"{_WAVES_REL}/1aaab closed/{_RECORD}"},
                ], "total": 2, "has_more": False}}
            wrapped, handler = self._wrapped_registry(root, "wf_list_waves", fake_tool)
            handler.telemetry.set_focus(wave_id, "plan", new_phase=True)
            wrapped()
            wrapped()  # unchanged files: once-only dedup, no new rows
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            rows = conn.execute(
                "SELECT COUNT(*) FROM source_credit WHERE wave_key=?",
                (wave_id,),
            ).fetchone()
            conn.close()
            self.assertEqual(rows[0], 1)  # the live wave only, once

    def test_map_credits_resolved_doc_only_when_it_exists(self):
        """Wave 1t3ek (1t15a): wf_map credits exactly its one resolved existing
        document; an unresolved address credits nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            doc = root / "docs" / "README.md"
            doc.parent.mkdir(parents=True, exist_ok=True)
            doc.write_text("d" * 800, encoding="utf-8")
            def fake_map(address="doc:docs/README.md", kwargs=None):
                return {"status": "ok", "data": {
                    "address": address, "path": "docs/README.md",
                    "file_exists": True, "excerpt": "d" * 100,
                }}
            wrapped, handler = self._wrapped_registry(root, "wf_map", fake_map)
            handler.telemetry.set_focus("1aaaa map-credit", "plan", new_phase=True)
            wrapped()
            def fake_missing(address="doc:docs/none.md", kwargs=None):
                return {"status": "ok", "data": {
                    "address": address, "path": "docs/none.md",
                    "file_exists": False, "excerpt": "",
                }}
            wrapped2, handler2 = self._wrapped_registry(root, "wf_map", fake_missing)
            handler2.telemetry.set_focus("1aaaa map-credit", "plan")
            wrapped2()
            handler.telemetry.close(); handler2.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            count = conn.execute(
                "SELECT COUNT(*) FROM source_credit WHERE wave_key='1aaaa map-credit'"
            ).fetchone()[0]
            conn.close()
            self.assertEqual(count, 1)  # the resolved doc only

    def test_memory_views_credit_surfaced_record_files(self):
        """Wave 1t3ek (1t15a, operator-directed): memory views credit the
        record files they surface — an agent without the tool would open each
        surfaced record — with the once-only dedup intact."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            mem_dir = root / "docs" / "memory"
            mem_dir.mkdir(parents=True, exist_ok=True)
            (mem_dir / "mem-a.md").write_text("a" * 700, encoding="utf-8")
            (mem_dir / "mem-b.md").write_text("b" * 700, encoding="utf-8")
            wave_id = "1aaaa memory-views"
            def fake_brief(kwargs=None):
                return {"status": "ok", "data": {"advisories": [
                    {"memory_id": "mem-a", "path": "docs/memory/mem-a.md"},
                ], "community_scoped": [
                    {"memory_id": "mem-b", "path": "docs/memory/mem-b.md"},
                ], "count": 2}}
            wrapped, handler = self._wrapped_registry(root, "memory_brief", fake_brief)
            handler.telemetry.set_focus(wave_id, "implement", new_phase=True)
            wrapped()
            wrapped()  # unchanged records: dedup, no new rows
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            count = conn.execute(
                "SELECT COUNT(*) FROM source_credit WHERE wave_key=?",
                (wave_id,),
            ).fetchone()[0]
            conn.close()
            self.assertEqual(count, 2)  # both surfaced records, once each

    def test_memory_backfill_artifact_credit(self):
        """Wave 1t3ek (1t15a) AC-3: memory_backfill credits the written record
        files as derived artifacts through the shared written-paths extractor."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            rec = root / "docs" / "memory" / "mem-1a.md"
            rec.parent.mkdir(parents=True, exist_ok=True)
            rec.write_text("m" * 900, encoding="utf-8")
            def fake_tool(kwargs=None):
                return {"status": "ok", "data": {"written": [
                    {"memory_id": "mem-1a", "path": "docs/memory/mem-1a.md"},
                ]}}
            wrapped, handler = self._wrapped_registry(root, "memory_backfill", fake_tool)
            wrapped()
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            row = conn.execute(
                "SELECT derived_artifact_tokens FROM telemetry_event "
                "WHERE tool_name='memory_backfill'"
            ).fetchone()
            conn.close()
            self.assertGreater(row[0], 150)

    def test_artifact_credit_floors_per_artifact_not_aggregate(self):
        """Operator review 2026-07-20 (P1): the 1t3s7 contract floors credit at
        zero PER ARTIFACT — a request larger than each individual output must
        credit nothing even when the outputs sum higher."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            plans = root / "docs" / "plans"
            plans.mkdir(parents=True, exist_ok=True)
            (plans / "a.md").write_text("a" * 400, encoding="utf-8")  # 100 tokens
            (plans / "b.md").write_text("b" * 400, encoding="utf-8")  # 100 tokens
            # Request serializes to > 100 tokens but < 200 combined.
            big_arg = "x" * 600
            def fake_tool(payload=big_arg, kwargs=None):
                return {"status": "ok", "data": {"written": [
                    "docs/plans/a.md", "docs/plans/b.md",
                ]}}
            wrapped, handler = self._wrapped_registry(root, "memory_backfill", fake_tool)
            wrapped(payload=big_arg)
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            row = conn.execute(
                "SELECT derived_artifact_tokens, request_tokens FROM telemetry_event "
                "WHERE tool_name='memory_backfill'"
            ).fetchone()
            conn.close()
            self.assertGreater(row[1], 100)
            self.assertLess(row[1], 200)
            self.assertEqual(row[0], 0)  # per-artifact floor: 0 + 0, not sum-request

    def test_artifact_replay_without_operation_digest_dedupes(self):
        """Operator review 2026-07-20 (P1): artifact tools without their own
        operation digest get a stable request+response identity — an identical
        replay records once, while a different outcome records its debits."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            rec = root / "docs" / "memory" / "mem-r.md"
            rec.parent.mkdir(parents=True, exist_ok=True)
            rec.write_text("m" * 900, encoding="utf-8")
            written = {"status": "ok", "data": {"written": [
                {"memory_id": "mem-r", "path": "docs/memory/mem-r.md"},
            ]}}
            empty = {"status": "ok", "data": {"written": []}}
            responses = [written, written, empty]
            def fake_tool(kwargs=None):
                return json.loads(json.dumps(responses.pop(0)))
            wrapped, handler = self._wrapped_registry(root, "memory_backfill", fake_tool)
            wrapped()  # first write: credited
            wrapped()  # identical replay: same event id, no second row
            wrapped()  # idempotent second run wrote nothing: new row, zero credit
            handler.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            rows = conn.execute(
                "SELECT derived_artifact_tokens FROM telemetry_event "
                "WHERE tool_name='memory_backfill' ORDER BY derived_artifact_tokens DESC"
            ).fetchall()
            conn.close()
            self.assertEqual(len(rows), 2)
            self.assertGreater(rows[0][0], 150)
            self.assertEqual(rows[1][0], 0)

    def test_risk_score_registration_records_complete_request_arguments(self):
        """Operator review 2026-07-20 (P2): the recorded request must reflect
        the actual invocation — layer and include_tests included."""
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        start = source.index('def code_risk_score(')
        window = source[start:start + 8000]
        for arg in ('"scope": scope', '"top": top', '"max_hops": max_hops',
                    '"layer": layer', '"include_tests": include_tests'):
            self.assertIn(arg, window)

    def test_sync_surfaces_credits_written_manifest_files(self):
        """Wave 1t72b (1t729) AC-2/AC-3: a run-mode sync credits the manifest's
        changed files as derived artifacts; an empty manifest and a dry-run
        credit nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            rendered = root / ".claude" / "hooks" / "post-edit.py"
            rendered.parent.mkdir(parents=True, exist_ok=True)
            rendered.write_text("h" * 900, encoding="utf-8")
            def run_tool(mode="run", kwargs=None):
                return {"status": "ok", "data": {
                    "passed": True, "written": [".claude/hooks/post-edit.py"],
                    "output": "",
                }}
            wrapped, handler = self._wrapped_registry(root, "wf_sync_surfaces", run_tool)
            wrapped(mode="run")
            def noop_tool(mode="run", kwargs=None):
                return {"status": "ok", "data": {"passed": True, "written": [], "output": ""}}
            wrapped2, handler2 = self._wrapped_registry(root, "wf_sync_surfaces", noop_tool)
            wrapped2(mode="run")
            def dry_tool(mode="dry_run", kwargs=None):
                return {"status": "ok", "data": {"mode": "dry_run", "skipped": True}}
            wrapped3, handler3 = self._wrapped_registry(root, "wf_sync_surfaces", dry_tool)
            wrapped3(mode="dry_run")
            handler.telemetry.close(); handler2.telemetry.close(); handler3.telemetry.close()
            conn = sqlite3.connect(ce.store_path(root))
            rows = conn.execute(
                "SELECT derived_artifact_tokens FROM telemetry_event "
                "WHERE tool_name='wf_sync_surfaces' ORDER BY derived_artifact_tokens DESC"
            ).fetchall()
            conn.close()
            self.assertEqual(len(rows), 3)
            self.assertGreater(rows[0][0], 150)  # the run that changed a file
            self.assertEqual(rows[1][0], 0)      # no-op re-render
            self.assertEqual(rows[2][0], 0)      # dry-run

    def test_posture_gap_not_masked_by_non_census_retrieval(self):
        """Wave 1t72b (1t67p) AC-2/AC-3: the gap decision counts only the
        code-retrieval census — reproducing the live masking scenario where a
        wave's sole implement-stage retrieval row was wf_sync_surfaces."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa masked"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f"{_TITLE}\n\nStatus: active\n", encoding="utf-8")
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus(wave_id, "implement", new_phase=True)
            def record(tool):
                telemetry.record_retrieval(
                    {"estimated_request_tokens": 1, "estimated_returned_tokens": 5,
                     "estimated_source_tokens": 0, "estimated_avoided_tokens": 0,
                     "source_files_counted": 0, "source_files_verified": 0,
                     "source_files_estimated": 0, "captured": True,
                     "persistence": "pending", "method": ce.RETRIEVAL_METHOD},
                    tool_name=tool,
                    event_id=f"mask-{tool}",
                )
            record("wf_sync_surfaces")  # the live masking call
            telemetry.close()
            srv._FOOTPRINT_PROVIDER = lambda _root: 12
            try:
                gap = srv._retrieval_posture_gap(root, wave_md)
                self.assertIsNotNone(
                    gap, "a non-census call must not mask the code-retrieval drought"
                )
                self.assertEqual(gap["implement_stage_retrieval_calls"], 0)
                # AC-3: census calls above threshold keep the sensor silent.
                telemetry2 = ce.ProcessTelemetry(root)
                telemetry2.set_focus(wave_id, "implement")
                telemetry2.record_retrieval(
                    {"estimated_request_tokens": 1, "estimated_returned_tokens": 5,
                     "estimated_source_tokens": 0, "estimated_avoided_tokens": 0,
                     "source_files_counted": 0, "source_files_verified": 0,
                     "source_files_estimated": 0, "captured": True,
                     "persistence": "pending", "method": ce.RETRIEVAL_METHOD},
                    tool_name="code_read",
                    event_id="mask-code-read",
                )
                telemetry2.close()
                self.assertIsNone(srv._retrieval_posture_gap(root, wave_md))
            finally:
                srv._FOOTPRINT_PROVIDER = None

    def test_activation_paths_serve_posture_directive(self):
        """Wave 1t72b (1t67p) AC-1: prepare(mode='create') and wf_reopen_wave
        serve the shared posture directive on activation; readiness-only
        prepare modes do not. Source-census assertions pin the shared constant
        at all three activation sites."""
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        self.assertEqual(
            source.count('"retrieval_posture": _RETRIEVAL_POSTURE_DIRECTIVE'),
            2,
            "reopen + implement serve the shared constant directly",
        )
        self.assertIn(
            '_review_data["retrieval_posture"] = _RETRIEVAL_POSTURE_DIRECTIVE',
            source,
            "wf_review_wave serves the directive in-band (operator extension: "
            "review work is retrieval work)",
        )
        self.assertIn(
            'resp_data["retrieval_posture"] = _RETRIEVAL_POSTURE_DIRECTIVE',
            source,
            "prepare serves it only on the transitioned_to_active branch",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa reopen-me"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: closed\n\n{_ID_KEY}: `1aaaa reopen-me`\n",
                encoding="utf-8",
            )
            with patch.object(srv, "run_validate", return_value={"passed": True, "errors": [], "warnings": [], "output": ""}):
                reopened = srv.wf_reopen_wave_response(root, "1aaaa")
            self.assertEqual(reopened["status"], "ok")
            self.assertIn("retrieval_posture", reopened["data"])
            self.assertEqual(
                reopened["data"]["retrieval_posture"],
                srv._RETRIEVAL_POSTURE_DIRECTIVE,
            )

    def test_pending_projection_reports_corrupt_authority_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            telemetry.set_focus("1aaaa corrupt", "review")
            telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="seed",
            )
            conn = sqlite3.connect(ce.store_path(root))
            conn.execute("DROP TABLE wave_state")
            conn.commit()
            conn.close()
            result = srv.project_pending_context_efficiency(
                SimpleNamespace(root=root, telemetry=telemetry)
            )
            self.assertFalse(result["ok"])
            self.assertEqual(
                result["detail"]["projection"], "unavailable"
            )
            self.assertIn("wave_state", result["detail"]["error"])

    def test_wedged_focus_does_not_change_successful_lifecycle_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa wedged-focus"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f"{_TITLE}\n", encoding="utf-8")

            def fail_focus(*_args, **_kwargs):
                raise RuntimeError("forced focus failure")

            handler = SimpleNamespace(
                root=root,
                telemetry=SimpleNamespace(set_focus=fail_focus),
            )
            core = {
                "status": "ok",
                "data": {"wave_id": wave_id, "mode": "ready"},
                "diagnostics": [],
            }
            result = srv._lifecycle_context_result(
                handler,
                "wf_prepare_wave",
                wave_id,
                core,
                focus_stage="plan",
                credit=False,
                flush=False,
            )
            self.assertIs(result, core)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["data"]["wave_id"], wave_id)
            proxy = result["data"]["workflow_instruction_proxy"]
            self.assertFalse(proxy["captured"])
            self.assertEqual(proxy["persistence"], "poisoned")

    def test_wedged_buffer_operations_do_not_change_public_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa wedged-buffer"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f"{_TITLE}\n", encoding="utf-8")

            def fail(*_args, **_kwargs):
                raise RuntimeError("forced telemetry failure")

            telemetry = SimpleNamespace(
                buffered_snapshot=fail,
                pause_focus=fail,
                reopen_focus=fail,
            )
            handler = SimpleNamespace(root=root, cache={}, telemetry=telemetry)
            state = srv._context_efficiency_state(handler, [wave_id])
            self.assertFalse(state["current_process"]["available"])
            self.assertEqual(state["current_process"]["persistence"], "failed")

            mcp = RecordingFastMCP()
            srv.register_mcp_surface(mcp, lambda: handler)
            pause_core = {
                "status": "ok",
                "data": {"wave_id": wave_id, "paused": True},
                "diagnostics": [],
            }
            reopen_core = {
                "status": "ok",
                "data": {"wave_id": wave_id, "reopened": True},
                "diagnostics": [],
            }
            failed_projection = ({"persistence": "failed"}, None)
            with (
                patch.object(srv, "wf_pause_wave_response", return_value=pause_core),
                patch.object(srv, "wf_reopen_wave_response", return_value=reopen_core),
                patch.object(
                    srv,
                    "_flush_context_efficiency",
                    return_value=failed_projection,
                ),
            ):
                paused = mcp.tools["wf_pause_wave"](wave_id, mode="create")
                reopened = mcp.tools["wf_reopen_wave"](wave_id, purpose="implement")
            self.assertIs(paused, pause_core)
            self.assertIs(reopened, reopen_core)
            self.assertEqual(
                paused["data"]["context_efficiency_persistence"],
                {"persistence": "failed"},
            )
            self.assertEqual(
                reopened["data"]["context_efficiency_persistence"],
                {"persistence": "failed"},
            )

    def test_lifecycle_credit_requires_a_new_milestone_not_a_noop_retry(self):
        cases = [
            ("wf_create_wave", {"created": True}, True, True),
            ("wf_create_wave", {"created": False}, True, False),
            (
                "wf_prepare_wave",
                {"mode": "create", "transitioned_to_active": True},
                True,
                True,
            ),
            (
                "wf_prepare_wave",
                {"mode": "create", "transitioned_to_active": False},
                True,
                False,
            ),
            (
                "wf_prepare_wave",
                {"mode": "ready", "readied": True},
                True,
                True,
            ),
            (
                "wf_implement_wave",
                {"transitioned_to_implementing": True},
                True,
                True,
            ),
            (
                "wf_implement_wave",
                {
                    "already_implementing": True,
                    "transitioned_to_implementing": False,
                },
                True,
                False,
            ),
            (
                "wf_close_wave",
                {"updated": True, "transitioned_to_closed": True},
                True,
                True,
            ),
            (
                "wf_close_wave",
                {"updated": False, "transitioned_to_closed": False},
                True,
                False,
            ),
            (
                "wf_implement_wave",
                {"transitioned_to_implementing": True},
                False,
                False,
            ),
        ]
        for tool_name, data, mutating, expected in cases:
            with self.subTest(tool=tool_name, data=data, mutating=mutating):
                self.assertEqual(
                    srv._lifecycle_milestone_completed(
                        tool_name,
                        {"status": "ok", "data": data},
                        mutating=mutating,
                    ),
                    expected,
                )

        self.assertFalse(
            srv._lifecycle_milestone_completed(
                "wf_close_wave",
                {
                    "status": "error",
                    "data": {"transitioned_to_closed": True},
                },
                mutating=True,
            )
        )

    def test_corrupt_sidecar_reports_failed_health_not_authoritative_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa corrupt"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            checkpoint = ce.empty_checkpoint(wave_id)
            checkpoint["generation"] = 7
            wave_md.write_text(
                ce.replace_checkpoint_block(f"{_TITLE}\n", checkpoint),
                encoding="utf-8",
            )
            sidecar = ce.store_path(root)
            sidecar.parent.mkdir(parents=True)
            sidecar.write_bytes(b"not sqlite")
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry()
            )

            state = srv._context_efficiency_state(handler, [wave_id])

            self.assertEqual(
                state["persistence_health"]["status"], "failed"
            )
            self.assertIsNotNone(
                state["persistence_health"]["diagnostic"]
            )
            self.assertEqual(
                state["durable_source"], "published_checkpoint_floor"
            )
            self.assertFalse(state["durable_general_available"])
            self.assertEqual(
                state["durable_waves"][wave_id]["generation"], 7
            )

    def test_mutating_garden_waits_for_shared_writer_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            entered = threading.Event()
            completed = threading.Event()

            def fake_garden(_root: Path) -> dict:
                entered.set()
                return {
                    "passed": True,
                    "files_updated": 0,
                    "updated": [],
                    "output": "",
                }

            def invoke() -> None:
                srv.wf_garden_docs_response(root, mode="run")
                completed.set()

            with patch("wf_server.docs_handlers.run_garden", side_effect=fake_garden):
                with review_evidence.project_state_publication_lock(root):
                    thread = threading.Thread(target=invoke)
                    thread.start()
                    self.assertFalse(entered.wait(0.1))
                self.assertTrue(completed.wait(2.0))
                thread.join(timeout=2.0)
                self.assertFalse(thread.is_alive())

    def test_two_process_projection_preserves_both_deltas_and_prose(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa concurrent"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: active\n\n## Notes\n\nkeep-me\n",
                encoding="utf-8",
            )
            script = """
import sys
from pathlib import Path
from types import SimpleNamespace
import context_efficiency as ce
import server_impl as srv
root = Path(sys.argv[1])
wave = sys.argv[2]
handler = SimpleNamespace(root=root, telemetry=ce.ProcessTelemetry(root))
handler.telemetry.set_focus(wave, "implement")
handler.telemetry.record_retrieval({
    "estimated_request_tokens": 1,
    "estimated_returned_tokens": 1,
    "estimated_source_tokens": 11,
    "estimated_avoided_tokens": 9,
    "source_files_counted": 1,
    "source_files_verified": 1,
    "source_files_estimated": 0,
    "captured": True,
    "persistence": "pending",
    "method": ce.RETRIEVAL_METHOD,
    "_source_credits": [{
        "source_id": "shared-source",
        "version_id": "v1",
        "tokens": 11,
        "classification": "verified",
        "credit_kind": "content",
    }],
})
projection, flushed = srv._flush_context_efficiency(handler, wave)
if flushed is None or not flushed.success:
    print(projection, file=sys.stderr)
    raise SystemExit(2)
"""
            env = dict(os.environ)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONPATH"] = str(SCRIPTS_ROOT)
            children = [
                subprocess.Popen(
                    [sys.executable, "-c", script, str(root), wave_id],
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                for _ in range(2)
            ]
            for child in children:
                stdout, stderr = child.communicate(timeout=30)
                self.assertEqual(child.returncode, 0, stdout + stderr)

            snapshot = ce.read_wave_snapshot(root, wave_id)
            stage = snapshot["stages"]["implement"]
            self.assertEqual(stage["calls"], 2)
            self.assertEqual(stage["content_source_credit"], 22)
            self.assertEqual(stage["estimated_tokens_saved"], 18)
            parsed = ce.parse_checkpoint_block(
                wave_md.read_text(encoding="utf-8")
            )
            self.assertIsNotNone(parsed)
            self.assertEqual(
                parsed["stages"]["implement"]["calls"], 2
            )
            self.assertIn(
                "keep-me", wave_md.read_text(encoding="utf-8")
            )

    def test_wf_review_wave_source_is_read_only(self):
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        fn = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "wf_review_wave_response"
        )
        segment = ast.get_source_segment(source, fn) or ""
        self.assertNotIn(
            "_trigger_background_index_refresh_for_paths", segment
        )
        # Events-only contract (1tomw): no adoption persistence surface exists
        # for the read-only review to opt out of.
        self.assertNotIn("persist_adoption", segment)
        self.assertNotIn("record_protocol_state", segment)

    def test_shared_wave_writer_lock_is_same_thread_reentrant(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            with review_evidence.project_state_publication_lock(root):
                with review_evidence.project_state_publication_lock(root):
                    marker = root / "inside-lock"
                    marker.write_text("ok", encoding="utf-8")
            self.assertEqual(marker.read_text(encoding="utf-8"), "ok")

    def test_repeated_warm_estimator_and_projection_budgets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            proofs: list[ce.SourceProof] = []
            for index in range(50):
                source = root / "src" / f"f{index}.py"
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_text("x" * 256, encoding="utf-8")
                stat = source.stat()
                proofs.append(
                    ce.indexed_source_proof(
                        source,
                        ce.FileVersion.from_index_meta(
                            {
                                "mtime": stat.st_mtime,
                                "size": stat.st_size,
                                "inode": stat.st_ino,
                            }
                        ),
                        epoch_stable=True,
                    )
                )
            core = {"status": "ok", "data": {"results": []}}

            # Wave 1uzwi (1v1c6): wall-clock budgets are calibrated by a
            # measured contention factor instead of asserted raw. Probes
            # interleave with every timed sample across all three loops;
            # the assertions move below, after the pooled factor is known.
            contention_ratios: list[float] = []
            # Each row: (label, statistic name, observed value, nominal ms).
            budget_checks: list[tuple[str, str, float, float]] = []

            for count, budget_ms in ((10, 10.0), (50, 25.0)):
                ce.retrieval_context_avoided(core, root, proofs[:count])
                samples: list[float] = []
                for _ in range(40):
                    contention_ratios.append(self._contention_probe())
                    started = time.perf_counter()
                    ce.retrieval_context_avoided(
                        core, root, proofs[:count]
                    )
                    samples.append((time.perf_counter() - started) * 1000)
                budget_checks.append(
                    (f"{count}-source warm", "p95", self._p95(samples), budget_ms)
                )

            wave_id = "1aaaa performance"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: active\n", encoding="utf-8"
            )
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            flush_samples: list[float] = []
            for _ in range(30):
                handler.telemetry.set_focus(wave_id, "implement")
                handler.telemetry.record_retrieval(
                    {
                        "estimated_request_tokens": 1,
                        "estimated_returned_tokens": 1,
                        "estimated_source_tokens": 2,
                        "estimated_avoided_tokens": 0,
                        "source_files_counted": 1,
                        "source_files_verified": 1,
                        "source_files_estimated": 0,
                        "captured": True,
                        "persistence": "pending",
                        "method": ce.RETRIEVAL_METHOD,
                    }
                )
                contention_ratios.append(self._contention_probe())
                started = time.perf_counter()
                projection, flushed = srv._flush_context_efficiency(
                    handler, wave_id
                )
                flush_samples.append(
                    (time.perf_counter() - started) * 1000
                )
                self.assertIsNotNone(flushed)
                self.assertEqual(projection["persistence"], "durable")
            # Change 242yr: this row times durable SQLite writes, and
            # _contention_probe measures CPU contention only, so disk
            # stalls stretch the samples while the factor stays near 1.0.
            # With 25 samples the p95 is the second-slowest one, so one or
            # two stalled writes decided it (measured 62 and 78 ms p95 under
            # disk load against medians of 6.2 to 8.2 ms). The row asserts
            # the median against 50 ms: about 6x the measured median, so a
            # sustained slowdown still fails while isolated stalls do not.
            measured_flush = flush_samples[5:]
            flush_p95 = self._p95(measured_flush)
            budget_checks.append(
                (
                    "lifecycle flush/projection warm",
                    "median",
                    statistics.median(measured_flush),
                    50.0,
                )
            )

            # One run-level factor from the pooled interleaved probes: on
            # a quiet machine it reads 1.0 and every effective budget
            # equals its nominal value; under scheduler contention it
            # scales with the measured preemption the samples suffered.
            factor = max(1.0, self._p95(contention_ratios))
            diag = os.environ.get("WAVEFOUNDRY_BUDGET_DIAG")
            for label, stat, observed_ms, budget_ms in budget_checks:
                effective_ms = budget_ms * factor
                if diag:
                    extra = (
                        f" (p95 {flush_p95:.3f}ms)" if stat == "median" else ""
                    )
                    print(
                        f"budget-diag: {label} {stat} {observed_ms:.3f}ms{extra} "
                        f"nominal {budget_ms}ms factor {factor:.3f} "
                        f"effective {effective_ms:.3f}ms",
                        file=sys.stderr,
                    )
                timing_budget(self, label, lambda observed_ms=observed_ms, effective_ms=effective_ms,
                              label=label, stat=stat, budget_ms=budget_ms: self.assertLessEqual(
                    observed_ms,
                    effective_ms,
                    f"{label} {stat} {observed_ms:.3f}ms exceeds effective "
                    f"budget {effective_ms:.3f}ms (nominal {budget_ms}ms "
                    f"x contention factor {factor:.3f})",
                ))

    def test_closed_projection_seals_compacts_and_clears_process_focus(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa closed"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: closed\n", encoding="utf-8"
            )
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            handler.telemetry.set_focus(wave_id, "review", new_phase=True)
            handler.telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="close-event",
            )
            projection, flushed = srv._flush_context_efficiency(
                handler, wave_id
            )
            self.assertIsNotNone(flushed)
            self.assertEqual(projection["projection"], "published")
            self.assertTrue(projection["sealed"])
            self.assertTrue(projection["compacted"])
            self.assertIsNone(handler.telemetry.focus.wave_id)
            conn = sqlite3.connect(ce.store_path(root))
            self.assertEqual(
                conn.execute(
                    "SELECT COUNT(*) FROM telemetry_event WHERE wave_id=?",
                    (wave_id,),
                ).fetchone()[0],
                0,
            )
            conn.close()
            handler.telemetry.close()

    def test_failed_close_compaction_stays_pending_and_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave_id = "1aaaa retry"
            wave_md = _waves_dir(root) / wave_id / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(
                f"{_TITLE}\n\nStatus: closed\n", encoding="utf-8"
            )
            handler = SimpleNamespace(
                root=root, telemetry=ce.ProcessTelemetry(root)
            )
            handler.telemetry.set_focus(wave_id, "review", new_phase=True)
            handler.telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="close-event",
            )
            with patch.object(
                srv.context_efficiency,
                "compact_published_wave",
                return_value=False,
            ):
                first, _ = srv._flush_context_efficiency(handler, wave_id)
            self.assertEqual(first["projection"], "pending")
            self.assertIn(wave_id, ce.pending_wave_ids(root)["pending"])
            second, _ = srv._flush_context_efficiency(handler, wave_id)
            self.assertEqual(second["projection"], "published")
            self.assertTrue(second["compacted"])
            self.assertNotIn(wave_id, ce.pending_wave_ids(root)["pending"])
            handler.telemetry.close()


class SpoolAtCloseTests(unittest.TestCase):
    """Wave 1z2ma: a close replays the spool first and never seals an undercount as healthy."""

    METRIC = {
        "estimated_request_tokens": 1,
        "estimated_returned_tokens": 1,
        "estimated_source_tokens": 0,
        "estimated_avoided_tokens": 0,
        "source_files_counted": 0,
        "source_files_verified": 0,
        "source_files_estimated": 0,
        "captured": True,
        "persistence": "pending",
        "method": ce.RETRIEVAL_METHOD,
    }

    def _closed_wave(self, root, wave_id):
        _repo(root)
        wave_md = _waves_dir(root) / wave_id / _RECORD
        wave_md.parent.mkdir(parents=True)
        wave_md.write_text(f"{_TITLE}\n\nStatus: closed\n", encoding="utf-8")
        handler = SimpleNamespace(root=root, telemetry=ce.ProcessTelemetry(root))
        handler.telemetry.set_focus(wave_id, "review", new_phase=True)
        return handler

    def _spool(self, handler, event_id, focus):
        self.assertEqual(
            ce._spool_event(
                handler.root, handler.telemetry.producer_id, True, focus,
                "code_read", "retrieval", self.METRIC, event_id=event_id,
            ),
            (True, None),
        )

    def test_close_replays_a_spooled_event_before_sealing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wave_id = "1aaaa spooled"
            handler = self._closed_wave(root, wave_id)
            handler.telemetry.record_retrieval(dict(self.METRIC), event_id="live")
            self._spool(handler, "late", handler.telemetry.focus)
            projection, _ = srv._flush_context_efficiency(handler, wave_id)
            self.assertTrue(projection["sealed"])
            snapshot = ce.read_wave_snapshot(root, wave_id)
            self.assertEqual(snapshot["totals"]["calls"], 2)
            self.assertEqual(snapshot["measurement_status"], "healthy")
            self.assertEqual(ce._spool_files(root), [])
            handler.telemetry.close()

    def test_close_marks_the_wave_when_a_spooled_event_cannot_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wave_id = "1aaaa stuck"
            handler = self._closed_wave(root, wave_id)
            handler.telemetry.record_retrieval(dict(self.METRIC), event_id="live")
            self._spool(handler, "stuck", handler.telemetry.focus)
            with patch.object(
                srv.context_efficiency, "_commit_event_once",
                side_effect=sqlite3.OperationalError("disk I/O error"),
            ):
                projection, _ = srv._flush_context_efficiency(handler, wave_id)
            self.assertTrue(projection["sealed"])
            self.assertEqual(
                ce.read_wave_snapshot(root, wave_id)["measurement_status"], "accounting_gap"
            )
            self.assertEqual(len(ce._spool_files(root)), 1)
            handler.telemetry.close()

    def test_a_wave_less_spooled_event_is_adopted_by_the_close(self):
        # Replay runs before the general-bucket transfer, so the close adopts it.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wave_id = "1aaaa adopt"
            handler = self._closed_wave(root, wave_id)
            handler.telemetry.record_retrieval(dict(self.METRIC), event_id="live")
            self._spool(handler, "general", ce.Focus())
            projection, _ = srv._flush_context_efficiency(
                handler, wave_id, transfer_general=True
            )
            self.assertTrue(projection["sealed"])
            snapshot = ce.read_wave_snapshot(root, wave_id)
            self.assertEqual(snapshot["totals"]["calls"], 2)
            self.assertEqual(snapshot["measurement_status"], "healthy")
            handler.telemetry.close()

    def test_monitor_tick_replays_even_when_the_authority_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            handler = self._closed_wave(root, "1aaaa tick")
            self._spool(handler, "tick", handler.telemetry.focus)
            with patch.object(
                srv.context_efficiency, "pending_wave_ids",
                return_value={"ok": False, "status": "failed", "error": "x"},
            ):
                result = srv._maybe_project_context_efficiency(root, {})
            self.assertEqual(result["reason"], "authority_unavailable")
            self.assertEqual(ce._spool_files(root), [])
            handler.telemetry.close()


class LifecycleFocusReportingTests(unittest.TestCase):
    """1tmb3: stale-focus reporting, outcome classification, and the
    flush/focus asymmetry on ``ready_for_council_review``."""

    @staticmethod
    def _wave(root: Path, wave_id: str, status: str = "planned") -> Path:
        wave_md = _waves_dir(root) / wave_id / _RECORD
        wave_md.parent.mkdir(parents=True, exist_ok=True)
        wave_md.write_text(
            f"{_TITLE}\n\nStatus: {status}\n\n{_ID_KEY}: `{wave_id}`\n",
            encoding="utf-8",
        )
        return wave_md

    def _handler(self, root: Path) -> SimpleNamespace:
        return SimpleNamespace(
            root=root, cache={}, telemetry=ce.ProcessTelemetry(root)
        )

    @staticmethod
    def _codes(response: dict) -> list[str]:
        return [d.get("code") for d in response.get("diagnostics", [])]

    @staticmethod
    def _reset_open_wave_caches() -> None:
        # ``srv`` may bind its own context_efficiency module instance with a
        # separate open-wave TTL cache; reset both so fixture status changes
        # resolve immediately.
        ce._reset_open_wave_cache()
        srv.context_efficiency._reset_open_wave_cache()

    def test_failed_call_reports_stale_focus_destination(self) -> None:
        """AC-1 red test: a lifecycle call that fails against wave B while
        focus sits on wave A must report wave A (as observed state), the
        effective attribution destination, and a recovery path."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1aaaa other-wave")
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1aaaa other-wave", "implement", new_phase=True)
            core = {
                "status": "error",
                "data": {"wave_id": "1bbbb target-wave", "mode": "dry_run"},
                "diagnostics": [
                    {"code": "missing_wave_council_signoff", "message": "missing"}
                ],
            }
            result = srv._lifecycle_context_result(
                handler,
                "wf_prepare_wave",
                "1bbbb target-wave",
                core,
                focus_stage="plan",
                credit=False,
                flush=False,
            )
            self.assertEqual(result["status"], "error")
            codes = self._codes(result)
            self.assertIn("focus_target_not_engaged", codes)
            diag = next(
                d for d in result["diagnostics"]
                if d.get("code") == "focus_target_not_engaged"
            )
            self.assertIn("1aaaa other-wave", diag["message"])
            self.assertTrue(diag.get("recovery_tools"))
            self.assertTrue(diag.get("recovery_usage"))
            # Focus behavior on failed calls is unchanged (AC does not move it).
            self.assertEqual(handler.telemetry.focus.wave_id, "1aaaa other-wave")
            handler.telemetry.close()

    def test_observed_prepare_case_through_real_envelope(self) -> None:
        """AC-2 red test: the real tool envelope with the real prepare core —
        blocked on a missing council signoff while focus sits on another wave."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            config_path = root / "docs" / "workflow-config.json"
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["wave_review"] = {"enabled": True}
            config_path.write_text(json.dumps(config), encoding="utf-8")
            self._wave(root, "1aaaa other-wave")
            self._wave(root, "1bbbb blocked-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1aaaa other-wave", "implement", new_phase=True)
            mcp = RecordingFastMCP()
            srv.register_mcp_surface(mcp, lambda: handler)
            result = mcp.tools["wf_prepare_wave"]("1bbbb blocked-wave", mode="dry_run")
            self.assertEqual(result["status"], "error", result)
            codes = self._codes(result)
            self.assertIn("missing_wave_council_signoff", codes)
            self.assertIn("focus_target_not_engaged", codes)
            self.assertEqual(handler.telemetry.focus.wave_id, "1aaaa other-wave")
            handler.telemetry.close()

    def test_council_ready_outcome_publishes_and_moves_focus(self) -> None:
        """AC-8 red test: ``ready_for_council_review`` is target-engaged — the
        call keeps publishing the wave's durable accounting AND moves focus to
        the canonical target at the wrapper-supplied stage (plan). Fails
        against current code, where projection publishes but focus stays
        elsewhere."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1aaaa other-wave")
            self._wave(root, "1bbbb council-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1aaaa other-wave", "implement", new_phase=True)
            core = {
                "status": "ready_for_council_review",
                "data": {
                    "wave_id": "1bbbb council-wave",
                    "mode": "ready",
                    "council_brief": {},
                },
                "diagnostics": [
                    {"code": "prepare_council_verdict_missing", "message": "run council"}
                ],
            }
            result = srv._lifecycle_context_result(
                handler,
                "wf_prepare_wave",
                "1bbbb council-wave",
                core,
                focus_stage="plan",
                credit=False,
                flush=True,
            )
            # Publication of already-attributed work is preserved.
            projection = result["data"]["context_efficiency_persistence"]
            self.assertEqual(projection.get("projection"), "published", projection)
            # And the same call now claims future work for its target.
            self.assertEqual(handler.telemetry.focus.wave_id, "1bbbb council-wave")
            self.assertEqual(handler.telemetry.focus.stage, "plan")
            handler.telemetry.close()

    # ---- AC-9: canonical classifier ----------------------------------------

    def test_classifier_maps_every_current_outcome_class_explicitly(self) -> None:
        review_ran = {
            "status": "error",
            "data": {"wave_id": "1aaaa x", "lane_results": [], "phase": "implementation"},
        }
        cases = [
            ("wf_prepare_wave", {"status": "ok", "data": {}}, "engaged"),
            ("wf_prepare_wave", {"status": "dry_run", "data": {}}, "engaged"),
            ("wf_prepare_wave", {"status": "ready_for_council_review", "data": {}}, "engaged"),
            ("wf_review_wave", review_ran, "engaged"),
            ("wf_prepare_wave", {"status": "error", "data": {}}, "not_engaged"),
            ("wf_prepare_wave", {"status": "partial", "data": {}}, "not_engaged"),
            ("wf_prepare_wave", {"status": "queued", "data": {}}, "unknown"),
            ("wf_prepare_wave", {"status": None, "data": {}}, "unknown"),
        ]
        for tool_name, response, expected in cases:
            with self.subTest(tool=tool_name, status=response["status"]):
                self.assertEqual(
                    srv._classify_lifecycle_outcome(tool_name, response), expected
                )

    def test_unknown_status_fails_closed_with_named_diagnostic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1aaaa other-wave")
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1aaaa other-wave", "implement", new_phase=True)
            core = {"status": "someday_maybe", "data": {"wave_id": "1bbbb target-wave"}}
            result = srv._lifecycle_context_result(
                handler, "wf_prepare_wave", "1bbbb target-wave", core,
                focus_stage="plan", credit=False, flush=False,
            )
            self.assertIn("unknown_lifecycle_outcome", self._codes(result))
            self.assertEqual(handler.telemetry.focus.wave_id, "1aaaa other-wave")
            handler.telemetry.close()

    # ---- AC-4: suppression matrix ------------------------------------------

    def _not_engaged_result(self, handler, target="1bbbb target-wave", stage="plan"):
        core = {
            "status": "error",
            "data": {"wave_id": target},
            "diagnostics": [{"code": "some_blocking_condition", "message": "x"}],
        }
        return srv._lifecycle_context_result(
            handler, "wf_prepare_wave", target, core,
            focus_stage=stage, credit=False, flush=False,
        )

    def test_exact_desired_state_suppresses_not_engaged_diagnostic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1bbbb target-wave", "plan", new_phase=True)
            result = self._not_engaged_result(handler)
            self.assertNotIn("focus_target_not_engaged", self._codes(result))
            # The report itself is still present.
            self.assertEqual(
                result["data"]["focus_attribution"]["effective"]["destination"],
                "1bbbb target-wave",
            )
            handler.telemetry.close()

    def test_stage_mismatch_on_target_wave_is_not_suppressed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1bbbb target-wave", "implement", new_phase=True)
            result = self._not_engaged_result(handler, stage="plan")
            self.assertIn("focus_target_not_engaged", self._codes(result))
            handler.telemetry.close()

    def test_true_general_fallback_suppresses_but_unrelated_open_wave_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            self._reset_open_wave_caches()
            # No explicit focus, no OPEN wave: true general — suppressed.
            result = self._not_engaged_result(handler)
            self.assertNotIn("focus_target_not_engaged", self._codes(result))
            self.assertEqual(
                result["data"]["focus_attribution"]["effective"],
                {"destination": "general", "stage": None, "source": "general"},
            )
            # One unrelated OPEN wave: empty focus is NOT sufficient for
            # suppression — the fallback destination is reported.
            self._wave(root, "1cccc unrelated-open", status="active")
            self._reset_open_wave_caches()
            result = self._not_engaged_result(handler)
            self.assertIn("focus_target_not_engaged", self._codes(result))
            diag = next(
                d for d in result["diagnostics"]
                if d["code"] == "focus_target_not_engaged"
            )
            self.assertIn("1cccc unrelated-open", diag["message"])
            self.assertEqual(
                result["data"]["focus_attribution"]["effective"]["source"],
                "open_wave",
            )
            # OPEN-wave fallback resolving TO the target AT the requested
            # stage suppresses. Updated by 1to7k finding
            # open-wave-fallback-stage-mismatch-suppressed: the original
            # assertion requested stage "plan" against the fallback's derived
            # "implement" and pinned the defect (wave equality alone
            # suppressed); suppression now requires wave AND stage match, and
            # the mismatch quadrant is covered by
            # test_open_wave_fallback_stage_mismatch_is_not_suppressed.
            (_waves_dir(root) / "1cccc unrelated-open" / _RECORD).write_text(
                f"{_TITLE}\n\nStatus: closed\n", encoding="utf-8"
            )
            self._wave(root, "1bbbb target-wave", status="active")
            self._reset_open_wave_caches()
            result = self._not_engaged_result(handler, stage="implement")
            self.assertNotIn("focus_target_not_engaged", self._codes(result))
            handler.telemetry.close()

    def test_open_wave_fallback_stage_mismatch_is_not_suppressed(self) -> None:
        """1to7k finding open-wave-fallback-stage-mismatch-suppressed red test:
        the restarted-server shape — no explicit focus (fresh ProcessTelemetry),
        the target as the sole ACTIVE wave, and a failed prepare requesting
        stage plan. The open-wave fallback resolves the target at implement;
        suppression requires wave AND stage match, so the mismatch must report
        ``focus_target_not_engaged``."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb target-wave", status="active")
            handler = self._handler(root)  # restarted server: empty focus
            self._reset_open_wave_caches()
            result = self._not_engaged_result(handler, stage="plan")
            effective = result["data"]["focus_attribution"]["effective"]
            self.assertEqual(effective["destination"], "1bbbb target-wave")
            self.assertEqual(effective["stage"], "implement")
            self.assertEqual(effective["source"], "open_wave")
            self.assertIn(
                "focus_target_not_engaged",
                self._codes(result),
                "wave equality alone must not suppress when the requested "
                "stage differs from the open-wave fallback stage",
            )
            # Control: when the requested stage MATCHES the fallback stage,
            # effective attribution resolves to the exact target state and the
            # diagnostic stays suppressed.
            self._reset_open_wave_caches()
            result = self._not_engaged_result(handler, stage="implement")
            self.assertNotIn("focus_target_not_engaged", self._codes(result))
            handler.telemetry.close()

    def test_sealed_focus_reports_general_and_never_claims_the_sealed_wave(self) -> None:
        """AC-6: a sealed focused wave proves effective attribution is
        `general`; the response never claims the sealed wave receives credits."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            sealed_wave = "1aaaa sealed-wave"
            self._wave(root, sealed_wave, status="closed")
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus(sealed_wave, "implement", new_phase=True)
            checkpoint = dict(ce.read_wave_snapshot(root, sealed_wave))
            checkpoint["store_instance_id"] = "historical-instance"
            self.assertTrue(
                ce.reconcile_checkpoint_authority(
                    root, sealed_wave, checkpoint, sealed=True
                )
            )
            self.assertTrue(ce._wave_sealed_readonly(root, sealed_wave))
            result = self._not_engaged_result(handler)
            report = result["data"]["focus_attribution"]
            self.assertEqual(report["effective"]["destination"], "general")
            self.assertEqual(report["effective"]["source"], "focus_sealed_general")
            # Destination general: no unrelated-wave diagnostic, and nothing
            # claims the sealed wave will receive credits.
            self.assertNotIn("focus_target_not_engaged", self._codes(result))
            self.assertEqual(report["observed_focus"]["wave_id"], sealed_wave)
            handler.telemetry.close()

    def test_sealed_close_clear_failure_reports_focus_stage_not_applied(self) -> None:
        """1to7k finding sealed-close-focus-clear-failure-is-silent red test:
        fault-inject a raising ``clear_focus`` under a successful mutating
        close. The close must stay ok/sealed/compacted (success semantics
        unchanged), but the response must carry ``focus_stage_not_applied``
        and the clear error instead of silently retaining stale focus."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1aaaa other-wave")
            # As after a successful mutating close: status already written.
            self._wave(root, "1bbbb closing-wave", status="closed")
            handler = self._handler(root)
            handler.telemetry.set_focus("1aaaa other-wave", "implement", new_phase=True)
            self._reset_open_wave_caches()

            def boom(*_a, **_k):
                raise RuntimeError("forced clear failure")

            core = {
                "status": "ok",
                "data": {
                    "wave_id": "1bbbb closing-wave",
                    "mode": "create",
                    "transitioned_to_closed": True,
                },
            }
            with patch.object(handler.telemetry, "clear_focus", boom):
                result = srv._lifecycle_context_result(
                    handler,
                    "wf_close_wave",
                    "1bbbb closing-wave",
                    core,
                    focus_stage="review",
                    credit=True,
                    flush=True,
                    transfer_general=True,
                )
            # Close success semantics are unchanged.
            self.assertEqual(result["status"], "ok")
            projection = result["data"]["context_efficiency_persistence"]
            self.assertEqual(projection.get("persistence"), "durable", projection)
            self.assertEqual(projection.get("projection"), "published", projection)
            self.assertTrue(projection.get("sealed"), projection)
            self.assertTrue(projection.get("compacted"), projection)
            # The failed clear retained focus on the sealed wave and must be
            # reported, not silent.
            self.assertEqual(handler.telemetry.focus.wave_id, "1bbbb closing-wave")
            self.assertIn("focus_stage_not_applied", self._codes(result))
            self.assertIn("forced clear failure", result["data"]["focus_error"])
            handler.telemetry.close()

    def test_sealed_close_clear_success_reports_no_focus_failure(self) -> None:
        """Control for the sealed-close clear: when the clear succeeds, the
        close reports no focus failure and focus is cleared."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb closing-wave", status="closed")
            handler = self._handler(root)
            handler.telemetry.set_focus("1bbbb closing-wave", "review", new_phase=True)
            self._reset_open_wave_caches()
            core = {
                "status": "ok",
                "data": {
                    "wave_id": "1bbbb closing-wave",
                    "mode": "create",
                    "transitioned_to_closed": True,
                },
            }
            result = srv._lifecycle_context_result(
                handler,
                "wf_close_wave",
                "1bbbb closing-wave",
                core,
                focus_stage="review",
                credit=True,
                flush=True,
                transfer_general=True,
            )
            self.assertEqual(result["status"], "ok")
            projection = result["data"]["context_efficiency_persistence"]
            self.assertTrue(projection.get("sealed"), projection)
            self.assertTrue(projection.get("compacted"), projection)
            self.assertNotIn("focus_stage_not_applied", self._codes(result))
            self.assertFalse(handler.telemetry.focus.wave_id)
            handler.telemetry.close()

    # ---- focus_write_failed (engaged) --------------------------------------

    def test_focus_write_failure_is_reported_and_preserves_the_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)

            def boom(*_a, **_k):
                raise RuntimeError("forced focus failure")

            with patch.object(handler.telemetry, "set_focus", boom):
                core = {"status": "ok", "data": {"wave_id": "1bbbb target-wave"}}
                result = srv._lifecycle_context_result(
                    handler, "wf_prepare_wave", "1bbbb target-wave", core,
                    focus_stage="plan", credit=False, flush=False,
                )
            self.assertEqual(result["status"], "ok")
            self.assertIn("focus_stage_not_applied", self._codes(result))
            self.assertIsNone(result["data"]["focus_stage"])
            self.assertIn("forced focus failure", result["data"]["focus_error"])
            handler.telemetry.close()

    def test_focus_write_failed_suppressed_only_when_state_already_current(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1bbbb target-wave", "plan", new_phase=True)

            def boom(*_a, **_k):
                raise RuntimeError("forced focus failure")

            with patch.object(handler.telemetry, "set_focus", boom):
                core = {"status": "dry_run", "data": {"wave_id": "1bbbb target-wave"}}
                # Exact requested state already current, no phase mint needed:
                # no write is attempted, so no diagnostic even though the
                # writer would raise.
                result = srv._lifecycle_context_result(
                    handler, "wf_prepare_wave", "1bbbb target-wave", core,
                    focus_stage="plan", credit=False, flush=False,
                )
            self.assertNotIn("focus_stage_not_applied", self._codes(result))
            handler.telemetry.close()

    # ---- pause clear-operation contract ------------------------------------

    def _registered(self, handler):
        mcp = RecordingFastMCP()
        srv.register_mcp_surface(mcp, lambda: handler)
        return mcp

    def test_mutating_pause_clears_focus_through_shared_primitive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb pause-wave", status="active")
            handler = self._handler(root)
            handler.telemetry.set_focus("1bbbb pause-wave", "implement", new_phase=True)
            mcp = self._registered(handler)
            pause_core = {
                "status": "ok",
                "data": {"wave_id": "1bbbb pause-wave", "paused": True},
                "diagnostics": [],
            }
            with patch.object(srv, "wf_pause_wave_response", return_value=pause_core):
                result = mcp.tools["wf_pause_wave"]("1bbbb pause-wave", mode="create")
            self.assertEqual(result["status"], "ok")
            self.assertNotIn("focus_stage_not_applied", self._codes(result))
            self.assertIsNone(handler.telemetry.focus.wave_id)
            handler.telemetry.close()

    def test_pause_clear_failure_keeps_pause_ok_and_prior_focus(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb pause-wave", status="active")
            handler = self._handler(root)
            handler.telemetry.set_focus("1bbbb pause-wave", "implement", new_phase=True)
            mcp = self._registered(handler)
            pause_core = {
                "status": "ok",
                "data": {"wave_id": "1bbbb pause-wave", "paused": True},
                "diagnostics": [],
            }

            def boom(*_a, **_k):
                raise RuntimeError("forced clear failure")

            with (
                patch.object(srv, "wf_pause_wave_response", return_value=pause_core),
                patch.object(handler.telemetry, "clear_focus", boom),
            ):
                result = mcp.tools["wf_pause_wave"]("1bbbb pause-wave", mode="create")
            self.assertEqual(result["status"], "ok")
            self.assertIn("focus_stage_not_applied", self._codes(result))
            self.assertIn("forced clear failure", result["data"]["focus_error"])
            # Prior focus remains.
            self.assertEqual(handler.telemetry.focus.wave_id, "1bbbb pause-wave")
            handler.telemetry.close()

    def test_dry_run_pause_makes_no_focus_attempt_and_no_diagnostic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb pause-wave", status="active")
            handler = self._handler(root)
            handler.telemetry.set_focus("1bbbb pause-wave", "implement", new_phase=True)
            mcp = self._registered(handler)
            pause_core = {
                "status": "ok",
                "data": {"wave_id": "1bbbb pause-wave", "paused": False},
                "diagnostics": [],
            }

            def boom(*_a, **_k):
                raise AssertionError("dry-run pause must not attempt a focus write")

            with (
                patch.object(srv, "wf_pause_wave_response", return_value=pause_core),
                patch.object(handler.telemetry, "clear_focus", boom),
            ):
                result = mcp.tools["wf_pause_wave"]("1bbbb pause-wave", mode="dry_run")
            self.assertNotIn("focus_stage_not_applied", self._codes(result))
            self.assertEqual(handler.telemetry.focus.wave_id, "1bbbb pause-wave")
            handler.telemetry.close()

    # ---- AC-5: reopen reconciled through the shared primitive --------------

    def test_reopen_focus_failure_keeps_its_established_code_and_wording(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1bbbb reopen-wave", status="closed")
            handler = self._handler(root)
            mcp = self._registered(handler)
            reopen_core = {
                "status": "ok",
                "data": {"wave_id": "1bbbb reopen-wave", "reopened": True},
                "diagnostics": [],
            }

            def boom(*_a, **_k):
                raise RuntimeError("forced focus failure")

            with (
                patch.object(srv, "wf_reopen_wave_response", return_value=reopen_core),
                patch.object(handler.telemetry, "set_focus", boom),
            ):
                result = mcp.tools["wf_reopen_wave"](
                    "1bbbb reopen-wave", purpose="review"
                )
            self.assertEqual(result["status"], "ok")
            diag = next(
                d for d in result["diagnostics"]
                if d["code"] == "focus_stage_not_applied"
            )
            self.assertIn("The wave was reopened", diag["message"])
            self.assertIn("attributed to the previous stage", diag["message"])
            self.assertIsNone(result["data"]["focus_stage"])
            handler.telemetry.close()

    def _wave_state(self, root: Path, wave_id: str):
        conn = sqlite3.connect(ce.store_path(root))
        try:
            return conn.execute(
                "SELECT generation,pending,sealed FROM wave_state WHERE wave_id=?",
                (wave_id,),
            ).fetchone()
        finally:
            conn.close()

    def test_reopen_by_short_id_focuses_and_unseals_the_folder_id(self) -> None:
        # Wave 21s8v (21s8u) AC-1: no alias key is created by a short-id reopen.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            canonical = "1bbbb reopen-wave"
            self._wave(root, canonical, status="closed")
            handler = self._handler(root)
            handler.telemetry.set_focus(canonical, "review", new_phase=True)
            handler.telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="before-close",
            )
            conn = sqlite3.connect(ce.store_path(root))
            try:
                conn.execute("UPDATE wave_state SET sealed=1 WHERE wave_id=?", (canonical,))
                conn.commit()
            finally:
                conn.close()
            handler.telemetry.clear_focus()
            self._reset_open_wave_caches()
            mcp = self._registered(handler)
            result = mcp.tools["wf_reopen_wave"]("1bbbb", purpose="review")
            self.assertEqual(result["status"], "ok", result)
            self.assertEqual(result["data"]["focus_stage"], "review")
            self.assertEqual(handler.telemetry.focus.wave_id, canonical)
            self.assertEqual(self._wave_state(root, canonical)[2], 0)
            handler.telemetry.record_retrieval(
                {
                    "estimated_request_tokens": 1,
                    "estimated_returned_tokens": 1,
                    "estimated_source_tokens": 0,
                    "estimated_avoided_tokens": 0,
                    "source_files_counted": 0,
                    "source_files_verified": 0,
                    "source_files_estimated": 0,
                    "captured": True,
                    "persistence": "pending",
                    "method": ce.RETRIEVAL_METHOD,
                },
                event_id="after-reopen",
            )
            self.assertIsNone(self._wave_state(root, "1bbbb"))
            self.assertEqual(self._wave_state(root, canonical)[1], 1)
            handler.telemetry.close()

    def test_reopen_leaves_focus_when_the_record_is_not_resolved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1aaaa other-wave", status="paused")
            self._wave(root, "1bbbb reopen-wave", status="closed")
            handler = self._handler(root)
            handler.telemetry.set_focus("1aaaa other-wave", "implement", new_phase=True)
            mcp = self._registered(handler)
            reopen_core = {
                "status": "ok",
                "data": {"wave_id": "1bbbb", "reopened": True},
                "diagnostics": [],
            }
            with (
                patch.object(srv, "wf_reopen_wave_response", return_value=reopen_core),
                patch.object(srv, "_find_wave_md", return_value=None),
            ):
                result = mcp.tools["wf_reopen_wave"]("1bbbb", purpose="review")
            self.assertEqual(result["status"], "ok")
            self.assertIn("focus_stage_not_applied", self._codes(result))
            self.assertIsNone(result["data"]["focus_stage"])
            self.assertEqual(handler.telemetry.focus.wave_id, "1aaaa other-wave")
            self.assertEqual(handler.telemetry.focus.stage, "implement")
            handler.telemetry.close()

    def test_three_diagnostic_codes_carry_distinct_recovery_paths(self) -> None:
        """AC-5: `focus_target_not_engaged` directs a lifecycle repair/retry,
        `focus_stage_not_applied` directs a focus retry/next boundary, and
        `unknown_lifecycle_outcome` directs a deliberate classifier update."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            self._wave(root, "1aaaa other-wave")
            self._wave(root, "1bbbb target-wave")
            handler = self._handler(root)
            handler.telemetry.set_focus("1aaaa other-wave", "implement", new_phase=True)
            not_engaged = self._not_engaged_result(handler)
            diag = next(
                d for d in not_engaged["diagnostics"]
                if d["code"] == "focus_target_not_engaged"
            )
            self.assertIn("retry this", diag["message"])
            self.assertIn("wf_prepare_wave", diag["recovery_tools"])

            def boom(*_a, **_k):
                raise RuntimeError("forced focus failure")

            with patch.object(handler.telemetry, "set_focus", boom):
                engaged = srv._lifecycle_context_result(
                    handler, "wf_prepare_wave", "1bbbb target-wave",
                    {"status": "ok", "data": {"wave_id": "1bbbb target-wave"}},
                    focus_stage="plan", credit=False, flush=False,
                )
            diag = next(
                d for d in engaged["diagnostics"]
                if d["code"] == "focus_stage_not_applied"
            )
            self.assertIn("lifecycle result stands", diag["message"])
            self.assertIn("boundary", diag["message"])

            unknown = srv._lifecycle_context_result(
                handler, "wf_prepare_wave", "1bbbb target-wave",
                {"status": "someday", "data": {"wave_id": "1bbbb target-wave"}},
                focus_stage="plan", credit=False, flush=False,
            )
            diag = next(
                d for d in unknown["diagnostics"]
                if d["code"] == "unknown_lifecycle_outcome"
            )
            self.assertIn("classifier", diag["message"])
            self.assertIn("fail-closed", diag["message"])
            handler.telemetry.close()

    # ---- AC-3: structural census -------------------------------------------

    def test_focus_mutation_census_pins_every_consumer_to_the_primitive(self) -> None:
        """Every focus mutation in the server and CE handler module goes through the single
        shared primitive; a new consumer that bypasses it fails here."""
        source_map = {
            name: source_path(name).read_text(encoding="utf-8")
            for name in ("server_impl.py", "context_efficiency_handlers.py")
        }
        trees = {name: ast.parse(source) for name, source in source_map.items()}
        mutators = {"set_focus", "clear_focus", "pause_focus", "reopen_focus"}
        offenders: set[str] = set()

        class Visitor(ast.NodeVisitor):
            def __init__(self):
                self.stack: list[str] = []

            def visit_FunctionDef(self, node):
                self.stack.append(node.name)
                self.generic_visit(node)
                self.stack.pop()

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_Call(self, node):
                func = node.func
                if isinstance(func, ast.Attribute) and func.attr in mutators:
                    offenders.add(self.stack[-1] if self.stack else "<module>")
                self.generic_visit(node)

        for tree in trees.values():
            Visitor().visit(tree)
        self.assertEqual(
            offenders,
            {"_attempt_focus_state"},
            "focus mutations must go through the shared primitive only",
        )
        # Consumer census: the shared primitive is reached from the lifecycle
        # chokepoint, the reopen path, the pause path, and the sealed-close
        # clear — and the chokepoint is the only caller of the classifier.
        callers: set[str] = set()
        classifier_callers: set[str] = set()

        class Callers(ast.NodeVisitor):
            def __init__(self):
                self.stack: list[str] = []

            def visit_FunctionDef(self, node):
                self.stack.append(node.name)
                self.generic_visit(node)
                self.stack.pop()

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_Call(self, node):
                func = node.func
                name = self.stack[-1] if self.stack else "<module>"
                if isinstance(func, ast.Name):
                    if func.id == "_attempt_focus_state":
                        callers.add(name)
                    if func.id == "_classify_lifecycle_outcome":
                        classifier_callers.add(name)
                elif (isinstance(func, ast.Attribute)
                      and isinstance(func.value, ast.Name)
                      and func.value.id == "server_impl"
                      and func.attr == "_attempt_focus_state"):
                    callers.add(name)
                self.generic_visit(node)

        for tree in trees.values():
            Callers().visit(tree)
        self.assertEqual(
            callers,
            {
                "_apply_lifecycle_focus_reporting",
                "wf_reopen_wave",
                "wf_pause_wave",
                "_project_context_efficiency_wave",
            },
        )
        self.assertEqual(classifier_callers, {"_lifecycle_context_result"})


class PathFreeMonitorRowTests(unittest.TestCase):
    """Wave 1zls7 (1zodv, AC-4): the projection monitor's ``monitor_error`` row
    and the ``authority_unavailable`` row never carry an absolute path, driven
    through the real monitor loop."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        (self.root / "docs").mkdir(parents=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        self.outside = Path(outside.name) / "elsewhere" / "state.db"

    def _forms(self):
        forms = set()
        for absolute in {str(self.root), str(self.root.resolve()), str(self.outside), str(self.outside.resolve())}:
            for form in (absolute, absolute.replace("\\", "/"), absolute.replace("/", "\\")):
                forms.add(form)
                forms.add(json.dumps(form)[1:-1])
        return forms

    def _assert_path_free(self, row):
        text = json.dumps(row)
        for form in self._forms():
            self.assertNotIn(form, text)

    def _tick(self, patches):
        handler = srv.ImplHandler.__new__(srv.ImplHandler)
        handler._monitor_condition = srv.threading.Condition()
        handler._monitors_paused = False
        handler._active_monitors = set()
        handler.root = self.root
        handler._ce_projection_observed = {}
        handler._ce_projection_status = {}
        handler._ce_projection_stop = handler._ce_projection_thread = None
        with patch.object(srv, "_read_ce_projection_config", return_value={
                "enabled": True, "interval_seconds": .01, "quiet_period_seconds": 0}), \
                patch.object(srv.context_efficiency, "replay_spool", return_value=None):
            stack = [patch.object(target, name, **kw) for (target, name), kw in patches.items()]
            for item in stack:
                item.start()
            try:
                handler._start_ce_projection_monitor()
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline and not handler._ce_projection_status:
                    time.sleep(.01)
            finally:
                handler._stop_ce_projection_monitor()
                for item in stack:
                    item.stop()
        self.assertTrue(handler._ce_projection_status, "the monitor did not tick")
        return dict(handler._ce_projection_status)

    def _exceptions(self):
        import errno
        from runtime_lock import RuntimeLockBusy

        inside = self.root / "docs" / "notes" / "x" / "state.md"
        return {
            "oserror_inside": OSError(errno.ENOENT, "No such file or directory", str(inside)),
            "oserror_outside": OSError(errno.EACCES, "Permission denied", str(self.outside)),
            "runtime_lock_busy": RuntimeLockBusy(
                errno.EAGAIN, f"Runtime lock busy: {self.root / '.wavefoundry' / 'x.lock'}"),
            "value_error_path": ValueError(f"cannot read {self.outside}"),
            "value_error_backslash": ValueError("cannot read " + str(self.root).replace("/", "\\")),
            # The root glued to a word, which the absolute-path pattern alone does not see.
            "value_error_glued_root": ValueError(f"cache key cache{self.root}"),
            # Review F3a: a filename that climbs out of the root through ``..``.
            "oserror_climbing": OSError(errno.EACCES, "Permission denied",
                                        str(self.root) + "/a/../../sibling/secret"),
            # Review F3b: a message-only OSError (no errno, no filename).
            "oserror_message_only": OSError(
                f"rollback failed; recoverable body remains at {self.root / 'notes' / 'x.md'}"),
        }

    def test_monitor_error_rows_are_path_free(self):
        expected = {
            "oserror_inside": "FileNotFoundError ENOENT on docs/notes/x/state.md",
            "oserror_outside": "PermissionError EACCES",
            "runtime_lock_busy": "RuntimeLockBusy EAGAIN",
            "value_error_path": "ValueError",
            "value_error_backslash": "ValueError",
            "value_error_glued_root": "ValueError",
            "oserror_climbing": "PermissionError EACCES",
            "oserror_message_only": "OSError",
        }
        for label, exc in self._exceptions().items():
            with self.subTest(case=label):
                row = self._tick({(srv, "_maybe_project_context_efficiency"): {"side_effect": exc}})
                self.assertEqual(row["reason"], "monitor_error")
                self.assertEqual(row["error"], expected[label])
                self._assert_path_free(row)

    def test_a_path_free_message_only_oserror_keeps_its_text(self):
        """Review F3b: a message-only OSError follows the text rule, not bare ``OSError``."""
        message = "rollback failed; recoverable body remains at docs/notes/x.md"
        row = self._tick({(srv, "_maybe_project_context_efficiency"): {"side_effect": OSError(message)}})
        self.assertEqual(row["error"], f"OSError: {message}")

    def test_a_repository_relative_monitor_diagnostic_is_kept(self):
        message = "ambiguous_wave_id 1aaaa at docs/notes/1aaaa x/state.md"
        row = self._tick({(srv, "_maybe_project_context_efficiency"): {"side_effect": ValueError(message)}})
        self.assertEqual(row["error"], f"ValueError: {message}")

    def test_authority_unavailable_rows_are_path_free(self):
        for label, exc in self._exceptions().items():
            with self.subTest(case=label):
                # The shape the real producer writes (read_store_health).
                error = f"context-efficiency store is unreadable: {type(exc).__name__}: {exc}"
                row = self._tick({(srv.context_efficiency, "pending_wave_ids"): {"return_value": {
                    "ok": False, "pending": [], "status": "corrupt", "error": error}}})
                self.assertEqual(row["reason"], "authority_unavailable")
                self.assertEqual(row["error"], "corrupt")
                self._assert_path_free(row)

    def test_a_repository_relative_authority_diagnostic_is_kept(self):
        message = "ambiguous_wave_id 1aaaa at docs/notes/1aaaa x/state.md"
        row = self._tick({(srv.context_efficiency, "pending_wave_ids"): {"return_value": {
            "ok": False, "pending": [], "status": "failed", "error": message}}})
        self.assertEqual(row["reason"], "authority_unavailable")
        self.assertEqual(row["error"], message)


class FailedRowStepAndTargetTests(unittest.TestCase):
    """Change 23z90: a failed ``context_efficiency_persistence`` row names the step
    that raised (``operation``) and that step's repository-relative file
    (``target``), and renders ``error`` without an absolute path."""

    STORE_REL = ".wavefoundry/logs/context-efficiency.sqlite"
    WAVE = "1aaaa failed-row"

    def setUp(self):
        import errno
        from wf_server import server_impl as live_impl

        self.errno = errno
        self.impl = live_impl
        self.live_ce = ce_handlers.context_efficiency
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Deliberately not resolved: the raw and the resolved root both count.
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        self.outside = Path(outside.name) / "elsewhere" / "state.db"
        self.record_rel = f"{_WAVES_REL}/{self.WAVE}/{_RECORD}"

    def _wave(self, status="planned"):
        _repo(self.root)
        wave_md = _waves_dir(self.root) / self.WAVE / _RECORD
        wave_md.parent.mkdir(parents=True)
        wave_md.write_text(f"{_TITLE}\n\nStatus: {status}\n", encoding="utf-8")
        telemetry = ce.ProcessTelemetry(self.root)
        self.addCleanup(telemetry.close)
        telemetry.set_focus(self.WAVE, "plan", new_phase=True)
        telemetry.record_retrieval(dict(SpoolAtCloseTests.METRIC), event_id="pending")
        self.wave_md = wave_md
        return SimpleNamespace(root=self.root, telemetry=telemetry)

    def _denied(self, filename=None):
        if filename is None:
            return PermissionError(self.errno.EACCES, "Permission denied")
        return PermissionError(self.errno.EACCES, "Permission denied", str(filename))

    def _assert_path_free(self, row):
        import lifecycle_lock

        text = json.dumps(row)
        for absolute in {str(self.root), str(self.root.resolve()), str(self.outside), str(self.outside.resolve())}:
            for form in (absolute, absolute.replace("\\", "/"), absolute.replace("/", "\\")):
                self.assertNotIn(form, text)
                self.assertNotIn(json.dumps(form)[1:-1], text)
        for key, value in row.items():
            if isinstance(value, str):
                self.assertIsNone(lifecycle_lock._ABSOLUTE_PATH_IN_TEXT_RE.search(value), (key, value))

    def test_a_wave_record_write_failure_names_the_write_and_the_record(self):
        """AC-1 and AC-4."""
        self._wave()
        with patch.object(self.impl, "_atomic_replace_text", side_effect=self._denied(self.wave_md)):
            row = ce_handlers._project_context_efficiency_wave(self.root, self.WAVE)
        self.assertEqual(row, {
            "persistence": "failed", "projection": "pending",
            "error": f"PermissionError EACCES on {self.record_rel}",
            "wave_id": self.WAVE,
            "operation": "write_wave_record", "target": self.record_rel,
        })
        self._assert_path_free(row)

    def test_a_filename_outside_the_root_is_dropped_and_the_target_still_names_the_record(self):
        """AC-4: the exception's own filename lies outside the root."""
        self._wave()
        with patch.object(self.impl, "_atomic_replace_text", side_effect=self._denied(self.outside)):
            row = ce_handlers._project_context_efficiency_wave(self.root, self.WAVE)
        self.assertEqual(row["error"], "PermissionError EACCES")
        self.assertEqual((row["operation"], row["target"]), ("write_wave_record", self.record_rel))
        self._assert_path_free(row)

    def test_a_store_step_failure_without_a_filename_names_the_step_and_the_store(self):
        """AC-2 and AC-4."""
        self._wave()
        with patch.object(self.live_ce, "mark_checkpoint_published", side_effect=self._denied()):
            row = ce_handlers._project_context_efficiency_wave(self.root, self.WAVE)
        self.assertEqual(row["persistence"], "failed")
        self.assertEqual(row["error"], "PermissionError EACCES")
        self.assertEqual((row["operation"], row["target"]), ("mark_checkpoint_published", self.STORE_REL))
        self._assert_path_free(row)

    def test_every_step_in_the_lock_block_names_itself(self):
        """Requirement 1: the tracker is set before every call, a pure step and
        lock acquisition carry an operation and no target."""
        cases = [
            # (wave status, patched owner, attribute, operation, target)
            ("planned", self.impl, "project_state_publication_lock", "acquire_publication_lock", None),
            ("planned", self.live_ce, "parse_checkpoint_block", "parse_wave_record", None),
            ("planned", self.live_ce, "reconcile_checkpoint_authority",
             "reconcile_checkpoint_authority", self.STORE_REL),
            ("planned", self.live_ce, "read_wave_snapshot", "read_wave_snapshot", self.STORE_REL),
            ("planned", self.live_ce, "replace_checkpoint_block", "render_checkpoint_block", None),
            ("planned", self.impl, "_load_script", "render_exploration_block", None),
            ("planned", self.impl, "_atomic_replace_text", "write_wave_record", "record"),
            ("planned", self.live_ce, "mark_checkpoint_published", "mark_checkpoint_published", self.STORE_REL),
            ("closed", self.live_ce, "compact_published_wave", "compact_published_wave", self.STORE_REL),
            ("closed", self.impl, "_focus_clear_write_needed", "clear_focus_state", None),
        ]
        for status, owner, attribute, operation, target in cases:
            with self.subTest(step=operation):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                self.root = Path(tmp.name) / "repo"
                self.root.mkdir()
                handler = self._wave(status)
                with patch.object(owner, attribute, side_effect=ValueError("step failed")):
                    row = ce_handlers._project_context_efficiency_wave(
                        self.root, self.WAVE, handler=handler)
                self.assertEqual(row["persistence"], "failed", row)
                self.assertEqual(row["error"], "ValueError: step failed")
                self.assertEqual(row["operation"], operation)
                expected = self.record_rel if target == "record" else target
                self.assertEqual(row.get("target"), expected)
                self.assertEqual("target" in row, expected is not None)
                self._assert_path_free(row)

    def test_an_unreadable_record_names_the_read_in_the_projection_row(self):
        """AC-3.1 and AC-4: the ``current is None`` branch."""
        self._wave()
        self.wave_md.write_bytes(b"\xff\xfe not utf-8")
        row = ce_handlers._project_context_efficiency_wave(self.root, self.WAVE)
        self.assertEqual((row["persistence"], row["projection"]), ("failed", "pending"))
        self.assertTrue(row["error"].startswith("UnicodeDecodeError"), row)
        self.assertEqual((row["operation"], row["target"]), ("read_wave_record", self.record_rel))
        self._assert_path_free(row)

    def test_an_unreadable_record_names_the_read_on_the_lifecycle_path(self):
        """AC-3.2 and AC-4: the ``initial_markdown is None`` branch, which the
        lifecycle path reaches first."""
        handler = self._wave()
        self.wave_md.write_bytes(b"\xff\xfe not utf-8")
        with patch.object(ce_handlers, "_project_context_efficiency_wave") as projected:
            row, flushed = ce_handlers._flush_context_efficiency(handler, self.WAVE)
        projected.assert_not_called()
        self.assertIsNone(flushed)
        self.assertEqual((row["persistence"], row["projection"]), ("failed", "pending"))
        self.assertTrue(row["error"].startswith("UnicodeDecodeError"), row)
        self.assertEqual((row["operation"], row["target"]), ("read_wave_record", self.record_rel))
        self._assert_path_free(row)

    def test_the_lifecycle_flush_carries_the_projection_step_and_target(self):
        """AC-5: what the lifecycle tools attach as context_efficiency_persistence."""
        handler = self._wave()
        with patch.object(self.impl, "_atomic_replace_text", side_effect=self._denied(self.wave_md)):
            row, flushed = ce_handlers._flush_context_efficiency(handler, self.WAVE)
        self.assertIsNotNone(flushed)
        self.assertEqual(row["persistence"], "failed")
        self.assertEqual(row["error"], f"PermissionError EACCES on {self.record_rel}")
        self.assertEqual((row["operation"], row["target"]), ("write_wave_record", self.record_rel))
        self._assert_path_free(row)

    def test_denied_wave_read_reports_errno_and_relative_file_then_recovers(self):
        handler = self._wave()
        # Inject only the OS read failure. The shared reader, both lifecycle
        # paths and the follow-up publication all run against the real record.
        open_path = Path.open

        def open_with_denied_wave_read(path, *args, **kwargs):
            if path == self.wave_md or path == self.wave_md.resolve():
                raise self._denied(path)
            return open_path(path, *args, **kwargs)

        with patch.object(Path, "open", open_with_denied_wave_read):
            projection = ce_handlers._project_context_efficiency_wave(self.root, self.WAVE)
            lifecycle, flushed = ce_handlers._flush_context_efficiency(handler, self.WAVE)
        self.assertIsNone(flushed)
        for row in (projection, lifecycle):
            self.assertEqual(row["persistence"], "failed")
            self.assertEqual(row["operation"], "read_wave_record")
            self.assertEqual(row["target"], self.record_rel)
            self.assertEqual(row["error"], f"PermissionError EACCES on {self.record_rel}")
            self._assert_path_free(row)
        recovered, _ = ce_handlers._flush_context_efficiency(handler, self.WAVE)
        self.assertEqual(recovered["projection"], "published")

    def test_busy_producer_lease_reports_the_lock_and_recovers_after_release(self):
        handler = self._wave()
        handler.telemetry = self.live_ce.ProcessTelemetry(self.root)
        self.addCleanup(handler.telemetry.close)
        telemetry = handler.telemetry
        lock_path = self.live_ce.producer_lease_path(telemetry.root, telemetry.producer_id)
        with self.live_ce.RuntimeFileLock(lock_path, blocking=False), \
                patch.object(self.live_ce, "BUSY_RETRY_BUDGET_SECONDS", 0), \
                patch.object(self.live_ce, "_open_write_store_once", wraps=self.live_ce._open_write_store_once) as store:
            row, flush = ce_handlers._flush_context_efficiency(handler, self.WAVE, transfer_general=True)
            store.assert_not_called()
        self.assertEqual(row["persistence"], "deferred")
        self.assertEqual(flush.operation, "acquire_producer_lease")
        self.assertEqual(row["operation"], flush.operation)
        self.assertEqual(row["target"], lock_path.relative_to(telemetry.root).as_posix())
        self.assertEqual(flush.target, row["target"])
        self._assert_path_free(row)
        recovered, _ = ce_handlers._flush_context_efficiency(handler, self.WAVE)
        self.assertEqual(recovered["persistence"], "durable")

    def test_flush_failures_are_path_free_and_name_the_store(self):
        """AC-9: a general-bucket transfer refused at the store, retryable
        (deferred) and not retryable (poisoned)."""
        store = ce.store_path(self.root.resolve())
        for retryable in (True, False):
            with self.subTest(retryable=retryable):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                self.root = Path(tmp.name) / "repo"
                self.root.mkdir()
                handler = self._wave()
                store = ce.store_path(self.root.resolve())
                patches = [
                    patch.object(ce, "_open_write_store_once", side_effect=self._denied(store)),
                    patch.object(ce, "BUSY_RETRY_BUDGET_SECONDS", 0),
                ]
                if not retryable:
                    patches += [patch.object(ce, "FLUSH_RETRYABLE_EXCEPTIONS", ()),
                                patch.object(ce.time, "sleep")]
                for item in patches:
                    item.start()
                try:
                    row, flushed = ce_handlers._flush_context_efficiency(
                        handler, self.WAVE, transfer_general=True)
                    barrier = (ce_handlers.project_pending_context_efficiency(handler)
                               if retryable else None)
                finally:
                    for item in patches:
                        item.stop()
                self.assertEqual(row["persistence"], "deferred" if retryable else "failed")
                expected = f"PermissionError EACCES on {self.STORE_REL}"
                self.assertEqual(flushed.error, expected)
                self.assertEqual(row["error"], expected)
                self.assertEqual((row["operation"], row["target"]),
                                 ("transfer_general_rows", self.STORE_REL))
                self._assert_path_free(row)
                self._assert_path_free({"error": flushed.error})
                if barrier is not None:
                    # Out of scope for the new keys: the barrier row keeps its
                    # documented key set and receives the path-free error only.
                    pending = barrier["pending_general_transfer"]
                    self.assertEqual(set(pending), {"persistence", "projection", "wave_id", "error"})
                    self.assertEqual(pending["error"], expected)

    def test_the_outer_flush_handler_names_its_step_without_an_absolute_path(self):
        """AC-9: an OSError with an absolute filename caught by the outer handler."""
        handler = self._wave()
        store = ce.store_path(self.root.resolve())
        for filename, error in ((store, f"PermissionError EACCES on {self.STORE_REL}"),
                                (self.outside, "PermissionError EACCES")):
            with self.subTest(filename=str(filename)):
                failure = OSError(self.errno.EACCES, "Permission denied", str(filename))
                with patch.object(self.live_ce, "reconcile_checkpoint_authority", side_effect=failure):
                    row, flushed = ce_handlers._flush_context_efficiency(handler, self.WAVE)
                self.assertIsNone(flushed)
                self.assertEqual(row, {
                    "persistence": "failed", "projection": "pending", "error": error,
                    "wave_id": self.WAVE,
                    "operation": "reconcile_checkpoint_authority", "target": self.STORE_REL,
                })
                self._assert_path_free(row)
        # A step with no single file carries an operation and no target.
        self.wave_md.write_text(f"{_TITLE}\n\nStatus: implementing\n", encoding="utf-8")
        with patch.object(self.live_ce, "_derive_open_wave_stage", side_effect=ValueError("no stage")):
            row, _ = ce_handlers._flush_context_efficiency(handler, self.WAVE)
        self.assertEqual(row["operation"], "derive_wave_stage")
        self.assertNotIn("target", row)


class DeferredTransferBoundaryTests(unittest.TestCase):
    def test_oversized_gap_reason_prevents_healthy_publication(self):
        from test_context_efficiency import _metric
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            handler = SimpleNamespace(root=root, telemetry=telemetry)
            try:
                telemetry.record_retrieval(_metric(), event_id='bounded-gap')
                marker = ce.gap_path(root)
                raw = b'{"message":"gap"}' + b' ' * (64 * 1024)
                marker.write_bytes(raw)
                result = ce_handlers.project_pending_context_efficiency(handler)
                self.assertFalse(result['ok'])
                self.assertEqual(ce.read_gap_reason(root), ce.UNREADABLE_GAP_REASON)
                self.assertEqual(ce.read_store_health(root)['status'], 'accounting_gap')
                self.assertEqual(marker.read_bytes(), raw)
            finally:
                ce._unlock_lease(telemetry._lease_handle)

    def test_actual_projection_and_proxy_are_healthy_pending_then_retry(self):
        from test_context_efficiency import _metric
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_repo(root);wave='1defer pending-accounting'
            wave_md=_waves_dir(root)/wave/_RECORD;wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f'{_TITLE}\n\nStatus: planned\n')
            telemetry=ce.ProcessTelemetry(root)
            try:
                telemetry.record_retrieval(_metric(),event_id='pending')
                handler=SimpleNamespace(root=root,telemetry=telemetry)
                with patch.object(ce,'_open_write_store_once',side_effect=PermissionError(13,'transfer')),patch.object(ce,'BUSY_RETRY_BUDGET_SECONDS',0):
                    projection,flushed=ce_handlers._flush_context_efficiency(handler,wave,transfer_general=True)
                self.assertEqual(projection['persistence'],'deferred');self.assertEqual(projection['projection'],'pending')
                self.assertEqual(projection['authority_status'],'healthy');self.assertTrue(projection['pending_transfer'])
                self.assertEqual(flushed.touched_waves,frozenset());self.assertFalse(ce.gap_path(root).exists())
                proxy=ce.workflow_proxy_after_flush({'persistence':'durable','credited':True},wave,flushed)
                self.assertEqual(proxy['persistence'],'deferred');self.assertEqual(proxy['projection'],'pending')
                self.assertNotIn('fatal_persistence_failure',proxy)
                self.assertTrue(proxy['credited']) # the separate new event is already durable
                with patch.object(ce,'_open_write_store_once',side_effect=PermissionError(13,'still locked')),patch.object(ce,'BUSY_RETRY_BUDGET_SECONDS',0):
                    boundary=ce_handlers.project_pending_context_efficiency(handler)
                self.assertTrue(boundary['ok']);self.assertEqual(boundary['projected'],[])
                self.assertEqual(boundary['pending_general_transfer']['persistence'],'deferred')
                boundary=ce_handlers.project_pending_context_efficiency(handler)
                self.assertTrue(boundary['ok']);self.assertIn(wave,boundary['projected'])
                self.assertIsNone(telemetry.pending_transfer)
                self.assertEqual(ce.read_general_totals(root)['calls'],0)
            finally:
                ce._unlock_lease(telemetry._lease_handle)

    def test_registered_upgrade_deferred_transfer_is_nonfatal_and_reported(self):
        from test_context_efficiency import _metric
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_repo(root);telemetry=ce.ProcessTelemetry(root)
            handler=SimpleNamespace(root=root,telemetry=telemetry)
            try:
                telemetry.record_retrieval(_metric(),event_id='upgrade-pending')
                with patch.object(ce,'_open_write_store_once',side_effect=PermissionError(13,'transfer')),patch.object(ce,'BUSY_RETRY_BUDGET_SECONDS',0):
                    self.assertEqual(telemetry.flush(root,transfer_general_to='1defer pending').persistence,'deferred')
                mcp=RecordingFastMCP();srv.register_mcp_surface(mcp,lambda:handler)
                core={'status':'ok','data':{'passed':True},'diagnostics':[]}
                with patch.object(ce,'_open_write_store_once',side_effect=PermissionError(13,'transfer')),patch.object(ce,'BUSY_RETRY_BUDGET_SECONDS',0),patch.object(srv,'wf_upgrade_response',return_value=core) as upgrade:
                    result=mcp.tools['wf_upgrade']()
                upgrade.assert_called_once();self.assertEqual(result['status'],'ok')
                pending=result['data']['context_efficiency_projection']['pending_general_transfer']
                self.assertEqual(pending['persistence'],'deferred');self.assertEqual(pending['projection'],'pending')
                self.assertFalse(ce.gap_path(root).exists())
            finally:ce._unlock_lease(telemetry._lease_handle)

    def test_real_new_event_commit_plus_spool_failure_still_poisoned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_repo(root)
            handler=SimpleNamespace(root=root,telemetry=ce.ProcessTelemetry(root))
            try:
                with patch.object(ce,'_open_write_store_once',side_effect=PermissionError(13,'commit')),patch.object(ce,'_spool_event',side_effect=PermissionError(13,'spool')):
                    result=srv._record_retrieval_context(handler,'code_keyword',{'status':'ok','data':{'results':[]},'diagnostics':[]})
                self.assertEqual(result['data']['context_avoided']['persistence'],'poisoned')
                self.assertTrue(ce.gap_path(root).exists())
                self.assertEqual(ce.read_store_health(root)['status'],'accounting_gap')
            finally:ce._unlock_lease(handler.telemetry._lease_handle)

    def test_pending_transfer_does_not_bypass_an_existing_accounting_gap(self):
        from test_context_efficiency import _metric
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            telemetry = ce.ProcessTelemetry(root)
            handler = SimpleNamespace(root=root, telemetry=telemetry)
            try:
                telemetry.record_retrieval(_metric(), event_id="pending-gap-control")
                with patch.object(ce, "_open_write_store_once", side_effect=PermissionError(13, "transfer")), patch.object(ce, "BUSY_RETRY_BUDGET_SECONDS", 0):
                    self.assertEqual(telemetry.flush(root, transfer_general_to="1wave").persistence, "deferred")
                self.assertTrue(ce.poison_accounting_gap(root, error="real_new_event_loss"))
                result = ce_handlers.project_pending_context_efficiency(handler)
                self.assertFalse(result["ok"])
                self.assertTrue(ce.gap_path(root).exists())
            finally:
                ce._unlock_lease(telemetry._lease_handle)

    def test_architecture_and_public_contract_name_actual_deferred_behavior(self):
        root=SCRIPTS_ROOT.parents[2]
        text=(root/'docs/architecture/data-and-control-flow.md').read_text()
        item=text.split('### Path 6a:',1)[1].split('\n9. ',1)[1].split('\n10. ',1)[0]
        self.assertIn('FLUSH_RETRYABLE_EXCEPTIONS',item);self.assertIn('_is_retryable_flush_error',item)
        self.assertIn('deferred',item);self.assertIn('general',item)
        spec=(root / tool_contract_rel(root)).read_text()
        self.assertIn('durable | duplicate | spooled | deferred | poisoned | failed',spec)
        self.assertIn('pending_general_transfer',spec)

    def test_registered_public_reload_reports_pending_general_transfer(self):
        probe = r"""
import asyncio, json, tempfile, sqlite3
from pathlib import Path
from unittest.mock import patch
import server
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);(root/'docs').mkdir();(root/'docs/workflow-config.json').write_text('{}')
    mcp=server.build_server(root)
    handler=server._get_handler()
    import context_efficiency as ce
    metric={'captured':True,'estimated_request_tokens':1,'estimated_returned_tokens':1,
            'estimated_source_tokens':2,'estimated_avoided_tokens':0,'source_files_counted':0,
            'source_files_verified':0,'source_files_estimated':0,'method':ce.RETRIEVAL_METHOD}
    handler.telemetry.record_retrieval(metric,event_id='reload-general')
    with patch.object(ce,'_open_write_store_once',side_effect=PermissionError(13,'transfer')), patch.object(ce,'BUSY_RETRY_BUDGET_SECONDS',0):
        first=handler.telemetry.flush(root,transfer_general_to='1defer pending')
        assert first.persistence=='deferred'
        result=asyncio.run(mcp._tool_manager._tools['wf_reload_mcp'].fn())
    assert result['status']=='ok', result
    pending=result['data']['context_efficiency_projection']['pending_general_transfer']
    assert pending['persistence']=='deferred' and pending['projection']=='pending',result
    assert not ce.gap_path(root).exists()
    conn=sqlite3.connect(ce.store_path(root))
    try: assert conn.execute('SELECT COUNT(*) FROM telemetry_event WHERE wave_id IS NULL').fetchone()[0]==1
    finally:conn.close()
    server._get_handler().close()
    print('registered reload healthy pending')
"""
        env=dict(os.environ,PYTHONPATH=str(SCRIPTS_ROOT),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
        result=subprocess.run([sys.executable,'-B','-c',probe],env=env,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('registered reload healthy pending',result.stdout)


    def test_legacy_telemetry_without_pending_metadata_projects_durable_rows(self):
        from test_context_efficiency import _metric
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            wave = "1legacy durable-projection"
            wave_md = _waves_dir(root) / wave / _RECORD
            wave_md.parent.mkdir(parents=True)
            wave_md.write_text(f"{_TITLE}\n\nStatus: planned\n")
            producer = ce.ProcessTelemetry(root)
            self.addCleanup(lambda: ce._unlock_lease(producer._lease_handle))
            producer.set_focus(wave, "plan")
            producer.record_retrieval(_metric(), event_id="legacy-durable")

            class LegacyTelemetry:
                def flush(self, *_args, **_kwargs):
                    raise AssertionError("no speculative flush without pending metadata")

            legacy = LegacyTelemetry()
            self.assertFalse(hasattr(legacy, "pending_transfer"))
            handler = SimpleNamespace(root=root, telemetry=legacy)
            try:
                result = ce_handlers.project_pending_context_efficiency(handler)
            except AttributeError as exc:
                self.fail(f"legacy projection must not require pending metadata: {exc}")
            self.assertTrue(result["ok"])
            self.assertEqual(result["projected"], [wave])
            self.assertNotIn("pending_general_transfer", result)
            self.assertIn("wave:context-efficiency", wave_md.read_text())
            mcp = RecordingFastMCP()
            srv.register_mcp_surface(mcp, lambda: handler)
            with patch.object(srv, "wf_upgrade_response", return_value={"status": "ok", "data": {}, "diagnostics": []}) as upgrade:
                public = mcp.tools["wf_upgrade"]()
            upgrade.assert_called_once()
            self.assertEqual(public["status"], "ok")
            self.assertNotIn("context_efficiency_projection", public["data"])

    def test_legacy_telemetry_without_pending_metadata_keeps_gap_barrier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)

            class LegacyTelemetry:
                def flush(self, *_args, **_kwargs):
                    raise AssertionError("no speculative flush without pending metadata")

            handler = SimpleNamespace(root=root, telemetry=LegacyTelemetry())
            self.assertTrue(ce.poison_accounting_gap(root, error="legacy-gap-control"))
            result = ce_handlers.project_pending_context_efficiency(handler)
            self.assertFalse(result["ok"])
            self.assertEqual(result["detail"]["authority_status"], "accounting_gap")
            mcp = RecordingFastMCP()
            srv.register_mcp_surface(mcp, lambda: handler)
            with patch.object(srv, "wf_upgrade_response") as upgrade:
                public = mcp.tools["wf_upgrade"]()
            upgrade.assert_not_called()
            self.assertEqual(public["status"], "error")
            self.assertIn("context_efficiency_projection_failed", [entry["code"] for entry in public["diagnostics"]])
            self.assertTrue(ce.gap_path(root).exists())





class LifecycleResponseCallbackTests(unittest.TestCase):
    """The registered completion boundary, including its real publication hold."""

    def test_registered_completion_orders_callback_before_accounting_and_flush(self):
        import copy
        for name in ("wf_create_wave", "wf_prepare_wave", "wf_implement_wave", "wf_close_wave"):
            for mode in ("dry_run", "create"):
                with self.subTest(tool=name, mode=mode), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    _repo(root)
                    handler = SimpleNamespace(root=root, cache={}, telemetry=ce.ProcessTelemetry(root))
                    self.addCleanup(handler.telemetry.close)
                    registry = RecordingFastMCP()
                    srv.register_mcp_surface(registry, lambda: handler)
                    events, competing, observed = [], [], []
                    original = {"status": "ok", "data": {"wave_id": "1aaaa callback", "keep": ["core"]},
                                "diagnostics": [], "next_tools": ["wf_current_wave"]}
                    def core(*args, **kwargs):
                        events.append("core")
                        return copy.deepcopy(original)
                    def callback(**kwargs):
                        events.append("callback")
                        observed.append(copy.deepcopy(kwargs["arguments"]))
                        self.assertEqual(kwargs["tool_name"], name)
                        self.assertEqual(kwargs["root"], root)
                        self.assertEqual(kwargs["response"], original)
                        def competitor():
                            try:
                                with review_evidence.project_state_publication_lock(root, wait=False):
                                    competing.append("acquired")
                            except review_evidence.ProjectPublicationUnavailable:
                                competing.append("blocked")
                        thread = threading.Thread(target=competitor)
                        thread.start(); thread.join(5)
                        self.assertFalse(thread.is_alive())
                        kwargs["arguments"]["mode"] = "tampered"
                        kwargs["response"]["data"]["keep"].append("tampered")
                        kwargs["response"]["status"] = "error"
                        return {"note": ["added"]}
                    def record(h, tool, wave, response, **kwargs):
                        events.append("account")
                        self.assertEqual(response["data"]["extension_response"], {"note": ["added"]})
                        self.assertEqual(kwargs["request_arguments"]["mode"], mode)
                        return response
                    def flush(*args, **kwargs):
                        events.append("flush")
                        return {}, None
                    with patch.object(srv, name + "_response", side_effect=core), \
                            patch.dict(srv._EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS, {name: callback}, clear=True), \
                            patch.object(srv, "_record_workflow_context", side_effect=record), \
                            patch.object(srv, "_flush_context_efficiency", side_effect=flush), \
                            patch.object(srv, "_apply_lifecycle_focus_reporting"):
                        args = {"slug": "callback"} if name == "wf_create_wave" else {"wave_id": "1aaaa callback"}
                        result = registry.tools[name](mode=mode, **args)
                    self.assertEqual(events, ["core", "callback", "account"] + (["flush"] if mode == "create" else []))
                    self.assertEqual(competing, ["blocked" if mode == "create" else "acquired"])
                    self.assertEqual(result["status"], "ok")
                    self.assertEqual(result["data"]["keep"], ["core"])
                    self.assertEqual(result["next_tools"], ["wf_current_wave"])
                    self.assertEqual(observed[0]["mode"], mode)

    def test_default_and_early_return_do_not_invoke_callback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); _repo(root)
            handler = SimpleNamespace(root=root, cache={}, telemetry=ce.ProcessTelemetry(root))
            self.addCleanup(handler.telemetry.close)
            registry = RecordingFastMCP(); srv.register_mcp_surface(registry, lambda: handler)
            from unittest.mock import Mock
            callback = Mock(return_value={})
            with patch.dict(srv._EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS, {"wf_create_wave": callback}, clear=True), \
                    patch.object(srv, "wf_create_wave_response", return_value={"status": "error", "data": {}}):
                result = registry.tools["wf_create_wave"](slug="invalid", mode="dry_run")
                callback.assert_not_called()
                self.assertEqual(result["status"], "error")
            with patch.dict(srv._EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS, {}, clear=True), \
                    patch("copy.deepcopy", side_effect=AssertionError("default must not copy")):
                response = {"status": "ok", "data": {}}
                srv._apply_lifecycle_response_callback(root, "wf_create_wave", {}, response)
                self.assertEqual(response, {"status": "ok", "data": {}})

    def test_failure_preserves_outcome_and_recovery_and_continues_accounting(self):
        from unittest.mock import Mock
        bad_values = [[], {1: "not a JSON key"}, {"nan": float("nan")}, {"object": object()},
                      {"many": [None] * 4096}, {"large": "x" * 65536}]
        nested = {}; nested["cycle"] = nested
        bad_values.append(nested)
        for value in bad_values + [RuntimeError("/private/secret\x1b[31m")]:
            with self.subTest(value_type=type(value).__name__), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp); _repo(root)
                handler = SimpleNamespace(root=root, cache={}, telemetry=ce.ProcessTelemetry(root))
                self.addCleanup(handler.telemetry.close)
                response = {"status": "ok", "data": {"written": True}, "diagnostics": [],
                            "next_tools": ["wf_current_wave"], "usage": "keep recovery"}
                callback = Mock(side_effect=value) if isinstance(value, Exception) else Mock(return_value=value)
                with patch.dict(srv._EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS, {"wf_close_wave": callback}, clear=True), \
                        patch.object(srv, "_record_workflow_context", side_effect=lambda *a, **k: a[3]) as record:
                    result = srv._lifecycle_context_result(handler, "wf_close_wave", "missing", response)
                callback.assert_called_once(); record.assert_called_once()
                self.assertEqual(result["status"], "ok")
                self.assertEqual(result["data"], {"written": True})
                self.assertEqual(result["usage"], "keep recovery")
                self.assertEqual(result["next_tools"], ["wf_current_wave"])
                diag = result["diagnostics"][0]
                self.assertEqual(diag["code"], "lifecycle_response_callback_failed")
                self.assertNotIn("/private", json.dumps(diag))
                self.assertLess(len(json.dumps(diag)), 500)

    def test_added_content_is_charged_once_by_real_workflow_accounting(self):
        import copy
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); _repo(root)
            handler = SimpleNamespace(root=root, telemetry=ce.ProcessTelemetry(root))
            self.addCleanup(handler.telemetry.close)
            response = {"status": "ok", "data": {"keep": "core"}, "diagnostics": []}
            expected = copy.deepcopy(response)
            expected["data"]["extension_response"] = {"note": "added" * 200}
            with patch.dict(srv._EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS,
                            {"wf_close_wave": lambda **kw: {"note": "added" * 200}}, clear=True), \
                    patch.object(handler.telemetry, "record_workflow", side_effect=lambda *a, **k: dict(a[3])) as recorder:
                result = srv._lifecycle_context_result(handler, "wf_close_wave", "missing", response,
                                                       request_arguments={"mode": "dry_run"})
            recorder.assert_called_once()
            metric = recorder.call_args.args[3]
            self.assertEqual(metric["estimated_returned_tokens"],
                             ce.estimate_tokens_utf8(ce.canonical_core_json(expected)))
            self.assertEqual(result["data"]["extension_response"], expected["data"]["extension_response"])

    def test_json_bounds_and_detachment_are_exact(self):
        fn = srv._bounded_lifecycle_extension_response
        exact = {"x": "a" * (65536 - len('{"x":""}'))}
        self.assertEqual(fn(exact), exact)
        with self.assertRaises(ValueError): fn({"x": exact["x"] + "a"})
        unicode_exact = {"x": "é" * ((65536 - 8) // 2)}
        self.assertEqual(fn(unicode_exact), unicode_exact)
        with self.assertRaises(ValueError): fn({"x": unicode_exact["x"] + "é"})
        with self.assertRaises(ValueError): fn({"x": "\n" * 32768})
        depth = {}
        for _ in range(7): depth = {"x": depth}
        self.assertEqual(fn(depth), depth)
        with self.assertRaises(ValueError): fn({"x": depth})
        self.assertEqual(len(fn({"x": [None] * 4094})["x"]), 4094)
        with self.assertRaises(ValueError): fn({"x": [None] * 4095})
        source = {"x": [{"y": [1]}]}
        detached = fn(source); source["x"][0]["y"].append(2)
        self.assertEqual(detached, {"x": [{"y": [1]}]})


class CheckpointProjectionLineEndingTests(unittest.TestCase):
    """Wave 244in (change 244fj) AC-1: the checkpoint projection keeps the
    wave record's own line endings on every platform."""

    def _seed(self, root, wave_id, record_lf):
        _repo(root)
        wave_md = _waves_dir(root) / wave_id / _RECORD
        wave_md.parent.mkdir(parents=True)
        wave_md.write_text(record_lf, encoding="utf-8", newline="")
        telemetry = ce.ProcessTelemetry(root)
        telemetry.set_focus(wave_id, "review", new_phase=True)
        telemetry.record_retrieval(
            {
                "estimated_request_tokens": 1,
                "estimated_returned_tokens": 2,
                "estimated_source_tokens": 0,
                "estimated_avoided_tokens": 0,
                "source_files_counted": 0,
                "source_files_verified": 0,
                "source_files_estimated": 0,
                "captured": True,
                "persistence": "pending",
                "method": ce.RETRIEVAL_METHOD,
            },
            event_id="endings-seed",
        )
        return wave_md

    def test_projection_keeps_lf_crlf_and_mixed_records(self):
        import line_ending_support as les

        wave_id = "1aaaa endings-projector"
        record_lf = f"{_TITLE}\n\nStatus: implementing\n\n{_ID_KEY}: `{wave_id}`\n"
        for shape, build in (("lf", lambda t: t), ("crlf", lambda t: les.with_endings(t, les.CRLF)),
                             ("mixed", les.mixed)):
            for simulated in (False, True):
                with self.subTest(shape=shape, windows_simulation=simulated), \
                        tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    wave_md = self._seed(root, wave_id, build(record_lf))
                    with (les.windows_text_writes() if simulated else _null()):
                        result = srv._project_context_efficiency_wave(root, wave_id, automatic=True)
                    self.assertEqual(result["projection"], "published", result)
                    data = wave_md.read_bytes()
                    lf = data.decode("utf-8").replace("\r\n", "\n")
                    self.assertNotEqual(lf, record_lf, "the projection inserted its block")
                    self.assertNotIn(b"\r\r\n", data)
                    self.assertEqual(data, build(lf).encode("utf-8"))


@contextmanager
def _null():
    yield


if __name__ == "__main__":
    unittest.main()
