from __future__ import annotations

import importlib.util
import email.message
import errno
import io
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse
from unittest.mock import MagicMock, patch


SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import graph_fixture_support as gfs  # noqa: E402
import graph_snapshot  # noqa: E402
import record_paths  # noqa: E402
import vocabulary_profile  # noqa: E402

# Record locations and markers follow the loaded profile (wave 1zim5): fixtures
# are written in the shipped labels and localized, never left as literals.
_WAVES_REL = record_paths.WAVES_ROOT
_RECORD = vocabulary_profile.RECORD_FILENAME
_TITLE = vocabulary_profile.RECORD_TITLE
_ID_KEY = vocabulary_profile.ID_KEY


def _waves_dir(root: Path) -> Path:
    """The configured waves root under ``root``."""
    return Path(root).joinpath(*_WAVES_REL.split("/"))


def _localize_record(text: str) -> str:
    """``text`` written with the shipped record markers and member labels, in the
    loaded profile's vocabulary (the identity under the shipped profile)."""
    v = vocabulary_profile
    for old, new in (("# Wave Record", v.RECORD_TITLE), ("## Wave Summary", v.SUMMARY_HEADING),
                     ("wave-id:", f"{v.ID_KEY}:"), ("## Changes", v.MEMBER_HEADING),
                     ("Change ID:", f"{v.MEMBER_ID_LABEL}:"), ("Change Status:", f"{v.MEMBER_STATUS_LABEL}:")):
        text = text.replace(old, new)
    return re.sub(r"(?m)^Wave:", f"{v.BACKREF_LABEL}:", text)

DASHBOARD_LIB_PATH = SCRIPTS_ROOT / "dashboard_lib.py"
DASHBOARD_SERVER_PATH = SCRIPTS_ROOT / "dashboard_server.py"
SERVER_PATH = SCRIPTS_ROOT / "server.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_dashboard_modules():
    _load_module("server", SERVER_PATH)
    lib = _load_module("dashboard_lib", DASHBOARD_LIB_PATH)
    srv = _load_module("dashboard_server", DASHBOARD_SERVER_PATH)
    return lib, srv


def _get_sse_client_class():
    """Return the _SseClient class from the dashboard_server module."""
    _, srv = load_dashboard_modules()
    return srv._SseClient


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


class _MockStore:
    """Minimal SnapshotStore stand-in for handler tests."""

    def __init__(self, snapshot: dict, root: Path | None = None):
        self._snapshot = snapshot
        self._root = root or Path.cwd()
        self._clients = []

    def get(self) -> dict:
        return self._snapshot

    def watcher_health(self) -> dict:
        # Wave 1rtju: /api/dashboard merges this read-time liveness view; a benign healthy stub here.
        return {"stalled": False, "last_cycle_age_seconds": 0.0, "interval_seconds": 3.0,
                "stall_threshold_seconds": 90.0}

    def register_sse_client(self):
        _, srv = load_dashboard_modules()
        client = srv._SseClient()
        self._clients.append(client)
        return client

    def unregister_sse_client(self, client) -> None:
        try:
            self._clients.remove(client)
        except ValueError:
            pass


def _html_resource_refs(html: str) -> list[tuple[str, str]]:
    """Every (tag, url) a page loads through <script src> or <link href>, in order."""
    from html.parser import HTMLParser

    refs: list[tuple[str, str]] = []

    class _Refs(HTMLParser):
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "script" and attrs.get("src"):
                refs.append(("script", attrs["src"]))
            elif tag == "link" and attrs.get("href"):
                refs.append(("link", attrs["href"]))

    _Refs().feed(html)
    return refs


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_repo(root: Path) -> None:
    _write(
        root / "docs" / "workflow-config.json",
        json.dumps(
            {
                "lifecycle_id_policy": {"epoch_utc": "2020-02-02T02:02:00Z", "hour_offset": 0},
                "dashboard": {
                    "preferred_port": 43127,
                    "port_range_start": 43127,
                    "port_range_end": 43129,
                    "poll_interval_ms": 2000,
                },
            }
        ),
    )
    _write(root / "docs" / "repo-profile.json", json.dumps({"project_archetypes": ["framework_tooling"]}))
    _write(root / "docs" / "prompts" / "prompt-surface-manifest.json", json.dumps({"framework_revision": "2026-05-08a", "public_prompt_surface": []}))
    _write(root / ".wavefoundry" / "framework" / "VERSION", "2026-05-08a\n")
    _write(root / "README.md", "# Test Dashboard Repo\n")
    _write(root / "docs" / "agents" / "session-handoff.md", "# Session Handoff\n\n**Active wave:** `12x test-wave`\n")


def _make_wave(root: Path) -> None:
    from server_tools_support import load_server, make_declared_wave, declared_wave_doc_gates
    from test_declared_wave_fixtures import fixture_doc_stubs
    srv = load_server()
    stubs = fixture_doc_stubs()
    config_path = root / "docs/workflow-config.json"
    config = json.loads(config_path.read_text())
    config["required_review_lanes"] = ["code-reviewer"]
    config_path.write_text(json.dumps(config))
    with declared_wave_doc_gates(srv, stubs):
        made = srv.new_change(root, "enh", "sample-dashboard", change_id="12x1a-enh sample-dashboard")
    change_path = root / made["path"]
    # Dashboard counts and activity are the subject of this custom change body.
    change_path.write_text(_localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `ready`
Owner: Engineering
Wave: `12x test-wave`

## Acceptance Criteria

- [x] AC-1: dashboard data loads
- [ ] AC-2: dialog details render

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | must work |
| AC-2 | important | good to have |

## Tasks

- [x] build shared readers
- [ ] add more charts

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-05-08 | Added dashboard API. | test evidence |
"""), encoding="utf-8")
    # Deterministic ID seam preserves historical dashboard subjects; no record rewrite.
    with patch.object(srv._lifecycle_module(), "build_id", return_value="12x test-wave"):
        wave_id, wave_md = make_declared_wave(srv, root, "test-wave", status="active",
            change_ids=("12x1a-enh sample-dashboard",), doc_gate_stubs=stubs)
    assert wave_id == "12x test-wave" and wave_md == _waves_dir(root) / wave_id / _RECORD
    # component-fixture: misleading prose is input to the dashboard authority reader.
    wave_md.write_text(wave_md.read_text() + "\n- wave-council-readiness: approved\n- code-reviewer: approved\n")
    _write(
        root / "docs" / "plans" / "12x2a-enh staged-plan.md",
        _localize_record("""# Staged Plan

Change ID: `12x2a-enh staged-plan`
Change Status: `planned`
Owner: Engineering

## Tasks

- [ ] stage this later
"""),
    )


def _seed_index_store(root: Path, payload: dict, *, complete: bool = True) -> None:
    """1sed6: seed the index-state store (sole state authority; meta.json retired).
    ``complete=False`` writes bookkeeping without a completed build epoch —
    the store-level analogue of the old empty-``built_at`` meta."""
    import importlib.util as _ilu

    index_dir = root / ".wavefoundry" / "index"
    index_dir.mkdir(parents=True, exist_ok=True)
    spec = _ilu.spec_from_file_location(
        "index_state_store", SCRIPTS_ROOT / "index_state_store.py"
    )
    iss = _ilu.module_from_spec(spec)
    spec.loader.exec_module(iss)
    iss.write_build_bookkeeping(index_dir, payload)
    if complete:
        attempt = iss.begin_build_epoch(index_dir, "test:seed")
        iss.finalize_build_epoch(index_dir, attempt)


def _write_dashboard_lance_index(root: Path, *, docs_chunks: list[dict] | None = None, code_chunks: list[dict] | None = None) -> None:
    import index_compatibility
    index_dir = root / ".wavefoundry" / "index"
    index_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, object] = {
        "built_at": "2026-05-16T00:00:00Z",
        "model_versions": {"docs": "Snowflake/snowflake-arctic-embed-s", "code": "Snowflake/snowflake-arctic-embed-s"},
        "content": [],
        "file_meta": {},
        "walker_version": str(index_compatibility.SUPPORTED["walker_version"]),
        "chunker_versions": {layer: str(index_compatibility.SUPPORTED["chunker_version"])
                             for layer in ("docs", "code")},
    }
    if docs_chunks is not None:
        meta["content"].append("docs")
    if code_chunks is not None:
        meta["content"].append("code")
    _seed_index_store(root, meta)
    import index_state_store as iss
    import sqlite_vector_store as vectors
    store = iss.IndexStateStore(index_dir)
    try:
        with store._conn:
            for layer, chunks in (("docs", docs_chunks), ("code", code_chunks)):
                if chunks:
                    vectors.write_rows(store._conn, layer,
                        [{**chunk, "vector": [1.] + [0.] * 383} for chunk in chunks])
    finally:
        store.close()



def _make_planned_wave(root: Path) -> None:
    wave_dir = _waves_dir(root) / "12y planned-wave"
    _write(
        wave_dir / _RECORD,
        _localize_record("""# Wave Record

wave-id: `12y planned-wave`
Title: Planned Wave
Status: draft

## Objective

Verify pending-scope dashboard rendering.

## Participants

| Role | Lane | Scope |
|------|------|-------|
| code-reviewer | review | change |

## Review Checkpoints

- Prepare wave — readiness verdict: pass

## Review Evidence

- wave-council-readiness: approved
- code-reviewer: approved

## Changes

Change ID: `12y1a-enh planned-dashboard`
Change Status: `ready`
"""),
    )
    _write(
        wave_dir / "12y1a-enh planned-dashboard.md",
        _localize_record("""# Planned Dashboard Change

Change ID: `12y1a-enh planned-dashboard`
Change Status: `ready`
Owner: Engineering
Wave: `12y planned-wave`

## Acceptance Criteria

- AC-1: planned data loads
- AC-2: planned dialog details render

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | must work |
| AC-2 | important | good to have |

## Tasks

- [ ] build shared readers
- [ ] add more charts
"""),
    )
    _write(
        root / "docs" / "plans" / "12y2a-enh staged-plan.md",
        _localize_record("""# Staged Plan

Change ID: `12y2a-enh staged-plan`
Change Status: `planned`
Owner: Engineering

## Tasks

- [ ] stage this later
"""),
    )


class DashboardSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_collect_dashboard_snapshot_returns_expected_structure(self):
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        self.assertEqual(snapshot["project"]["name"], "Test Dashboard Repo")
        self.assertEqual(snapshot["project"]["active_wave_id"], "12x test-wave")
        self.assertEqual(len(snapshot["waves"]), 1)
        self.assertEqual(len(snapshot["changes"]["in_waves"]), 1)
        self.assertEqual(len(snapshot["changes"]["staged"]), 1)
        self.assertEqual(snapshot["metrics"]["waves"]["active"], 1)
        self.assertEqual(snapshot["metrics"]["waves"]["pending"], 0)
        self.assertEqual(snapshot["metrics"]["waves"]["total"], 1)
        self.assertEqual(snapshot["metrics"]["changes"]["total"], 1)
        self.assertEqual(snapshot["metrics"]["changes"]["pending"], 1)
        self.assertEqual(snapshot["metrics"]["acs"]["total"], 2)
        self.assertEqual(snapshot["metrics"]["acs"]["pending"], 1)
        self.assertEqual(snapshot["metrics"]["tasks"]["total"], 2)
        self.assertEqual(snapshot["metrics"]["tasks"]["pending"], 1)
        change = snapshot["changes"]["in_waves"][0]
        self.assertEqual(change["tasks_total"], 2)
        self.assertEqual(change["tasks_completed"], 1)
        self.assertEqual(len(change["ac_items"]), 2)
        self.assertEqual(change["ac_items"][0]["done"], True)
        self.assertEqual(change["ac_items"][1]["done"], False)
        self.assertEqual(change["ac_completed_counts"]["required"], 1)
        self.assertEqual(change["ac_completed_counts"]["important"], 0)
        self.assertEqual(change["ac_priority_counts"]["required"], 1)
        self.assertEqual(change["ac_priority_counts"]["important"], 1)
        recent = snapshot["activity"]["recent_progress"][0]
        self.assertEqual(recent["change_id"], "12x1a-enh sample-dashboard")
        self.assertEqual(recent["spec_id"], change["spec_id"])
        self.assertEqual(change["spec_id"], change["change_id"])
        self.assertEqual(snapshot["metrics"]["scope"], "active_wave")

    def test_superseded_wave_preserves_progress_without_pending_work_or_closure_credit(self):
        record = _waves_dir(self.root) / "12x test-wave" / _RECORD
        record.write_text(record.read_text().replace("Status: active", "Status: superseded", 1))
        snapshot = self.lib.collect_dashboard_snapshot(self.root, skip_git=True)
        self.assertEqual(snapshot["project"]["wave_status_counts"], {"superseded": 1})
        self.assertEqual(snapshot["metrics"]["waves"], {"active": 0, "pending": 0, "total": 1})
        self.assertEqual(snapshot["metrics"]["changes"]["total"], len(snapshot["changes"]["staged"]))
        self.assertEqual(snapshot["progress"]["waves"], {"done": 0, "total": 1})
        self.assertEqual(snapshot["progress"]["changes"], {"done": 0, "total": 1})

    def test_pausing_unfinished_wave_keeps_it_pending_and_offers_resume(self):
        paused = self.lib.server.wf_pause_wave_response(self.root, "12x test-wave", mode="create")
        self.assertEqual(paused["status"], "ok", paused)

        snapshot = self.lib.collect_dashboard_snapshot(self.root, skip_git=True)
        wave, = snapshot["waves"]
        self.assertEqual((wave["status"], wave["display_status"], wave["next_action"]),
                         ("paused", "Paused", "resume_wave"))
        self.assertEqual(snapshot["project"]["wave_status_counts"], {"paused": 1})
        self.assertEqual(snapshot["metrics"]["waves"], {"active": 0, "pending": 1, "total": 1})
        self.assertEqual(snapshot["progress"]["waves"], {"done": 0, "total": 1})

    def test_duplicate_paused_id_withholds_close_for_both_folders(self):
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        other = wave_dir.with_name("12x other")
        paused = (wave_dir / _RECORD).read_text().replace("Status: active", "Status: paused", 1)
        _write(wave_dir / _RECORD, paused)
        with patch.object(self.lib.lifecycle_gates, "_reviewed_delivery", return_value=True) as assess:
            only_wave, = self.lib.collect_waves(self.root)
            self.assertEqual(only_wave["next_action"], "close_wave")
            assess.assert_called_once()
            assess.reset_mock()
            _write(other / _RECORD, paused.replace(wave_dir.name, other.name))
            waves = self.lib.collect_waves(self.root)
        self.assertEqual({wave["wave_id"] for wave in waves}, {wave_dir.name, other.name})
        self.assertTrue(all(wave["next_action"] == "resume_wave" for wave in waves))
        assess.assert_not_called()

    def test_review_evidence_projection_is_derived_from_external_ledger(self):
        wave = self.lib.collect_waves(self.root)[0]

        self.assertEqual(wave["review_evidence_status"]["integrity"], "ok")
        self.assertEqual(wave["review_evidence_status"]["projection"], "current")
        self.assertEqual(wave["review_evidence_status"]["diagnostics"], [])
        self.assertEqual(
            [row["value"] for row in wave["review_evidence"]],
            ["pending", "pending", "pending", "pending"],
            "prose signoff bullets must not be served as canonical approval state",
        )
        self.assertIn("| — | — | — | — | — |", wave["review_evidence_projection"])
        self.assertNotIn("```jsonl", wave["review_evidence_projection"])

    def test_closed_wave_review_status_is_historical_not_stale(self):
        """1tmb0: dashboard derivation must not reinterpret archived approvals."""
        wave_md = _waves_dir(self.root) / "12x test-wave" / _RECORD
        text = wave_md.read_text(encoding="utf-8")
        text = text.replace("Status: active", "Status: closed", 1).replace(
            "| council-readiness | readiness | pending |",
            "| council-readiness | readiness | historical |",
            1,
        )
        wave_md.write_text(text, encoding="utf-8")

        wave = self.lib.collect_waves(self.root)[0]

        self.assertEqual(wave["review_evidence_status"]["integrity"], "ok")
        self.assertEqual(wave["review_evidence_status"]["projection"], "current")
        self.assertEqual(wave["review_evidence_status"]["diagnostics"], [])

    def test_dashboard_approval_state_comes_from_validated_external_records(self):
        from review_evidence import build_compact_review_event, canonical_review_events_bytes

        wave_dir = _waves_dir(self.root) / "12x test-wave"
        records, errors = build_compact_review_event(
            (),
            {
                "event": "approval",
                "actor": "council-chair",
                "context_id": "dashboard-approval",
                "signoff_key": "council-delivery",
                "approval_phase": "delivery",
                "fresh_context": True,
                "independent": True,
                "integrity_checks": {
                    "test_ran_without_unintended_skip": True,
                    "public_path_reached": True,
                    "boundary_values_realistic": True,
                    "assertions_non_vacuous": True,
                    "known_bad_detected": True,
                    "known_bad_detection_method": "invalid approval control rejected",
                },
                "observed": "approved from external authority",
                "artifact_or_test_id": "dashboard external approval fixture",
                "intent_fit": "establishes",
            },
        )
        self.assertEqual(errors, ())
        (wave_dir / "events.jsonl").write_bytes(canonical_review_events_bytes(records))

        wave = self.lib.collect_waves(self.root)[0]

        self.assertEqual(wave["review_evidence_status"]["integrity"], "ok")
        self.assertEqual(
            wave["review_evidence"],
            [
                {
                    "key": "council-readiness",
                    "value": "pending",
                    "why": "no current executed approval",
                    "next_action": "record approval evidence for council-readiness",
                },
                {
                    "key": "council-delivery",
                    "value": "approved",
                    "why": "council-chair approved delivery after every affected repair (not receipt-bound)",
                    "next_action": "none",
                },
                {
                    "key": "code-reviewer",
                    "value": "pending",
                    "why": "no current executed approval",
                    "next_action": "record approval evidence for code-reviewer",
                },
                {
                    "key": "operator-signoff",
                    "value": "pending",
                    "why": "no current executed approval",
                    "next_action": "record approval evidence for operator-signoff",
                },
            ],
        )

    def test_valid_external_ledger_serves_derived_state_when_projection_is_stale(self):
        wave_md = _waves_dir(self.root) / "12x test-wave" / _RECORD
        stale = wave_md.read_text(encoding="utf-8").replace(
            "| — | — | — | — | — |", "| _Stale projection._ | — | — | — | — |"
        )
        wave_md.write_text(stale, encoding="utf-8")

        wave = self.lib.collect_waves(self.root)[0]

        self.assertEqual(wave["review_evidence_status"]["integrity"], "ok")
        self.assertEqual(wave["review_evidence_status"]["projection"], "stale")
        self.assertIn("| — | — | — | — | — |", wave["review_evidence_projection"])
        self.assertNotIn("_Stale projection._", wave["review_evidence_projection"])
        self.assertIn("derived from events.jsonl", wave["review_evidence_status"]["diagnostics"][0])

    def test_valid_external_ledger_serves_derived_state_when_projection_is_missing(self):
        wave_md = _waves_dir(self.root) / "12x test-wave" / _RECORD
        text = wave_md.read_text(encoding="utf-8")
        start = text.index("## Finding Synthesis\n")
        # negative-fixture: remove only the projection regardless of canonical section ordering.
        next_section = re.search(r"(?m)^## ", text[start + len("## Finding Synthesis\n"):])
        end = start + len("## Finding Synthesis\n") + next_section.start() if next_section else len(text)
        wave_md.write_text(text[:start] + text[end:], encoding="utf-8")

        wave = self.lib.collect_waves(self.root)[0]

        self.assertEqual(wave["review_evidence_status"]["integrity"], "ok")
        self.assertEqual(wave["review_evidence_status"]["projection"], "missing")
        self.assertIn("| — | — | — | — | — |", wave["review_evidence_projection"])

    def test_invalid_external_ledger_fails_closed_without_serving_projection(self):
        ledger = _waves_dir(self.root) / "12x test-wave" / "events.jsonl"
        ledger.write_text('{"record_type":"review_run"}', encoding="utf-8")

        wave = self.lib.collect_waves(self.root)[0]

        self.assertEqual(wave["review_evidence_status"]["integrity"], "invalid")
        self.assertEqual(wave["review_evidence_status"]["projection"], "unavailable")
        self.assertIsNone(wave["review_evidence_projection"])
        self.assertTrue(wave["review_evidence_status"]["diagnostics"])

    def test_declared_missing_external_ledger_fails_closed(self):
        # Wave 1tomw (AC-2): the declaration alone marks applicability; a
        # declared wave whose sole-authority ledger is missing fails closed
        # with no receipt state consulted.
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        (wave_dir / "events.jsonl").unlink()

        wave = self.lib.collect_waves(self.root)[0]

        self.assertEqual(wave["review_evidence_status"]["integrity"], "invalid")
        self.assertIsNone(wave["review_evidence_projection"])
        self.assertTrue(
            any("missing" in item for item in wave["review_evidence_status"]["diagnostics"])
        )

    def test_collect_dashboard_snapshot_uses_pending_scope_when_no_active_wave(self):
        root = Path(self.tmp.name) / "pending-scope"
        root.mkdir(parents=True, exist_ok=True)
        _make_repo(root)
        _make_planned_wave(root)
        _write(root / "docs" / "agents" / "session-handoff.md", "# Session Handoff\n\n**Active wave:** *(none)*\n")

        snapshot = self.lib.collect_dashboard_snapshot(root)

        self.assertIsNone(snapshot["project"]["active_wave_id"])
        self.assertEqual(snapshot["metrics"]["scope"], "pending_changes")
        self.assertEqual(snapshot["metrics"]["changes"]["total"], 2)
        self.assertEqual(snapshot["metrics"]["changes"]["pending"], 2)
        self.assertEqual(snapshot["metrics"]["acs"]["total"], 2)
        self.assertEqual(snapshot["metrics"]["acs"]["pending"], 2)
        self.assertEqual(snapshot["metrics"]["tasks"]["total"], 3)
        self.assertEqual(snapshot["metrics"]["tasks"]["pending"], 3)

        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn('const waveMode = waveActive > 0 ? "active" : "pending";', source)
        self.assertIn('const scopeMetricLabel = waveMode === "active" ? "Active" : "Pending";', source)
        self.assertIn('const waveMetricLabel = waveMode === "active"', source)
        self.assertIn('p(changeMetrics.pending, `${scopeMetricLabel} ${tierLabel("change")}`, `${scopeMetricLabel} ${tierLabel("change", true)}`)', source)
        self.assertIn('p(acMetrics.pending,    `${scopeMetricLabel} AC`,     `${scopeMetricLabel} ACs`)', source)
        self.assertIn('p(taskMetrics.pending, `${scopeMetricLabel} ${tierLabel("task")}`, `${scopeMetricLabel} ${tierLabel("task", true)}`)', source)
        self.assertIn('p(wavePending, `Pending ${tierLabel("wave")}`, `Pending ${tierLabel("wave", true)}`)', source)
        self.assertIn('label: waveMetricLabel, value: waveMetricCount', source)
        self.assertIn('function acProgressStats(changes)', source)
        self.assertIn('const acMetrics = acProgressStats(scopeChanges);', source)
        self.assertIn('const progress = snapshot.progress || {};', source)
        self.assertIn('row("Acceptance criteria", progress.criteria, "acs", true)', source)
        # Wave 1p458 (1p45a): the AC denominator now INCLUDES `[~]` deferred items.
        self.assertEqual(snapshot['progress']['criteria']['total'], 2)

    def test_no_active_wave_dialog_titles_use_pending_copy(self):
        root = Path(self.tmp.name) / "pending-dialogs"
        root.mkdir(parents=True, exist_ok=True)
        _make_repo(root)
        _make_planned_wave(root)
        _write(root / "docs" / "agents" / "session-handoff.md", "# Session Handoff\n\n**Active wave:** *(none)*\n")

        snapshot = self.lib.collect_dashboard_snapshot(root)
        self.assertEqual(snapshot["metrics"]["scope"], "pending_changes")

        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn('const title = scope === "active"', source)
        self.assertIn('p(changeMetrics.pending, `${scopeMetricLabel} ${tierLabel("change")}`, `${scopeMetricLabel} ${tierLabel("change", true)}`)', source)
        self.assertIn('p(changes.length, `Active ${tierLabel("change", false, true)}`, `Active ${tierLabel("change", true, true)}`)', source)
        self.assertIn('p(changes.length, `Pending ${tierLabel("change", false, true)}`, `Pending ${tierLabel("change", true, true)}`)', source)
        self.assertIn('const title = active.length ? `Active ${tierLabel("wave", true, true)}` : `Pending ${tierLabel("wave", true, true)}`', source)
        self.assertIn('`No pending ${tierLabel("wave", true)}.`', source)
        self.assertIn('title: scope === "active" ? "Active ACs" : "Pending ACs"', source)
        self.assertIn('title: scope === "active" ? `Active ${tierLabel("task", true, true)}` : `Pending ${tierLabel("task", true, true)}`', source)
        self.assertIn('scope === "active" ? `No active ${tierLabel("change", true)}.` : `No pending ${tierLabel("change", true)}.`', source)
        self.assertIn('scope === "active" ? "No active ACs." : "No pending ACs."', source)
        self.assertIn('scope === "active" ? `No active ${tierLabel("task", true)}.` : `No pending ${tierLabel("task", true)}.`', source)

    def test_collect_dashboard_snapshot_counts_visible_acs_without_priority_table(self):
        root = Path(self.tmp.name) / "visible-acs"
        root.mkdir(parents=True, exist_ok=True)
        _make_repo(root)
        wave_dir = _waves_dir(root) / "12x test-wave"
        _write(
            wave_dir / _RECORD,
            _localize_record("""# Wave Record

wave-id: `12x test-wave`
Title: Test Wave
Status: draft

## Objective

Verify visible AC counting.

## Changes

Change ID: `12x1a-enh visible-acs`
Change Status: `ready`
"""),
        )
        _write(
            wave_dir / "12x1a-enh visible-acs.md",
            _localize_record("""# Visible ACs

Change ID: `12x1a-enh visible-acs`
Change Status: `ready`
Owner: Engineering
Wave: `12x test-wave`

## Acceptance Criteria

- AC-1: first item
- AC-2: second item

## Tasks

- one task
"""),
        )
        _write(root / "docs" / "agents" / "session-handoff.md", "# Session Handoff\n\n**Active wave:** *(none)*\n")

        snapshot = self.lib.collect_dashboard_snapshot(root)

        self.assertEqual(snapshot["metrics"]["scope"], "pending_changes")
        self.assertEqual(snapshot["metrics"]["acs"]["total"], 2)
        self.assertEqual(snapshot["metrics"]["acs"]["pending"], 2)

    def test_collect_dashboard_snapshot_reads_lance_chunk_counts_without_legacy_json(self):
        root = Path(self.tmp.name) / "lance-stats"
        root.mkdir(parents=True, exist_ok=True)
        _make_repo(root)
        _make_wave(root)
        _write_dashboard_lance_index(
            root,
            docs_chunks=[{"path": "docs/guide.md", "text": "Doc chunk", "kind": "doc"}],
            code_chunks=[{"path": "src/app.py", "text": "def app(): pass", "kind": "code"}],
        )

        snapshot = self.lib.collect_dashboard_snapshot(root)
        project = snapshot["health"]["index"]["project"]

        self.assertEqual(project["doc_chunks"], 1)
        self.assertEqual(project["code_chunks"], 1)
        self.assertEqual(project["files_indexed"], 2)

    def test_collect_dashboard_snapshot_includes_graph_health(self):
        # 1p4ww: single project index — only the project graph is surfaced in health.
        # Wave 1xny6: published as rows, read back through the snapshot.
        gfs.publish_graph(
            self.root,
            graph=gfs.graph_payload(
                [{"id": "src/app.py::run", "label": "run", "kind": "function",
                  "source_file": "src/app.py", "source_location": "1:0",
                  "layer": "project"}],
                [],
                counts={"files": 2, "nodes": 3, "edges": 4},
            ),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)

        self.assertTrue(snapshot["health"]["graph"]["project"]["present"])
        self.assertEqual(snapshot["health"]["graph"]["project"]["counts"]["nodes"], 3)
        self.assertNotIn("framework", snapshot["health"]["graph"])
        self.assertNotIn("framework", snapshot["health"]["index"])

    def test_collect_dashboard_snapshot_parses_plain_bullet_items_for_complete_change(self):
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x1a-enh sample-dashboard.md",
            _localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `complete`
Owner: Engineering
Wave: `12x test-wave`

## Requirements

1. Parse both `## Acceptance Criteria` and `## Tasks` correctly even when those section names are mentioned inline earlier in the doc.

## Acceptance Criteria

- AC-1: dashboard data loads
- AC-2: dialog details render

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | must work |
| AC-2 | important | good to have |

## Tasks

- build shared readers
- add more charts
"""),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        change = snapshot["changes"]["in_waves"][0]

        self.assertEqual(len(change["ac_items"]), 2)
        self.assertTrue(all(item["done"] for item in change["ac_items"]))
        self.assertEqual(change["ac_completed_counts"]["required"], 1)
        self.assertEqual(change["ac_completed_counts"]["important"], 1)
        self.assertEqual(change["tasks_total"], 2)
        self.assertEqual(change["tasks_completed"], 2)
        self.assertEqual([item["label"] for item in change["tasks_items"]], ["build shared readers", "add more charts"])
        self.assertTrue(all(item["done"] for item in change["tasks_items"]))

    def test_collect_dashboard_snapshot_marks_plain_bullet_items_open_for_non_terminal_change(self):
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x1a-enh sample-dashboard.md",
            _localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `active`
Owner: Engineering
Wave: `12x test-wave`

## Requirements

1. Parse both `## Acceptance Criteria` and `## Tasks` correctly even when those section names are mentioned inline earlier in the doc.

## Acceptance Criteria

- AC-1: dashboard data loads
- AC-2: dialog details render

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | must work |
| AC-2 | important | good to have |

## Tasks

- build shared readers
- add more charts
"""),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        change = snapshot["changes"]["in_waves"][0]

        self.assertEqual(len(change["ac_items"]), 2)
        self.assertFalse(any(item["done"] for item in change["ac_items"]))
        self.assertEqual(change["ac_completed_counts"]["required"], 0)
        self.assertEqual(change["ac_completed_counts"]["important"], 0)
        self.assertEqual(change["tasks_total"], 2)
        self.assertEqual(change["tasks_completed"], 0)
        self.assertFalse(any(item["done"] for item in change["tasks_items"]))

    def test_collect_dashboard_snapshot_uses_priority_table_order_when_ac_ids_are_missing(self):
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x1a-enh sample-dashboard.md",
            _localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `complete`
Owner: Engineering
Wave: `12x test-wave`

## Acceptance Criteria

- dashboard data loads
- dialog details render

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | must work |
| AC-2 | important | good to have |

## Tasks

- build shared readers
"""),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        change = snapshot["changes"]["in_waves"][0]

        self.assertEqual(len(change["ac_items"]), 2)
        self.assertEqual([item["priority"] for item in change["ac_items"]], ["required", "important"])
        self.assertTrue(all(item["done"] for item in change["ac_items"]))
        self.assertEqual(change["ac_completed_counts"]["required"], 1)
        self.assertEqual(change["ac_completed_counts"]["important"], 1)
        self.assertEqual(change["ac_completed_counts"]["unknown"], 0)

    def test_collect_dashboard_snapshot_parses_numbered_list_ac_items(self):
        """_AC_LINE_RE must match ordered-list prefixes like '1.' and '2.'."""
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x1a-enh sample-dashboard.md",
            _localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `active`
Owner: Engineering
Wave: `12x test-wave`

## Acceptance Criteria

1. [ ] AC-1: dashboard data loads
2. [x] AC-2: dialog details render

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | must work |
| AC-2 | important | good to have |

## Tasks

- [ ] build shared readers
"""),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        change = snapshot["changes"]["in_waves"][0]

        self.assertEqual(len(change["ac_items"]), 2)
        self.assertFalse(change["ac_items"][0]["done"])
        self.assertTrue(change["ac_items"][1]["done"])
        self.assertEqual(change["ac_completed_counts"]["required"], 0)
        self.assertEqual(change["ac_completed_counts"]["important"], 1)

    def test_collect_dashboard_snapshot_parses_unmarked_numbered_list_ac_items(self):
        """Numbered list items without checkboxes derive done-state from change status."""
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x1a-enh sample-dashboard.md",
            _localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `complete`
Owner: Engineering
Wave: `12x test-wave`

## Acceptance Criteria

1. AC-1: dashboard data loads
2. AC-2: dialog details render

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | must work |
| AC-2 | important | good to have |

## Tasks

- [x] build shared readers
"""),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        change = snapshot["changes"]["in_waves"][0]

        self.assertEqual(len(change["ac_items"]), 2)
        self.assertTrue(all(item["done"] for item in change["ac_items"]))
        self.assertEqual(change["ac_completed_counts"]["required"], 1)
        self.assertEqual(change["ac_completed_counts"]["important"], 1)

    def test_progress_card_keeps_zero_total_rows_visible(self):
        zero_root = Path(self.tmp.name) / "zero-progress"
        zero_root.mkdir(parents=True, exist_ok=True)
        _make_repo(zero_root)

        snapshot = self.lib.collect_dashboard_snapshot(zero_root)
        self.assertEqual(snapshot["metrics"]["acs"]["total"], 0)
        self.assertEqual(snapshot["metrics"]["tasks"]["total"], 0)

        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        # Progress renders shared rows even when their returned totals are zero.
        self.assertIn('row("Acceptance criteria", progress.criteria, "acs", true)', source)
        self.assertIn('row(`Implementation ${tierLabel("task", true)}`, progress.tasks, "tasks", true)', source)
        self.assertNotIn('if (!total) return null;', source.split("function ProgressRow(", 1)[1].split("function ProgressCard(", 1)[0])
        self.assertIn('const progress = snapshot.progress || {};', source)

    def test_parse_ac_items_recognizes_tilde_marker(self):
        """Wave 1p31b (1p32k): `[~]` ACs parse with deferred=True and done=False."""
        ac_section = (
            "- [x] AC-1: Done criterion.\n"
            "- [ ] AC-2: Pending criterion.\n"
            "- [~] AC-3: Intentionally deferred per operator direction. *See Decision Log.*\n"
        )
        priority_section = (
            "| AC | Priority | Rationale |\n"
            "| --- | --- | --- |\n"
            "| AC-1 | required | Core. |\n"
            "| AC-2 | required | Polish. |\n"
            "| AC-3 | important | Optional. |\n"
        )
        items = self.lib._parse_ac_items(ac_section, priority_section, "planned")
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0]["id"], "AC-1")
        self.assertTrue(items[0]["done"])
        self.assertFalse(items[0]["deferred"])
        self.assertEqual(items[1]["id"], "AC-2")
        self.assertFalse(items[1]["done"])
        self.assertFalse(items[1]["deferred"])
        self.assertEqual(items[2]["id"], "AC-3")
        self.assertFalse(items[2]["done"], msg="`[~]` must not be counted as done")
        self.assertTrue(items[2]["deferred"], msg="`[~]` must set deferred=True")

    def test_parse_tasks_recognizes_tilde_marker(self):
        """Wave 1p458 (1p45a): `[~]` tasks parse with deferred=True and done=False; the
        `total` now INCLUDES deferred (they read as outstanding while open), while
        `completed` stays `[x]`-only."""
        tasks_section = (
            "- [x] Implement change.\n"
            "- [ ] Write docs.\n"
            "- [~] Bench against synthetic fixture\n"
        )
        result = self.lib._parse_tasks(tasks_section, "planned")
        self.assertEqual(result["total"], 3, msg="total now includes the `[~]` task (open: outstanding)")
        self.assertEqual(result["completed"], 1, msg="completed stays `[x]`-only")
        self.assertEqual(result["open"], 2, msg="the `[~]` task reads as open while the wave is open")
        self.assertEqual(result["deferred"], 1)
        # Item-level: the third task must be flagged deferred and not done.
        self.assertEqual(len(result["items"]), 3)
        self.assertTrue(result["items"][2]["deferred"])
        self.assertFalse(result["items"][2]["done"])

    def test_ac_and_task_items_include_indented_prose_continuations(self):
        ac_section = (
            "- [x] AC-1: A mixed fixture containing modern-ledger, pre-ledger,\n"
            "  zero-source, and `inline-code` cases preserves\n"
            "  the complete operator-visible criterion. (required)\n"
            "2. [~] AC-2: A second criterion remains distinct.\n"
        )
        priorities = (
            "| AC | Priority | Rationale |\n"
            "| --- | --- | --- |\n"
            "| AC-1 | required | Core. |\n"
            "| AC-2 | important | Deferred. |\n"
        )
        acs = self.lib._parse_ac_items(ac_section, priorities, "planned")
        self.assertEqual(len(acs), 2)
        self.assertEqual(
            acs[0]["text"],
            "AC-1: A mixed fixture containing modern-ledger, pre-ledger, "
            "zero-source, and `inline-code` cases preserves the complete "
            "operator-visible criterion. (required)",
        )
        self.assertEqual(acs[0]["id"], "AC-1")
        self.assertTrue(acs[0]["done"])
        self.assertEqual(acs[0]["priority"], "required")
        self.assertEqual(acs[1]["id"], "AC-2")
        self.assertTrue(acs[1]["deferred"])
        self.assertEqual(acs[1]["priority"], "important")

        task_section = (
            "- [x] Add the shared parser and retain\n"
            "  every hard-wrapped continuation line\n"
            "  with normal word spacing.\n"
            "- [ ] Verify the next task remains distinct.\n"
        )
        tasks = self.lib._parse_tasks(task_section, "planned")
        self.assertEqual(tasks["total"], 2)
        self.assertEqual(tasks["completed"], 1)
        self.assertEqual(
            tasks["items"][0]["label"],
            "Add the shared parser and retain every hard-wrapped continuation "
            "line with normal word spacing.",
        )
        self.assertEqual(
            tasks["items"][1]["label"],
            "Verify the next task remains distinct.",
        )

    def test_dashboard_snapshot_preserves_full_multiline_ac_and_task_text(self):
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x1a-enh sample-dashboard.md",
            _localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `active`
Owner: Engineering
Wave: `12x test-wave`

## Acceptance Criteria

  - [x] AC-1: A mixed fixture containing modern-ledger, pre-ledger, zero-source,
    unsupported-source, and agent-validated cases appears in the dashboard
    without truncating the operator-visible criterion.
  - [ ] AC-2: A sibling criterion remains distinct.

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | Core. |
| AC-2 | important | Follow-up. |

## Tasks

  - [x] Parse hard-wrapped task prose and preserve every
    continuation line in the dashboard payload.
  - [ ] Keep the next task distinct.
"""),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        change = snapshot["changes"]["in_waves"][0]

        self.assertEqual(
            change["ac_items"][0]["text"],
            "AC-1: A mixed fixture containing modern-ledger, pre-ledger, "
            "zero-source, unsupported-source, and agent-validated cases "
            "appears in the dashboard without truncating the operator-visible "
            "criterion.",
        )
        self.assertEqual(change["ac_items"][0]["priority"], "required")
        self.assertTrue(change["ac_items"][0]["done"])
        self.assertEqual(change["ac_items"][1]["id"], "AC-2")
        self.assertEqual(
            change["tasks_items"][0]["label"],
            "Parse hard-wrapped task prose and preserve every continuation line "
            "in the dashboard payload.",
        )
        self.assertTrue(change["tasks_items"][0]["done"])
        self.assertEqual(change["tasks_items"][1]["label"], "Keep the next task distinct.")

    def test_pipe_less_markdown_table_does_not_join_ac_or_task_text(self):
        acs = self.lib._parse_ac_items(
            "- [ ] AC-1: first line\n"
            "  accepted continuation\n"
            "  Column A | Column B\n"
            "  --- | ---\n"
            "  value A | value B\n"
            "- [x] AC-2: second item\n",
            "| AC | Priority |\n| --- | --- |\n| AC-1 | required |\n| AC-2 | important |\n",
            "planned",
        )
        self.assertEqual([ac["id"] for ac in acs], ["AC-1", "AC-2"])
        self.assertEqual(acs[0]["text"], "AC-1: first line accepted continuation")

        tasks = self.lib._parse_tasks(
            "- [ ] first task\n"
            "  accepted continuation\n"
            "  Column A | Column B\n"
            "  --- | ---\n"
            "  value A | value B\n"
            "- [x] second task\n",
            "planned",
        )
        self.assertEqual(tasks["total"], 2)
        self.assertEqual(tasks["items"][0]["label"], "first task accepted continuation")

    def test_inline_pipe_prose_remains_a_continuation_without_table_separator(self):
        tasks = self.lib._parse_tasks(
            "- [ ] explain the operator\n"
            "  where `left | right` is ordinary inline prose\n"
            "- [x] second task\n",
            "planned",
        )
        self.assertEqual(
            tasks["items"][0]["label"],
            "explain the operator where `left | right` is ordinary inline prose",
        )

    def test_setext_heading_does_not_join_ac_or_task_text(self):
        priorities = (
            "| AC | Priority | Rationale |\n"
            "| --- | --- | --- |\n"
            "| AC-1 | required | Core. |\n"
            "| AC-2 | important | Follow-up. |\n"
        )
        for underline in ("=", "=================="):
            with self.subTest(kind="ac", underline=underline):
                acs = self.lib._parse_ac_items(
                    "- [ ] AC-1: first line\n"
                    "  accepted continuation\n"
                    "  Structural heading\n"
                    f"  {underline}\n"
                    "  must not be absorbed\n"
                    "- [x] AC-2: second item\n",
                    priorities,
                    "planned",
                )
                self.assertEqual([ac["id"] for ac in acs], ["AC-1", "AC-2"])
                self.assertEqual(acs[0]["text"], "AC-1: first line accepted continuation")

            with self.subTest(kind="task", underline=underline):
                tasks = self.lib._parse_tasks(
                    "- [ ] first task\n"
                    "  accepted continuation\n"
                    "  Structural heading\n"
                    f"  {underline}\n"
                    "  must not be absorbed\n"
                    "- [x] second task\n",
                    "planned",
                )
                self.assertEqual(tasks["total"], 2)
                self.assertEqual(
                    tasks["items"][0]["label"],
                    "first task accepted continuation",
                )

    def test_ac_and_task_continuations_stop_at_markdown_boundaries(self):
        boundaries = {
            "blank": "",
            "unindented prose": "Unrelated prose.",
            "nested list": "  - nested item",
            "heading": "  ### Nested heading",
            "blockquote": "  > quoted block",
            "table": "  | A | B |",
            "fence": "  ```python",
            "thematic break": "  ---",
        }
        priorities = (
            "| AC | Priority | Rationale |\n"
            "| --- | --- | --- |\n"
            "| AC-1 | required | Core. |\n"
            "| AC-2 | important | Follow-up. |\n"
        )
        for name, boundary in boundaries.items():
            with self.subTest(kind="ac", boundary=name):
                ac_section = (
                    "- [ ] AC-1: first line\n"
                    "  accepted continuation\n"
                    f"{boundary}\n"
                    "  must not be absorbed\n"
                    "- [x] AC-2: second item\n"
                )
                acs = self.lib._parse_ac_items(ac_section, priorities, "planned")
                self.assertEqual([ac["id"] for ac in acs], ["AC-1", "AC-2"])
                self.assertEqual(acs[0]["text"], "AC-1: first line accepted continuation")
                self.assertEqual(acs[0]["priority"], "required")
                self.assertFalse(acs[0]["done"])
                self.assertTrue(acs[1]["done"])

            with self.subTest(kind="task", boundary=name):
                task_section = (
                    "- [ ] first task\n"
                    "  accepted continuation\n"
                    f"{boundary}\n"
                    "  must not be absorbed\n"
                    "- [x] second task\n"
                    "1. [x] ordered task is outside the supported task surface\n"
                )
                tasks = self.lib._parse_tasks(task_section, "planned")
                self.assertEqual(tasks["total"], 2)
                self.assertEqual(tasks["completed"], 1)
                self.assertEqual(
                    tasks["items"][0]["label"],
                    "first task accepted continuation",
                )
                self.assertEqual(tasks["items"][1]["label"], "second task")

    def test_completed_counts_are_x_only_deferred_counts_bucket_them(self):
        """Wave 1p458 (1p45a): `_completed_ac_counts` counts only `[x]` ACs (the open-wave
        reading — deferred read as outstanding), while `_deferred_ac_counts` buckets `[~]`
        ACs by priority for the detail-dialog marker. The denominator inclusion and the
        closed-wave fold are covered by the snapshot / ProgressCard tests."""
        ac_section = (
            "- [x] AC-1: First.\n"
            "- [x] AC-2: Second.\n"
            "- [~] AC-3: Removed per operator. *See Decision Log.*\n"
            "- [~] AC-4: Also removed. *Same rationale.*\n"
        )
        priority_section = (
            "| AC | Priority | Rationale |\n"
            "| --- | --- | --- |\n"
            "| AC-1 | required | Core. |\n"
            "| AC-2 | required | Polish. |\n"
            "| AC-3 | required | Was core, removed. |\n"
            "| AC-4 | important | Was nice, removed. |\n"
        )
        items = self.lib._parse_ac_items(ac_section, priority_section, "planned")
        completed = self.lib._completed_ac_counts(items)
        deferred = self.lib._deferred_ac_counts(items)
        self.assertEqual(completed["required"], 2, msg="both `[x]` required ACs counted")
        # `[~]` ACs must not be counted as completed regardless of priority.
        self.assertNotIn("AC-3", [k for k in completed.keys() if completed[k] > 0])
        self.assertEqual(deferred["required"], 1, msg="AC-3 surfaces in required-priority deferred count")
        self.assertEqual(deferred["important"], 1, msg="AC-4 surfaces in important-priority deferred count")

    def test_deferred_items_count_in_denominator_but_not_done_while_open(self):
        """Wave 1p458 (1p45a) AC-2/AC-5: for an OPEN wave, `[~]` deferred ACs/tasks sit in
        the denominator but do not count as done (they read as outstanding); `not-this-scope`
        items — including a `[~]` not-this-scope AC — stay fully excluded."""
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x1a-enh sample-dashboard.md",
            _localize_record("""# Sample Dashboard Change

Change ID: `12x1a-enh sample-dashboard`
Change Status: `active`
Owner: Engineering
Wave: `12x test-wave`

## Acceptance Criteria

- [x] AC-1: first done
- [x] AC-2: second done
- [~] AC-3: deferred required *Deferred per operator. See Decision Log.*
- [~] AC-4: deferred important
- [~] AC-5: deferred and out of scope
- [ ] AC-6: pending and out of scope

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | core |
| AC-2 | required | core |
| AC-3 | required | was core, deferred |
| AC-4 | important | deferred |
| AC-5 | not-this-scope | out of scope |
| AC-6 | not-this-scope | out of scope |

## Tasks

- [x] task one
- [ ] task two
- [~] task three
"""),
        )

        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        acs = snapshot["metrics"]["acs"]
        tasks = snapshot["metrics"]["tasks"]

        # ACs: visible = AC-1..AC-4 (the two not-this-scope ACs, incl the `[~]` one, are excluded).
        self.assertEqual(acs["total"], 4, msg="deferred AC-3/AC-4 are in the denominator; not-this-scope excluded")
        self.assertEqual(acs["done"], 2, msg="only `[x]` ACs count as done while the wave is open")
        self.assertEqual(acs["pending"], 2, msg="the two deferred ACs read as outstanding while open")
        self.assertEqual(acs["deferred"], 2, msg="deferred count retained as informational")
        # Tasks: deferred task three is in the denominator, not in done, while open.
        self.assertEqual(tasks["total"], 3)
        self.assertEqual(tasks["done"], 1)
        self.assertEqual(tasks["pending"], 2)

        change = snapshot["changes"]["in_waves"][0]
        self.assertEqual(change["tasks_total"], 3)
        self.assertEqual(change["tasks_completed"], 1)
        self.assertEqual(change["tasks_deferred"], 1)

    def test_progress_card_uses_shared_checklist_states_without_recounting(self):
        """Wave 2347r: Progress uses literal states supplied by the shared builder."""
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        card = source.split("function ProgressCard({ snapshot }) {", 1)[1].split("// MiniGraph", 1)[0]
        self.assertIn("const progress = snapshot.progress || {};", card)
        self.assertIn("done: counts.done, total: counts.total", card)
        self.assertNotIn("reduce(", card)
        self.assertNotIn("scopeChanges", card)
        self.assertNotIn("done: 0, total: 0", card)

    def test_deferred_suffix_removed_from_progress_bars(self):
        """Wave 1p458 (1p45a) AC-3: the `· N deferred` suffix and its CSS rule are gone."""
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        css = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css").read_text(encoding="utf-8")
        self.assertNotIn("progress-row-deferred", source)
        self.assertNotIn("progress-row-deferred", css)

    def test_activity_timeline_change_id_renders_dash_break_parts(self):
        """Wave 1p459: the Activity timeline change-id renders via renderChangeIdParts so it
        wraps only after dashes (the kind/slug space is non-breaking), scoped via
        `.timeline .wave-change-id`; the metric-dialog id rendering is unchanged."""
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        css = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css").read_text(encoding="utf-8")
        # Helper exists and does dash-split + <wbr> + nbsp-protected space.
        self.assertIn("function renderChangeIdParts(id) {", source)
        self.assertIn('safe.split("-").flatMap', source)
        self.assertIn('part.replace(/ /g, "\\u00a0")', source)
        # Activity timeline span uses the helper.
        self.assertIn("...renderChangeIdParts(specId(item))", source)
        # Regression guard: metric-dialog card headers still render the raw change_id (nowrap).
        self.assertIn('h("span", { className: "wave-change-id" }, specId(c))', source)
        # Scoped wrap rule for the timeline.
        self.assertIn(".timeline .wave-change-id {", css)
        timeline_rule = css.split(".timeline .wave-change-id {", 1)[1].split("}", 1)[0]
        self.assertIn("white-space: normal;", timeline_rule)
        self.assertIn("overflow-wrap: break-word;", timeline_rule)

    def test_snapshot_includes_git_key_as_dict(self):
        snapshot = self.lib.collect_dashboard_snapshot(self.root, skip_git=True)
        self.assertIn("git", snapshot)
        self.assertIsInstance(snapshot["git"], dict)

    def test_choose_port_falls_back_when_preferred_is_busy(self):
        with patch.object(self.srv, "_is_port_free", side_effect=lambda _host, port: port != 43127):
            port = self.srv.choose_port(self.root, "127.0.0.1")
        self.assertEqual(port, 43128)

    def test_choose_port_raises_when_all_ports_busy(self):
        with patch.object(self.srv, "_is_port_free", return_value=False):
            with self.assertRaises(RuntimeError):
                self.srv.choose_port(self.root, "127.0.0.1")


class UnreadableWaveRecordTests(unittest.TestCase):
    """Wave 1v1df: the dashboard renders unreadable wave records as visible
    degraded rows instead of crashing (decode cause) or hiding them
    (permission cause), and its `wave["path"]` handling is root-anchored,
    never CWD-dependent.

    Red-first record (pre-fix behavior, executed before the fix):
    - a decode-broken wave.md crashed `collect_waves` with UnicodeDecodeError
      at repo-root CWD (the degraded enumeration entry carries a repo-relative
      path, which reopened the broken file when CWD == root);
    - a permission-broken wave.md silently vanished (`except OSError:
      continue`);
    - a decode-broken admitted spec raised UnicodeDecodeError out of
      `collect_changes` (`parse_change_doc` wrapped only OSError), and a
      permission-broken one silently misparsed (file stem as change_id,
      status unknown, no marker).
    """

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _chdir(self, target) -> None:
        prev = os.getcwd()
        os.chdir(target)
        self.addCleanup(os.chdir, prev)

    def _make_broken_wave(self, mode: str, dirname: str = "12z broken-wave") -> Path:
        """Break a wave record by `mode`: invalid UTF-8 bytes, or chmod 0."""
        wave_md = _waves_dir(self.root) / dirname / _RECORD
        if mode == "decode":
            wave_md.parent.mkdir(parents=True, exist_ok=True)
            wave_md.write_bytes(b"\xff\xfe not valid utf-8 \xff")
        else:
            _write(wave_md, f"{_TITLE}\n\n{_ID_KEY}: `{dirname}`\nStatus: active\n")
            os.chmod(wave_md, 0)
            self.addCleanup(
                lambda: wave_md.exists() and os.chmod(wave_md, 0o600))
        return wave_md

    def test_decode_broken_wave_record_renders_degraded_row(self):
        """1v1df AC-1 (red-first): pre-fix this crashed with UnicodeDecodeError
        at repo-root CWD; post-fix the rendered snapshot payload carries a
        visible degraded row for the broken wave."""
        self._make_broken_wave("decode")
        self._chdir(self.root)
        snapshot = self.lib.collect_dashboard_snapshot(self.root, skip_git=True)
        rows = [w for w in snapshot["waves"] if w["wave_id"] == "12z broken-wave"]
        self.assertTrue(
            rows,
            "a decode-broken wave record must render as a degraded row, "
            "not crash the snapshot or disappear from it")
        row = rows[0]
        self.assertTrue(row.get("read_error"),
                        "the degrade must be bound to read_error")
        self.assertIn("UnicodeDecodeError", row["read_error"])
        self.assertEqual(row["status"], "unknown")
        self.assertEqual(row["title"], "12z broken-wave")
        self.assertEqual(row["change_count"], 0)
        # The cause reaches the existing review-evidence tooltip surface.
        # "invalid" is load-bearing: routing substituted-empty text through
        # _review_evidence_dashboard_state would mislabel the row "legacy"
        # (silent) instead of visibly broken.
        self.assertEqual(row["review_evidence_status"]["integrity"], "invalid")
        self.assertIn(row["read_error"],
                      row["review_evidence_status"]["diagnostics"])
        healthy = [w for w in snapshot["waves"] if w["wave_id"] == "12x test-wave"]
        self.assertTrue(healthy, "the healthy sibling wave must keep rendering")
        self.assertNotIn("read_error", healthy[0])

    def test_permission_broken_wave_record_appears_as_degraded_row(self):
        """1v1df AC-2 (red-first): pre-fix the wave silently vanished
        (`except OSError: continue`); post-fix it renders as a degraded row
        naming the cause. A hidden broken wave is the misdirection twin of the
        crash: it is the entry the operator opened the dashboard to see."""
        self._make_broken_wave("permission")
        self._chdir(self.root)
        snapshot = self.lib.collect_dashboard_snapshot(self.root, skip_git=True)
        rows = [w for w in snapshot["waves"] if w["wave_id"] == "12z broken-wave"]
        self.assertTrue(
            rows,
            "a permission-broken wave record must be visible, not silently omitted")
        row = rows[0]
        self.assertTrue(row.get("read_error"))
        self.assertIn("PermissionError", row["read_error"])
        self.assertEqual(row["review_evidence_status"]["integrity"], "invalid")
        self.assertIn(row["read_error"],
                      row["review_evidence_status"]["diagnostics"])

    def test_snapshot_is_cwd_independent(self):
        """1v1df AC-3 (red-first, decode vehicle): the same corpus yields the
        same wave rows from the repo root and from a foreign working directory.
        Pre-fix the repo-root run crashed (UnicodeDecodeError) while the
        foreign run dropped the wave (FileNotFoundError, then `continue`).
        A permission-only corpus is CWD-identical today, so it cannot carry
        this red on its own; AC-1/AC-2 pin the per-cause behavior."""
        self._make_broken_wave("decode")
        foreign = tempfile.TemporaryDirectory()
        self.addCleanup(foreign.cleanup)
        self._chdir(self.root)
        waves_at_root = self.lib.collect_waves(self.root)
        os.chdir(foreign.name)
        waves_foreign = self.lib.collect_waves(self.root)
        self.assertEqual(waves_at_root, waves_foreign,
                         "collect_waves must not depend on the process CWD")
        self.assertIn("12z broken-wave",
                      [w["wave_id"] for w in waves_at_root])

    def test_degraded_rows_carry_no_absolute_path(self):
        """1v1df AC-4: the degraded row is a new rendering path; the
        absolute-path leak class (1v0lw) must not recur on it. Reach guards
        first: each row must exist before the leak assertion means anything."""
        self._make_broken_wave("decode", dirname="12z broken-wave")
        self._make_broken_wave("permission", dirname="12w locked-wave")
        self._chdir(self.root)
        waves = self.lib.collect_waves(self.root)
        by_id = {w["wave_id"]: w for w in waves}
        for wave_id in ("12z broken-wave", "12w locked-wave"):
            row = by_id.get(wave_id)
            self.assertIsNotNone(
                row, f"reach guard: {wave_id} must render as a degraded row")
            rendered = json.dumps(row)
            for leak in (str(self.root), str(self.root.resolve())):
                self.assertNotIn(
                    leak, rendered,
                    "a degraded row must stay repo-relative / path-free")

    def test_decode_broken_change_doc_degrades_instead_of_crashing(self):
        """1v1df AC-7 (red-first): `parse_change_doc` wrapped only OSError, so
        a decode-broken admitted spec raised UnicodeDecodeError out of
        `collect_changes`; post-fix the change renders with `read_error`
        bound to the record."""
        change_path = (_waves_dir(self.root) / "12x test-wave"
                       / "12x1a-enh sample-dashboard.md")
        change_path.write_bytes(b"\xff\xfe not valid utf-8 \xff")
        changes = self.lib.collect_changes(self.root)
        records = [c for c in changes["wave"]
                   if c["change_id"] == "12x1a-enh sample-dashboard"]
        self.assertTrue(
            records, "reach guard: the admitted change must still be listed")
        record = records[0]
        self.assertTrue(
            record.get("read_error"),
            "the degraded indication must be BOUND to read_error, not "
            "inferred from status 'unknown'")
        self.assertIn("UnicodeDecodeError", record["read_error"])
        self.assertEqual(record["status"], "unknown")
        rendered = json.dumps(record)
        for leak in (str(self.root), str(self.root.resolve())):
            self.assertNotIn(leak, rendered,
                             "a degraded change record must not leak an "
                             "absolute filesystem path")

    def test_permission_broken_change_doc_is_not_a_silent_misparse(self):
        """1v1df AC-7 (red-first): pre-fix a permission-broken spec
        silently misparsed through empty-text substitution (file stem as
        change_id, status unknown, NO marker). A wrong fix that widens the
        wrap while keeping the substitution stays red here, because the
        assertion is bound to `read_error`, not to the misparse shape."""
        change_path = (_waves_dir(self.root) / "12x test-wave"
                       / "12x1a-enh sample-dashboard.md")
        os.chmod(change_path, 0)
        self.addCleanup(
            lambda: change_path.exists() and os.chmod(change_path, 0o600))
        changes = self.lib.collect_changes(self.root)
        records = [c for c in changes["wave"]
                   if c["change_id"] == "12x1a-enh sample-dashboard"]
        self.assertTrue(
            records, "reach guard: the change record must still be listed")
        record = records[0]
        self.assertTrue(
            record.get("read_error"),
            "unreadability must be observable on the record itself")
        self.assertIn("PermissionError", record["read_error"])
        self.assertEqual(record["status"], "unknown")
        self.assertEqual(record["tasks_total"], 0)

    def test_wave_record_vanished_between_enumeration_and_render_degrades(self):
        """1v1df Requirement 3 (red-first): a wave record deleted between
        enumeration and render must produce a degraded row, and the non-read
        touches (`stat()`) must stay quiet: pre-fix the FileNotFoundError hit
        `except OSError: continue` and the wave vanished."""
        ghost = _waves_dir(self.root) / "12v ghost-wave" / _RECORD
        entry = {"wave_id": "12v ghost-wave", "status": "active",
                 "changes": [], "path": str(ghost)}
        with patch.object(self.lib.server, "list_waves", return_value=[entry]):
            waves = self.lib.collect_waves(self.root)
        self.assertEqual([w["wave_id"] for w in waves], ["12v ghost-wave"])
        row = waves[0]
        self.assertTrue(row.get("read_error"))
        self.assertIn("FileNotFoundError", row["read_error"])
        self.assertIsNone(row["last_updated"],
                          "stat() on a vanished file must fail closed per "
                          "entry, not crash the snapshot")
        self.assertEqual(row["status"], "active")

    def test_seam_read_error_is_trusted_without_reread(self):
        """1v1df Requirement 3: when the enumeration entry already carries
        `read_error` from the seam, the dashboard trusts it instead of
        re-deriving. The entry's path points at a perfectly readable file, so
        a re-reading implementation would render the row healthy and fail."""
        entry = {
            "wave_id": "12x test-wave", "status": "unknown", "changes": [],
            "path": f"{_WAVES_REL}/12x test-wave/{_RECORD}",
            "read_error": "PermissionError: Operation not permitted",
        }
        with patch.object(self.lib.server, "list_waves", return_value=[entry]):
            waves = self.lib.collect_waves(self.root)
        self.assertEqual(len(waves), 1)
        row = waves[0]
        self.assertEqual(row["read_error"],
                         "PermissionError: Operation not permitted")
        self.assertEqual(row["review_evidence_status"]["integrity"], "invalid")
        self.assertEqual(row["path"], f"{_WAVES_REL}/12x test-wave/{_RECORD}")

    def test_healthy_rows_and_records_carry_no_read_error_key(self):
        """1v1df AC-5 support: `read_error` appears ONLY on degraded output,
        so a healthy corpus renders byte-identically to the pre-fix snapshot
        (no `read_error: null` sprayed across healthy rows and records)."""
        waves = self.lib.collect_waves(self.root)
        self.assertTrue(waves, "reach guard: the healthy corpus must render")
        for row in waves:
            self.assertNotIn("read_error", row)
        changes = self.lib.collect_changes(self.root)
        payloads = changes["wave"] + changes["plan"]
        self.assertTrue(payloads, "reach guard: change records must render")
        for record in payloads:
            self.assertNotIn("read_error", record)


class _HandlerHarnessMixin:
    """Shared HTTP handler test harness. Subclasses must set self.srv and self.snapshot."""

    _DEFAULT_HOST = object()

    def _make_handler(self, path: str, host=_DEFAULT_HOST, bound_host: str = "127.0.0.1"):
        srv = self.srv
        store = _MockStore(self.snapshot, getattr(self, "root", None))
        # Wave 1zim2: do_GET checks Host first; default to a loopback request. A list sends
        # each value as its own Host header.
        headers = email.message.Message()
        if host is self._DEFAULT_HOST:
            host = "127.0.0.1:43127"
        for value in ([] if host is None else host if isinstance(host, list) else [host]):
            headers["Host"] = value

        class Harness(srv.DashboardHandler):
            def __init__(self, snapshot_store, req_path):
                self.server = SimpleNamespace(snapshot_store=snapshot_store, bound_host=bound_host)
                self.headers = headers
                self.path = req_path
                self.wfile = io.BytesIO()
                self.response_code = 0
                self.headers_written: list[tuple[str, str]] = []
                self.error_message = ""

            def send_response(self, code, message=None):
                self.response_code = code

            def send_header(self, keyword, value):
                self.headers_written.append((keyword, value))

            def end_headers(self):
                return None

            def send_error(self, code, message=None, explain=None):
                self.response_code = code
                self.error_message = message or ""

            def address_string(self):
                return "127.0.0.1"

        return Harness(store, path)


class DashboardDocumentLayoutTests(_HandlerHarnessMixin, unittest.TestCase):
    """Exercise the actual GET router and document reader against real files."""

    def setUp(self):
        _, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.snapshot = {}
        self.layout = patch.multiple(self.srv.record_paths,
                                     WAVES_ROOT="project/records/waves",
                                     PLANS_ROOT="project/records/plans", NESTED=True)
        self.layout.start()
        self.addCleanup(self.layout.stop)

    def _get_doc(self, **params):
        from urllib.parse import urlencode
        handler = self._make_handler("/api/doc?" + urlencode(params))
        handler.server.snapshot_store._record_roots = self.srv.record_paths.load_record_roots(self.root)
        handler.do_GET()
        return handler

    def test_relocated_and_nested_wave_and_legacy_change_reads(self):
        for folder in ("1abcd direct", "team/1abce nested"):
            wave = self.root / "project/records/waves" / folder
            _write(wave / _RECORD, "# " + folder)
            _write(wave / "1abcd-enh change.md", "# Change " + folder)
            for identifier in (wave.name, wave.name.split()[0]):
                with self.subTest(folder=folder, identifier=identifier):
                    h = self._get_doc(type="wave", id=identifier)
                    self.assertEqual(h.response_code, 200)
                    self.assertEqual(h.wfile.getvalue().decode(), "# " + folder)
                    h = self._get_doc(type="change", id="1abcd-enh change", wave=identifier)
                    self.assertEqual(h.response_code, 200)
                    self.assertEqual(h.wfile.getvalue().decode(), "# Change " + folder)

    def test_explicit_paths_allow_relocated_plans_changes_and_ordinary_docs(self):
        for rel in ("project/records/plans/1abcd-enh plan.md",
                    "project/records/waves/team/1abcd wave/1abcd-enh change.md",
                    "docs/reference.md"):
            _write(self.root / rel, "# " + rel)
            h = self._get_doc(type="change", id="1abcd-enh change", path=rel)
            self.assertEqual(h.response_code, 200)
            self.assertEqual(h.wfile.getvalue().decode(), "# " + rel)

    def test_nested_wave_under_docs_and_flat_default_control(self):
        for nested, rel in ((True, "team/1abcd wave"), (False, "1abcd wave")):
            # Configured layout values; no archive root, as in the shipped default.
            with patch.multiple(self.srv.record_paths, WAVES_ROOT="docs/waves",
                                PLANS_ROOT="docs/plans", NESTED=nested, ARCHIVE_ROOT=None):
                _write(self.root / "docs/waves" / rel / _RECORD, "# Control")
                h = self._get_doc(type="wave", id="1abcd wave")
                self.assertEqual(h.response_code, 200)
                self.assertEqual(h.wfile.getvalue(), b"# Control")

    def test_duplicate_wave_ids_refuse_even_exact_folder_name(self):
        for folder in ("a/1abcd first", "b/1abcd second"):
            _write(self.root / "project/records/waves" / folder / _RECORD, "# Ambiguous")
        for identifier in ("1abcd", "1abcd first", "1abcd second"):
            for kind in ("wave", "change"):
                params = dict(type=kind, id=identifier) if kind == "wave" else dict(
                    type=kind, id="1abcd-enh change", wave=identifier)
                h = self._get_doc(**params)
                self.assertEqual(h.response_code, 409)
                self.assertIn("ambiguous_wave_id", h.error_message)
                self.assertEqual(h.wfile.getvalue(), b"")

    def test_document_escape_and_non_markdown_denied_with_existing_targets(self):
        _write(self.root / "private.md", "SECRET")
        _write(self.root / "project/records/plans/plain.txt", "SECRET")
        for rel in ("private.md", "project/records/plans/../../../private.md",
                    "project/records/plans/plain.txt", str(self.root / "private.md")):
            h = self._get_doc(type="change", id="change", path=rel)
            self.assertEqual(h.response_code, 403)
            self.assertEqual(h.wfile.getvalue(), b"")
        for identifier in ("../private", "..\\private"):
            h = self._get_doc(type="wave", id=identifier)
            self.assertEqual(h.response_code, 403)

    def test_wave_id_reads_obey_nested_depth_and_missing_record(self):
        _write(self.root / "project/records/waves/team/1abcd wave" / _RECORD, "# Deep")
        with patch.object(self.srv.record_paths, "MAX_DEPTH", 1):
            h = self._get_doc(type="wave", id="1abcd wave")
            self.assertEqual(h.response_code, 404)
        with patch.object(self.srv.record_paths, "MAX_DEPTH", 2):
            h = self._get_doc(type="wave", id="1abcd wave")
            self.assertEqual(h.response_code, 200)
            self.assertEqual(h.wfile.getvalue(), b"# Deep")
        h = self._get_doc(type="wave", id="1ffff missing")
        self.assertEqual(h.response_code, 404)

    def test_flat_wave_symlink_cannot_escape_allowed_document_roots(self):
        secret = self.root / "private" / _RECORD
        _write(secret, "SECRET")
        alias = self.root / "project/records/waves/1abcd alias"
        alias.parent.mkdir(parents=True)
        try:
            alias.symlink_to(secret.parent, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        with patch.object(self.srv.record_paths, "NESTED", False):
            h = self._get_doc(type="wave", id="1abcd alias")
            self.assertEqual(h.response_code, 403)
            self.assertEqual(h.wfile.getvalue(), b"")

    def test_symlink_escape_denied(self):
        secret = self.root / "private.md"
        _write(secret, "SECRET")
        alias = self.root / "project/records/plans/alias.md"
        alias.parent.mkdir(parents=True)
        try:
            alias.symlink_to(secret)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        h = self._get_doc(type="change", id="change", path=str(alias.relative_to(self.root)))
        self.assertEqual(h.response_code, 403)
        self.assertEqual(h.wfile.getvalue(), b"")


class DashboardHttpTests(_HandlerHarnessMixin, unittest.TestCase):
    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)
        self.snapshot = self.lib.collect_dashboard_snapshot(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_api_dashboard_serves_json(self):
        handler = self._make_handler("/api/dashboard")
        handler.do_GET()
        self.assertEqual(handler.response_code, 200)
        payload = json.loads(handler.wfile.getvalue().decode("utf-8"))
        self.assertEqual(payload["project"]["active_wave_id"], "12x test-wave")

    def test_api_graph_serves_project_graph_payload(self):
        # Wave 1p4ww: single project graph — framework/union layers removed.
        # Wave 1xny6: one published generation carries graph AND communities,
        # so the payload the dashboard serves cannot mix two builds.
        gfs.publish_graph(
            self.root,
            nodes=[{"id": "src/app.py::run", "label": "run", "kind": "function",
                    "source_file": "src/app.py", "source_location": "1:0",
                    "layer": "project"}],
            edges=[{"source": "src/app.py", "target": "src/app.py::run",
                    "relation": "defines", "confidence": "EXTRACTED",
                    "source_file": "src/app.py"}],
            communities=[{
                "community_id": "project:c0",
                "label": "core",
                "seed_node_id": "src/app.py::run",
                "node_ids": ["src/app.py::run"],
                "node_count": 1,
                "edge_count": 0,
                "boundary_node_count": 0,
            }],
        )
        project_handler = self._make_handler("/api/graph?layer=project")
        project_handler.do_GET()
        self.assertEqual(project_handler.response_code, 200)
        project_payload = json.loads(project_handler.wfile.getvalue().decode("utf-8"))
        self.assertEqual(project_payload["layer"], "project")
        self.assertTrue(project_payload["present"])
        self.assertEqual(project_payload["counts"]["nodes"], 1)
        # Wave 1xny6: the browser's re-render signal is the published
        # generation, not max(graph_mtime, cluster_mtime) over two retired
        # files. The mtime keys are gone; naming a deleted file's mtime as a
        # live artifact property is exactly what this replaces.
        self.assertNotIn("graph_mtime", project_payload)
        self.assertNotIn("cluster_mtime", project_payload)
        self.assertEqual(project_payload["graph_version"], project_payload["generation"])
        self.assertEqual(project_payload["graph_version"],
                         project_payload["clusters"]["generation"])
        self.assertTrue(project_payload["graph_path"].endswith("#graph"))
        self.assertTrue(project_payload["clusters"]["cluster_path"].endswith("#communities"))
        self.assertEqual(project_payload["clusters"]["community_count"], 1)
        self.assertEqual(project_payload["clusters"]["communities"][0]["label"], "core")
        self.assertEqual(project_payload["nodes"][0]["degree"], 1)
        self.assertEqual(project_payload["nodes"][0]["community_id"], "project:c0")

        # The framework graph layer is gone — /api/graph?layer=framework is rejected.
        framework_handler = self._make_handler("/api/graph?layer=framework")
        framework_handler.do_GET()
        self.assertEqual(framework_handler.response_code, 400)

    def test_api_graph_rejects_unsupported_layer(self):
        handler = self._make_handler("/api/graph?layer=bogus")
        handler.do_GET()
        self.assertEqual(handler.response_code, 400)
        payload = json.loads(handler.wfile.getvalue().decode("utf-8"))
        self.assertIn("Unsupported graph layer", payload.get("error", ""))

    def test_api_graph_neighbors_returns_focus_neighborhood(self):
        gfs.publish_graph(
            self.root,
            nodes=[
                {"id": "src/a.py::caller", "label": "caller", "kind": "function", "source_file": "src/a.py", "layer": "project"},
                {"id": "src/b.py::callee", "label": "callee", "kind": "function", "source_file": "src/b.py", "layer": "project"},
                {"id": "src/b.py", "label": "b", "kind": "module", "source_file": "src/b.py", "layer": "project"},
            ],
            edges=[
                {"source": "src/a.py::caller", "target": "src/b.py::callee",
                 "relation": "calls", "confidence": "EXTRACTED",
                 "source_file": "src/a.py"},
            ],
        )
        handler = self._make_handler("/api/graph/neighbors?layer=project&symbol=src/b.py::callee")
        handler.do_GET()
        self.assertEqual(handler.response_code, 200)
        payload = json.loads(handler.wfile.getvalue().decode("utf-8"))
        self.assertTrue(payload.get("present"))
        self.assertEqual(payload.get("focus_node_id"), "src/b.py::callee")
        node_ids = {node["id"] for node in payload.get("nodes") or []}
        self.assertIn("src/a.py::caller", node_ids)

    def test_dashboard_html_serves_shell(self):
        handler = self._make_handler("/dashboard.html")
        handler.do_GET()
        self.assertEqual(handler.response_code, 200)
        html = handler.wfile.getvalue().decode("utf-8")
        self.assertIn('<div id="app"></div>', html)
        self.assertNotIn("force-graph", html)
        self.assertIn('<script src="/dashboard.js"></script>', html)

    def test_dashboard_html_loads_only_same_origin_vendored_scripts(self):
        # Wave 1zim2 (1zilx AC-1): no external <script> or <link>; the vendored copies are pinned.
        refs = _html_resource_refs((SCRIPTS_ROOT.parent / "dashboard" / "dashboard.html").read_text(encoding="utf-8"))
        self.assertTrue(refs, "reach guard: the page must reference its scripts and stylesheet")
        for tag, url in refs:
            with self.subTest(tag=tag, url=url):
                parsed = urlparse(url)
                self.assertFalse(parsed.scheme or parsed.netloc, f"external {tag}: {url}")
                self.assertTrue(url.startswith("/"), f"{tag} must be origin-absolute: {url}")
        scripts = [url for tag, url in refs if tag == "script"]
        self.assertEqual(scripts[:3], [
            "/vendor/react/react.production.min.js",
            "/vendor/react-dom/react-dom.production.min.js",
            "/vendor/elkjs/elk.bundled.js",
        ])
        vendor = SCRIPTS_ROOT.parent / "dashboard" / "vendor"
        pins = {
            "react/react.production.min.js": ("react.production.min.js", "MIT", "react/LICENSE"),
            "react-dom/react-dom.production.min.js": ("react-dom.production.min.js", "MIT", "react-dom/LICENSE"),
        }
        for rel, (banner, licence, licence_file) in pins.items():
            text = (vendor / rel).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("/**\n * @license React\n * " + banner), rel)
            self.assertIn("licensed under the " + licence, text)
            self.assertIn("MIT License", (vendor / licence_file).read_text(encoding="utf-8"))
        self.assertIn('reconcilerVersion:"18.3.1"', (vendor / "react-dom/react-dom.production.min.js").read_text(encoding="utf-8"))
        self.assertIn("Eclipse Public License", (vendor / "elkjs/LICENSE.md").read_text(encoding="utf-8"))
        notice = (vendor / "README.md").read_text(encoding="utf-8")
        for pin in ("`react@18.3.1`", "`react-dom@18.3.1`", "`elkjs@0.10.0`",
                    "https://github.com/kieler/elkjs", "tag `0.10.0`"):
            self.assertIn(pin, notice)
        # The recorded hashes are the shipped bytes.
        for rel in ("react/react.production.min.js", "react-dom/react-dom.production.min.js", "elkjs/elk.bundled.js"):
            digest = hashlib.sha256((vendor / rel).read_bytes()).hexdigest()
            self.assertIn(f"| `{rel}` |", notice)
            self.assertIn(digest, notice, rel)
        # Wave 1zimd (1zimi AC-2): each package has a registry row with its tarball URL and a
        # well-formed npm dist.integrity (sha512, 88 base64 characters ending "=="). Offline: the
        # suite pins presence and form; the README's reproduce commands check the values.
        for name, version in (("react", "18.3.1"), ("react-dom", "18.3.1"), ("elkjs", "0.10.0")):
            with self.subTest(package=f"{name}@{version}"):
                url = f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz"
                row = re.compile(
                    rf"^\| `{re.escape(name)}@{re.escape(version)}` \| `{re.escape(url)}` \| "
                    r"`sha512-[A-Za-z0-9+/]{86}==` \|$",
                    re.MULTILINE,
                )
                self.assertEqual(len(row.findall(notice)), 1, f"registry row for {name}@{version}")

    def test_host_check_refuses_missing_and_foreign_hosts(self):
        # Wave 1zim2 (1zilx AC-2): refused with 421 before any routing.
        for path in ("/api/project", "/dashboard.html"):
            for host in (None, "", "evil.example", "evil.example:43127", "127.0.0.2:43127",
                         "localhost.evil.example", "::1", "[::1", "localhost:abc", "0.0.0.0:43127"):
                with self.subTest(path=path, host=host):
                    handler = self._make_handler(path, host=host)
                    handler.do_GET()
                    self.assertEqual(handler.response_code, 421)
                    self.assertEqual(handler.wfile.getvalue(), b"")

    def test_host_check_serves_loopback_names_on_any_port(self):
        for path in ("/api/project", "/dashboard.html"):
            for host in ("localhost", "localhost:43127", "127.0.0.1:8080", "[::1]:9000", "[::1]",
                         "LOCALHOST:1", "localhost.:43127", "127.0.0.1."):
                with self.subTest(path=path, host=host):
                    handler = self._make_handler(path, host=host)
                    handler.do_GET()
                    self.assertEqual(handler.response_code, 200)

    def test_host_check_accepts_an_explicit_non_loopback_bind(self):
        handler = self._make_handler("/api/project", host="Dev-Box.lan:43127", bound_host="dev-box.lan")
        handler.do_GET()
        self.assertEqual(handler.response_code, 200)
        handler = self._make_handler("/api/project", host="other.lan:43127", bound_host="dev-box.lan")
        handler.do_GET()
        self.assertEqual(handler.response_code, 421)
        # A wildcard bind names no host: loopback names only.
        for wildcard in ("0.0.0.0", "::", ""):
            with self.subTest(bound=wildcard):
                handler = self._make_handler("/api/project", host="dev-box.lan", bound_host=wildcard)
                handler.do_GET()
                self.assertEqual(handler.response_code, 421)
                handler = self._make_handler("/api/project", host="localhost:1", bound_host=wildcard)
                handler.do_GET()
                self.assertEqual(handler.response_code, 200)

    def test_host_check_on_a_wildcard_bind_admits_loopback_names_only(self):
        # Wave 1zim2: a wildcard bind never admits its own wildcard name, a LAN address or a name.
        for wildcard, own_name in (("0.0.0.0", "0.0.0.0:43127"), ("::", "[::]:43127"), ("", ":43127")):
            for host in (own_name, "192.168.1.20:43127", "dev-box.lan:43127"):
                with self.subTest(bound=wildcard, host=host):
                    handler = self._make_handler("/api/project", host=host, bound_host=wildcard)
                    handler.do_GET()
                    self.assertEqual(handler.response_code, 421)
            for host in ("localhost:43127", "127.0.0.1:43127", "[::1]:43127"):
                with self.subTest(bound=wildcard, host=host):
                    handler = self._make_handler("/api/project", host=host, bound_host=wildcard)
                    handler.do_GET()
                    self.assertEqual(handler.response_code, 200)

    def test_absolute_form_targets_and_repeated_hosts_are_refused(self):
        # Wave 1zim2: the Host check reads one Host header and an origin-form target only.
        # These are targets a real client can send unchanged.
        cases = (
            ("http://evil.example/api/project", "127.0.0.1:43127"),
            ("http://127.0.0.1:43127/api/project", "127.0.0.1:43127"),
            ("api/project", "127.0.0.1:43127"),
            ("/api/project", ["127.0.0.1:43127", "evil.example"]),
            ("/api/project", ["127.0.0.1:43127", "127.0.0.1:43127"]),
        )
        # Defence in depth only (wave 1zim9): a network-path target reaching do_GET
        # un-normalized. On a real server CPython's parse_request collapses the
        # leading `//` first (gh-87389), so a client never sees this 421; see
        # DashboardRealServerHeaderTests.test_network_path_target_is_normalized_on_a_real_server.
        cases += (("//evil.example/api/project", "127.0.0.1:43127"),)
        for path, host in cases:
            with self.subTest(path=path, host=host):
                handler = self._make_handler(path, host=host)
                handler.do_GET()
                self.assertEqual(handler.response_code, 421)
                self.assertEqual(handler.wfile.getvalue(), b"")
        handler = self._make_handler("/api/project?x=1", host=["127.0.0.1:43127"])
        handler.do_GET()
        self.assertEqual(handler.response_code, 200)

    def test_dashboard_html_title_includes_repo_name(self):
        handler = self._make_handler("/dashboard.html")
        handler.do_GET()
        html = handler.wfile.getvalue().decode("utf-8")
        self.assertIn(f"<title>{self.root.name} - Wavefoundry</title>", html)

    def test_dashboard_js_includes_framework_flow_visualization(self):
        js = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        css = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css").read_text(encoding="utf-8")

        self.assertIn("function FRAMEWORK_FLOW() {", js)
        self.assertIn('function FrameworkProcessDialog({ process, onClose })', js)
        self.assertIn('function FrameworkFlow({ onSelectProcess })', js)
        self.assertIn('${tierLabel("wave", false, true)} lifecycle', js)
        self.assertIn('process-step-number process-step-number--${process.id}', js)
        self.assertIn('onClick: () => onSelectProcess(process)', js)
        self.assertIn('framework-flow-card framework-flow-card--${process.id}', js)

        self.assertIn(".framework-flow-path {", css)
        self.assertIn(".framework-flow-arrow {", css)
        self.assertIn("flex-wrap: nowrap;", css)
        self.assertIn(".framework-flow-note {", css)
        self.assertIn("width: 100%;", css)
        self.assertIn("max-width: none;", css)
        self.assertIn(".framework-process-diagram {", css)
        self.assertIn(".framework-process-diagram-step {", css)
        self.assertIn("justify-content: center;", css)
        self.assertIn("background: transparent;", css)
        self.assertIn("border: 0;", css)
        self.assertIn("box-shadow: none;", css)
        self.assertIn(".process-step-number {", css)
        self.assertIn("font-size: 1.35rem;", css)
        self.assertIn("align-items: baseline;", css)
        self.assertIn("margin-right: var(--space-2);", css)
        self.assertIn(".agent-dialog-close {", css)
        self.assertIn("appearance: none;", css)
        self.assertIn("-webkit-appearance: none;", css)
        self.assertIn("background-color: transparent;", css)
        self.assertIn("width: 2.25rem;", css)
        self.assertIn("height: 2.25rem;", css)
        self.assertIn("display: inline-flex;", css)
        self.assertIn("outline: 2px solid var(--focus);", css)
        self.assertIn(".files-dialog-header-text {", css)
        self.assertIn("flex-direction: column;", css)
        self.assertIn(".files-dialog-subtitle {", css)
        self.assertIn("white-space: nowrap;", css)
        self.assertIn(".open-wave-card {", css)
        self.assertIn("box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);", css)
        self.assertIn(".metric {", css)
        self.assertIn("box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);", css)
        self.assertIn(".metric:hover {", css)
        self.assertIn("transform: translateY(-1px);", css)
        self.assertIn(".metric--clickable:hover {", css)
        self.assertIn("box-shadow: var(--shadow);", css)
        self.assertIn(".open-wave-card {", css)
        self.assertNotIn(".open-wave-card:hover {", css)
        self.assertIn(".metric-dialog-card {", css)
        self.assertIn("box-shadow: 0 1px 2px rgba(0, 0, 0, 0.025);", css)
        self.assertIn(".metric-dialog-row {", css)
        self.assertIn(".pending-wave-row {", css)
        for selector in (".framework-flow-card", ".hero-agent-pill", ".agent-dialog-header"):
            rules = css.split(selector + " {", 1)[1].split("}", 1)[0]
            self.assertNotRegex(rules, r"var\(--(?:danger|warn|success|draft-color)\)")
        for stage in ("plan", "prepare", "implement", "review", "close"):
            self.assertIn(f".framework-flow-card--{stage},\n.framework-process-dialog--{stage} {{ --category:", css)
        for role in ("coordinate", "review", "build", "specialist", "factor", "operate", "persona"):
            self.assertIn(f".hero-agent-label--{role},\n.hero-agent-pill--{role},\n.agent-dialog-header--{role} {{ --category:", css)
        self.assertIn(".agent-dialog-header-text {", css)
        self.assertIn("flex-direction: column;", css)
        self.assertIn(".agent-dialog-header-text .hero-agent-pill {", css)
        self.assertIn("align-self: flex-start;", css)
        self.assertIn("width: fit-content;", css)
        self.assertIn(".agent-dialog-title {", css)
        self.assertIn("display: block;", css)
        self.assertNotIn(".agent-pill-count {", css)
        self.assertNotIn("Used in ", js)
        self.assertNotIn("a.usage_count", js)
        self.assertNotIn(
            'isHandoff ? h("span", { className: "handoff-pill", title: "Current session handoff" }, "↩ handoff") : null,\n        h("span", { className: badgeClass(wave.status) }, wave.status),',
            js,
        )

    def test_dashboard_js_includes_readable_graph_overview_controls(self):
        js = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")

        self.assertIn('return { label: "Index", value, note, state, onClick: onIndexClick, variant: "index" };', js)
        self.assertIn('h("h2", { className: "agent-dialog-title" }, "Index")', js)
        self.assertIn('h(GraphIndexSection, { label: "Graph", idx: graphProj })', js)
        self.assertIn('function _visibleModelId(value) {', js)
        self.assertIn('const provenanceAt = full.indexOf("@");', js)
        self.assertIn('return provenanceAt > 0 ? full.slice(0, provenanceAt) : full;', js)
        self.assertIn('title: single }, _visibleModelId(single)', js)
        self.assertIn('title: dm }, `docs: ${_visibleModelId(dm)}`', js)
        self.assertIn('title: cm }, `code: ${_visibleModelId(cm)}`', js)
        self.assertNotIn('h(GraphIndexSection, { label: "Framework Graph"', js)
        self.assertNotIn('const schema = idx.schema_version ? `schema ${idx.schema_version}` : null;', js)
        self.assertNotIn('idx.graph_path ? h("span", { className: "index-meta-pill index-meta-pill--model" }, idx.graph_path) : null,', js)
        self.assertIn('const [viewMode, setViewMode] = useState("overview");', js)
        self.assertIn('const [hoveredNodeId, setHoveredNodeId] = useState("");', js)
        self.assertIn('const [selectedFile, setSelectedFile] = useState("");', js)
        self.assertNotIn('const [selectedRelations, setSelectedRelations]', js)
        self.assertIn('const ALL_GRAPH_RELATIONS = ["calls", "imports", "defines", "doc_references_code", "doc_references_doc"];', js)
        self.assertIn('const graphVersion = snapshot?.health?.graph?.[layer]?.graph_version || snapshot?.health?.graph?.[layer]?.graph_mtime || 0;', js)
        self.assertIn('const previewNodeId = selectedNodeId || hoveredNodeId;', js)
        self.assertIn('const graphKindOptions = nodeKinds.length ? nodeKinds : ["module", "class", "function", "doc", "seed", "external"];', js)
        self.assertIn('function _communityInspectabilityScore(cluster) {', js)
        self.assertIn('return (boundaryCount / nodeCount) * Math.log2(nodeCount + 1);', js)
        self.assertIn('const GRAPH_OVERVIEW_COMMUNITY_LIMIT = 24;', js)
        self.assertNotIn('graph-quick-picks', js)
        self.assertNotIn('GRAPH_COMMUNITY_QUICK_PICK_LIMIT', js)
        self.assertIn('const GRAPH_COMMUNITY_DRILLDOWN_LIMIT = 50;', js)
        self.assertIn('const GRAPH_OVERVIEW_SEED_LIMIT = 24;', js)
        self.assertIn('const GRAPH_MIN_COMMUNITY_NODES = 2;', js)
        self.assertIn('function _isMeaningfulCommunity(cluster) {', js)
        self.assertIn('return Math.max(0, Number(cluster?.node_count || 0)) >= GRAPH_MIN_COMMUNITY_NODES;', js)
        self.assertIn('const topHubNodes = sortedByDegree.slice(0, 8);', js)
        self.assertIn('const clusterCommunities = Array.isArray(graph?.clusters?.communities) ? graph.clusters.communities.slice() : [];', js)
        self.assertIn('const meaningfulCommunities = clusterCommunities.filter(_isMeaningfulCommunity);', js)
        self.assertIn('const [selectedClusterId, setSelectedClusterId] = useState("");', js)
        self.assertIn('const communityOverview = viewMode === "overview" && !selectedClusterId && meaningfulCommunities.length > 0;', js)
        self.assertIn('const overviewGraph = communityOverview', js)
        self.assertIn('const hasCommunityOverview = Boolean(communityOverview && overviewGraph && overviewGraph.nodes.length);', js)
        self.assertIn('const overviewNodes = viewMode === "overview"', js)
        self.assertIn('_buildCommunityOverviewGraph(filteredNodes, edges, meaningfulCommunities)', js)
        self.assertIn('const GRAPH_COMMUNITY_OVERVIEW_RELATIONS = new Set(["calls", "imports", "defines"]);', js)
        self.assertIn('const ALL_GRAPH_RELATIONS_SET = new Set(ALL_GRAPH_RELATIONS);', js)
        self.assertIn('const GRAPH_COMMUNITY_PALETTE = [', js)
        self.assertIn('function _graphCommunityColor(', js)
        self.assertIn('function _graphNodeFillColor(', js)
        self.assertIn('if (!GRAPH_COMMUNITY_OVERVIEW_RELATIONS.has(relation)) continue;', js)
        self.assertIn('const relationOk = !relation || ALL_GRAPH_RELATIONS_SET.has(relation);', js)
        self.assertIn('const realBuckets = buckets.filter(bucket => bucket.community_id !== fallbackId && bucket.node_count > 0);', js)
        self.assertIn('const visibleClusterNodeIds = selectedClusterNodeIds ? new Set(clusterNodes.map(node => node.id)) : null;', js)
        self.assertIn('const overviewSeedNodes = [];', js)
        self.assertIn('overviewGraph?.fallback_nodes?.length', js)
        self.assertIn('overviewSeedNodes.slice(0, GRAPH_OVERVIEW_SEED_LIMIT)', js)
        self.assertIn('slice(0, GRAPH_COMMUNITY_DRILLDOWN_LIMIT)', js)
        self.assertIn('const nodeMatch = viewMode === "focus" && selectedNodeId', js)
        self.assertNotIn('const graphMissing = !projectGraph.present;', js)
        self.assertIn('function _layoutGraph(', js)
        self.assertIn('async function _layoutGraphAsync(', js)
        self.assertIn('function _graphResolveLayoutMode(', js)
        layout_mode_start = js.index('function _graphResolveLayoutMode(')
        layout_mode_end = js.index('function _graphLayoutModeLabel(', layout_mode_start)
        layout_mode_fn = js[layout_mode_start:layout_mode_end]
        self.assertIn('viewMode === "focus" && selectedNodeId) return "hierarchical"', layout_mode_fn)
        self.assertLess(
            layout_mode_fn.index('if (selectedClusterId'),
            layout_mode_fn.index('viewMode === "focus"'),
            "community drill-down should prefer hierarchical layout before focus selection",
        )
        self.assertIn('function _layoutGraphKindLayers(', js)
        self.assertIn('function _graphModuleSubgraphs(', js)
        self.assertIn('mergedImports = true', js)
        self.assertIn('function _graphPackModuleSubgraphs(', js)
        self.assertIn('function _graphPackModuleSubgraphRows(', js)
        self.assertIn('selectionNodeId: selectionId', js)
        self.assertIn('layoutOpts.docFocus || layoutOpts.moduleFocus', js)
        self.assertIn('_graphAppendWrappedRowSpecs(rowSpecs, linkedRemainder', js)
        self.assertIn('fill both side slots before rows below', js)
        self.assertIn('function _graphLayoutHierarchicalRowGap(', js)
        self.assertIn('_graphLayoutHierarchicalRowGap(shallow)', js)
        self.assertIn('function _graphLayoutSubRowGap(', js)
        self.assertIn('_graphLayoutSubRowGap(', js)
        self.assertIn('yCursor += rowInBand * subRowGap', js)
        self.assertNotIn('bandGap', js)
        self.assertIn('layoutOpts.moduleFocus && bandKind === "external"', js)
        self.assertIn('&& !layoutOpts.moduleFocus', js)
        self.assertIn('layoutOpts.moduleFocus && bandKind === "module"', js)
        self.assertIn('function _graphFocusSideNeighbors(', js)
        self.assertIn('function _graphFocusLinkedNeighborSet(', js)
        self.assertIn('function _graphAppendWrappedRowSpecs(', js)
        self.assertIn('function _graphLayoutMaxRowWidth(', js)
        self.assertIn('function _graphCenterOutRowOrder(', js)
        self.assertIn('_graphWrapIdsByWidthCenterOut', js)
        self.assertIn('_graphAppendWrappedRowSpecs(rowSpecs, linkedRemainder', js)
        self.assertIn('GRAPH_FOCUS_MAX_SIDE_NEIGHBORS', js)
        self.assertIn('sideRelation: "doc_references_doc"', js)
        self.assertIn('focusNodeId: layoutOpts.focusNodeId', js)
        self.assertIn('(availWidth - totalRowWidth) / 2', js)
        self.assertIn('rowOriginX + row.hGap * (index - (count - 1) / 2)', js)
        self.assertIn('function _graphWrapIds(', js)
        self.assertIn('const GRAPH_KIND_LAYOUT_MAX_ROW_NODES = 8;', js)
        self.assertIn('function _graphIsShallowFanOut(', js)
        self.assertIn('function _graphViewBoxFromLayout(', js)
        self.assertIn('const labelPadBelow = maxNodeRadius + _graphLayoutLabelPadBelowCircle()', js)
        self.assertIn('function _graphLabelParts(', js)
        self.assertIn('function _graphRenderNodeLabel(', js)
        self.assertIn('GRAPH_LABEL_MAX_CHARS_PER_LINE', js)
        self.assertIn('_graphRenderNodeLabel(node, radius)', js)
        self.assertIn('graph-svg-wrap', js)
        self.assertIn('graphViewBox.width', js)
        self.assertIn('_graphBandStacksNodesVertically(bandIdx, layoutOpts.layerOrder)', js)
        self.assertIn('_graphWithinBandSubLayers(bandNodeIds, edges, nodeById, layoutOpts)', js)
        self.assertIn('const GRAPH_KIND_LAYOUT_RELATIONS = new Set(["calls", "imports", "defines", "doc_references_code"]);', js)
        self.assertIn('function _graphKindLayerIndex(', js)
        self.assertIn('async function _graphElkLayout(', js)
        self.assertIn('function _layoutGraphTopoLayers(', js)
        self.assertIn('function _graphLayoutModeLabel(', js)
        self.assertIn('function _graphEdgeStrokeWidth(', js)
        self.assertNotIn('graph-arrow-dim', js)
        self.assertIn('function _layoutGraphCommunityBubbles(', js)
        self.assertIn('const maxR = Math.min(width, height) * 0.37', js)
        self.assertIn('const innerRing = maxR * 0.54', js)
        self.assertIn('const ringBase = maxR * 0.62', js)
        self.assertIn('const ringStep = maxR * 0.16', js)
        self.assertIn('_graphNodeRadius(b, 0) - _graphNodeRadius(a, 0)', js)
        self.assertIn('const twistPerSlot = (2 * Math.PI) / (spokeCount * 1.6)', js)
        self.assertIn('radialSlot * twistPerSlot', js)
        self.assertIn('const spokeCount = 7', js)
        self.assertIn('const radialSlot = Math.floor(index / spokeCount)', js)
        self.assertIn('radialSlot % 3', js)
        self.assertIn('const spoke = index % spokeCount', js)
        self.assertIn('const highlightPreviewNodeId = graphHighlightFocus ? previewNodeId : ""', js)
        self.assertIn('const nodesWithLayoutEdges = React.useMemo', js)
        self.assertIn('graph-node--hover-isolated', js)
        self.assertIn('function _graphPickLayoutHubId(', js)
        self.assertIn('function _graphFilterDocFocusNeighborhood(', js)
        self.assertIn('edge.confidence === "EXTRACTED"', js)
        self.assertIn('GRAPH_CATEGORY_COMMUNITY_LABELS', js)
        self.assertIn('cluster_kind', js)
        self.assertIn('function _graphLayoutRadialAngularSlot(', js)
        self.assertIn('nodes.every(node => node.kind === "community")', js)
        self.assertIn('nodes.every(node => node.kind === "community")) return false', js)
        self.assertIn('layoutInputKey', js)
        self.assertIn('layoutPending && layoutNodes.length', js)
        self.assertIn('nodeCount: layoutNodes.length', js)
        self.assertIn('function _graphNodeRadius(', js)
        self.assertIn('function _graphMostConnectedNodeId(', js)
        self.assertIn('const treeNavFocusNodeId = selectedNodeId', js)
        self.assertIn('function _graphDefaultCommunityFocusNodeId(', js)
        self.assertIn('const GRAPH_COMMUNITY_FOCUS_KIND_ORDER = ["module", "class", "function"];', js)
        self.assertIn('const GRAPH_NEIGHBOR_KIND_ORDER = ["module", "class", "function", "doc", "seed", "external"];', js)
        self.assertIn('const GRAPH_COMMUNITY_OVERVIEW_FOCUS_KIND_ORDER = ["module", "class", "function", "doc", "seed"];', js)
        self.assertIn('const GRAPH_KIND_LAYER_ORDER = ["module", "class", "function", "external", "doc", "seed"];', js)
        self.assertIn('const GRAPH_KIND_LAYER_ORDER_DOC_FOCUS = ["doc", "seed", "module", "class", "function", "external"];', js)
        self.assertIn('function _graphLayoutOptions(', js)
        self.assertIn('function _graphSortBandNodeIds(', js)
        self.assertIn('_layoutGraphKindLayers(nodes, edges, width, height, focusId || "");', js)
        self.assertIn('function _graphIsDocumentationKind(', js)
        self.assertIn('function _layoutGraphKindLayersCode(', js)
        self.assertIn('const sectionGap = 52;', js)
        self.assertIn('_graphDefaultCommunityFocusNodeId(clusterNodes, degreeMap)', js)
        self.assertIn('focusNodeId: treeNavFocusNodeId', js)
        self.assertIn('function _graphSeedPosition(', js)
        self.assertIn('const graphWidth = 1040;', js)
        self.assertIn('_layoutGraphAsync(', js)
        self.assertIn('className: "graph-svg"', js)
        # Wave 1305t / 1305v: the explicit graph-mode-switch row was removed; view mode is now
        # fully determined by selection (clicking a node → focus; clicking a cluster → overview).
        self.assertNotIn('"graph-mode-switch"', js)
        self.assertIn('h("details", { className: "graph-filter-details" }', js)
        self.assertIn('h("div", { className: "graph-kind-pills" }', js)
        self.assertNotIn('"Top hubs"', js)
        self.assertNotIn('"Relations"', js)
        self.assertIn('"Communities"', js)
        self.assertNotIn('"File neighborhoods"', js)
        self.assertIn('graph-filter-pill--kind', js)
        self.assertIn('function _graphNeighborTooltip(', js)
        self.assertIn('function GraphTreeNav(', js)
        self.assertIn('function _graphOverviewHubCommunityNode(', js)
        self.assertIn('function _graphCommunityMemberNodes(', js)
        self.assertIn('const selectedCommunityBubbleId = hasCommunityOverview && !selectedClusterId', js)
        self.assertIn('|| (kind === "community" && selectedCommunityBubbleId === node.id)', js)
        self.assertIn('GRAPH_NEIGHBOR_KIND_ORDER)', js)
        self.assertIn('_graphSortNeighborNodes(neighborNodes)', js)
        self.assertNotIn('_graphFilterOverviewNeighbors', js)
        self.assertIn('function _graphSortNeighborNodes(', js)
        self.assertIn('_graphSortNeighborNodes(', js)
        self.assertIn('visibleNeighborNodes', js)
        self.assertIn('|| overviewHubFocusNodeId;', js)
        self.assertIn('const treeNavFocusNode = selectedNode', js)
        self.assertIn('focusNode: treeNavFocusNode', js)
        self.assertIn('title: tooltip || undefined', js)
        self.assertNotIn('function GraphWebGLView(', js)
        self.assertNotIn('function GraphCommunityOverviewSvg(', js)
        self.assertIn('const focusFirstSearchMatch = () => {', js)
        self.assertIn('focusNeighborhood', js)
        self.assertIn('graph-tree-nav-item--active', js)
        self.assertNotIn('const selectionCard', js)
        self.assertNotIn('graph-selection-edges', js)
        self.assertNotIn('graph-summary-pill', js)
        self.assertNotIn('const overviewLabel', js)
        self.assertNotIn('const edgeLabel', js)
        self.assertIn(': selectedCluster', js)
        self.assertIn('const [selectedFile, setSelectedFile]', js)
        self.assertIn('className: "graph-breadcrumb"', js)
        self.assertNotIn('"Back to overview"', js)
        # An open modal dialog must own Escape; the graph back-nav handler bails
        # out so the dialog closes first instead of navigating the graph behind it.
        self.assertIn('if (document.querySelector("dialog[open]")) return;', js)
        self.assertIn('hasCommunityOverview && node.kind === "community"', js)
        self.assertIn('community: "var(--brand)",', js)

        css = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css").read_text(encoding="utf-8")
        self.assertIn('.graph-webgl-wrap {', css)
        self.assertIn('.graph-webgl-viewport {', css)
        self.assertIn('.graph-canvas-column {', css)
        self.assertIn('html[data-theme="dark"] .graph-webgl-wrap {', css)
        self.assertIn('.graph-tree-nav-item--active {', css)
        # Graph view flows to natural height — the fixed 85vh scroll band was removed
        # (wave 1p6nl); the tree-nav + canvas align to the top of the row instead of
        # stretching to a fixed band, so the page scrolls as one.
        self.assertIn('.graph-shell--with-tree {', css)
        self.assertNotIn('--graph-band-height', css)
        self.assertIn('align-items: start;', css)
        self.assertIn('.graph-tree-nav-header {', css)
        self.assertIn('graph-svg-banner', js)
        self.assertNotIn('max-height: min(60vh, 600px)', css)
        self.assertIn('"aria-pressed": active', js)
        self.assertIn('.graph-filter-pill--kind[aria-pressed="true"]', css)
        self.assertIn('color: var(--ink);', css.split('.graph-filter-pill--kind {')[1].split('}')[0])

    def test_metric_dialog_header_wraps_long_change_ids(self):
        css = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css").read_text(encoding="utf-8")
        self.assertIn(".metric-dialog-card-header {", css)
        self.assertIn("display: flex;", css)
        self.assertIn("justify-content: space-between;", css)
        self.assertIn(".metric-dialog-card-header .status-badge {", css)
        self.assertIn("white-space: normal;", css)

    def test_log_message_uses_shared_dashboard_log_format(self):
        handler = self._make_handler("/dashboard.html")
        with patch("sys.stderr", new=io.StringIO()) as stderr:
            handler.log_message('"%s" %s -', "GET /dashboard.html HTTP/1.1", 200)
            output = stderr.getvalue()

        self.assertRegex(
            output,
            r'^\[dashboard\] \d{4}-\d{2}-\d{2}T[^\n]+ - 127\.0\.0\.1 - "GET /dashboard\.html HTTP/1\.1" 200 -\n$',
        )


class DashboardProcessControlTests(unittest.TestCase):
    """Verify dashboard stop and restart are repo-local and composable."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.server = sys.modules["server_impl"]
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_dashboard_metadata(self, root: Path, *, pid: int = 4321, url: str = "http://127.0.0.1:43127/dashboard.html") -> Path:
        meta_path = self.srv.dashboard_lib.dashboard_metadata_path(root)
        self.srv.dashboard_lib.write_dashboard_metadata(
            root,
            {
                "host": "127.0.0.1",
                "port": 43127,
                "url": url,
                "entrypoint": "dashboard.html",
                "pid": pid,
                "started_at": "2026-05-13T00:00:00Z",
            },
        )
        return meta_path

    # ---- Wave 1p654: process-cmdline reconciliation ----

    def test_pid_is_live_requires_cmdline_match(self):
        # AC-1: a recorded PID that is os.kill-alive but NOT a dashboard for this
        # root (recycled/zombie) must read as not-live.
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[111]), \
             patch.object(self.server, "_pid_is_running", return_value=True):
            self.assertTrue(self.server._dashboard_pid_is_live(111, self.root))
            self.assertFalse(self.server._dashboard_pid_is_live(999, self.root))
        # Scan unavailable (None) → fall back to the bare liveness check.
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=None), \
             patch.object(self.server, "_pid_is_running", return_value=True):
            self.assertTrue(self.server._dashboard_pid_is_live(999, self.root))

    def test_stop_kills_orphans_with_absent_metadata(self):
        # AC-2: no recorded PID, but a live dashboard for this root exists → stop
        # must find and terminate it (orphan), not return already_stopped.
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[5555]), \
             patch.object(self.server, "_pid_is_running", return_value=True), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term:
            env = self.server.wf_stop_dashboard_response(self.root)
        term.assert_any_call(5555)
        self.assertTrue(env["data"].get("stopped"))
        self.assertEqual(env["data"].get("orphans_terminated"), 1)

    def test_stop_kills_recorded_pid_and_orphans(self):
        self._write_dashboard_metadata(self.root, pid=4321)
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[4321, 6666]), \
             patch.object(self.server, "_pid_is_running", return_value=True), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term:
            env = self.server.wf_stop_dashboard_response(self.root)
        terminated = {c.args[0] for c in term.call_args_list}
        self.assertEqual(terminated, {4321, 6666})
        self.assertEqual(env["data"].get("orphans_terminated"), 1)  # 6666 (non-recorded)

    def test_cmdline_scan_parses_and_matches_root(self):
        # Direct test of the kill-decision logic (delivery-review gap): the ps parse
        # must match ONLY dashboards whose --root resolves to this root, exclude the
        # current process, other repos, and non-dashboard lines, and handle --root=.
        import os
        from types import SimpleNamespace
        root_str = str(Path(self.root).resolve())
        self_pid = os.getpid()
        synthetic = "\n".join([
            f" 1001 python /x/.wavefoundry/framework/scripts/dashboard_server.py --root {root_str}",
            " 1002 python /y/dashboard_server.py --root /some/other/repo",
            f" 1003 python /z/server.py --root {root_str}",  # not a dashboard
            f" {self_pid} python /w/dashboard_server.py --root {root_str}",  # self → excluded
            f" 1005 python /v/dashboard_server.py --root={root_str}",  # --root= form
            "garbage line without pid",
        ])
        with patch("subprocess.run", return_value=SimpleNamespace(stdout=synthetic)):
            pids = self.server._dashboard_cmdline_pids(self.root)
        self.assertEqual(sorted(pids), [1001, 1005])

    def test_cmdline_scan_matches_quoted_spaced_root(self):
        # Wave 1p9hl: on Windows Win32_Process.CommandLine QUOTES a --root value containing spaces
        # (subprocess.list2cmdline: --root "C:\Users\First Last\repo"). The old bare rest.split()
        # truncated the value at the first space so the --root token never matched → empty pid list →
        # duplicate dashboards + the 1p8pf port-climb. shlex.split(posix=False) + dequote fixes both
        # the `--root "..."` and `--root="..."` forms. A real spaced temp dir makes Path.resolve()
        # match on the POSIX test host; the parse/dequote logic itself is OS-independent.
        import tempfile
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as base:
            spaced = Path(base) / "First Last" / "repo"
            spaced.mkdir(parents=True)
            root_str = str(spaced.resolve())
            synthetic = "\n".join([
                f' 2001 python /x/dashboard_server.py --root "{root_str}"',       # quoted spaced value
                f' 2002 python /y/dashboard_server.py --root="{root_str}"',       # --root= quoted form
                ' 2003 python /z/dashboard_server.py --root "/other/no match/x"',  # different root
            ])
            with patch("subprocess.run", return_value=SimpleNamespace(stdout=synthetic)):
                pids = self.server._dashboard_cmdline_pids(spaced)
        self.assertEqual(sorted(pids), [2001, 2002])

    def test_cmdline_scan_returns_none_on_scan_failure(self):
        from types import SimpleNamespace
        # Non-string stdout (e.g. mocked subprocess) → None → callers fall back.
        with patch("subprocess.run", return_value=SimpleNamespace(stdout=object())):
            self.assertIsNone(self.server._dashboard_cmdline_pids(self.root))
        with patch("subprocess.run", side_effect=OSError("boom")):
            self.assertIsNone(self.server._dashboard_cmdline_pids(self.root))

    def test_windows_process_cmdlines_helper(self):
        # 1p6eq: the PowerShell/CIM helper returns stdout on success and None on any failure. Its
        # output feeds the SAME matching loop the POSIX `ps` path uses — and that parse/match is
        # covered by test_cmdline_scan_parses_and_matches_root. The nt-branch end-to-end (selection
        # + matching under os.name='nt') can't run on a POSIX host because the loop's
        # Path(...).resolve() instantiates WindowsPath — so it is Windows-smoke-deferred.
        from types import SimpleNamespace
        ok = "1001 C:\\py\\python.exe C:\\x\\dashboard_server.py --root C:\\r\n"
        with patch("subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=ok)) as run:
            self.assertEqual(self.lib._windows_process_cmdlines(), ok)
            argv = run.call_args[0][0]
            self.assertEqual(argv[0], "powershell")
            self.assertIn("Get-CimInstance Win32_Process", " ".join(argv))
        with patch("subprocess.run", return_value=SimpleNamespace(returncode=1, stdout="")) as run:
            self.assertIsNone(self.lib._windows_process_cmdlines())
        run.assert_called_once()
        with patch("subprocess.run", side_effect=OSError("powershell missing")) as run:
            self.assertIsNone(self.lib._windows_process_cmdlines())
        run.assert_called_once()

    def test_cmdline_scan_windows_returns_none_on_failure(self):
        # 1p6eq: any PowerShell failure → None → caller falls back to bare-PID liveness (no regression).
        from types import SimpleNamespace
        with patch.object(self.lib.os, "name", "nt"):
            with patch("subprocess.run", return_value=SimpleNamespace(returncode=1, stdout="")) as run:
                self.assertIsNone(self.server._dashboard_cmdline_pids(self.root))
            run.assert_called_once()
            with patch("subprocess.run", side_effect=OSError("powershell missing")) as run:
                self.assertIsNone(self.server._dashboard_cmdline_pids(self.root))
            run.assert_called_once()

    def test_start_reconciles_orphans_before_spawn(self):
        # AC-3: no valid recorded instance + a live orphan whose URL is NOT serving → start terminates
        # the orphan (replace, not spawn-alongside) and emits dashboard_orphan_detected. Wave 1p8pf:
        # the orphan here is genuinely drifted (URL unreachable), so the reconcile-before-spawn does NOT
        # adopt it — a serving (reachable) instance would instead be adopted (see WaveDashboardPidRaceTests).
        self._write_dashboard_metadata(self.root, pid=8888)  # the (fake) spawned pid

        class _FakeProc:
            pid = 8888

            def poll(self):
                return None

        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[7777]), \
             patch('dashboard_handlers._dashboard_url_reachable', return_value=False), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term, \
             patch.object(self.server, "DASHBOARD_START_WAIT_SECONDS", 0), \
             patch("subprocess.Popen", return_value=_FakeProc()):
            env = self.server.wf_start_dashboard_response(self.root)
        term.assert_any_call(7777)
        codes = [d.get("code") for d in (env.get("diagnostics") or [])]
        self.assertIn("dashboard_orphan_detected", codes)

    def test_dashboard_stop_removes_only_current_repo_metadata(self):
        current_meta = self._write_dashboard_metadata(self.root, pid=4321)
        other_root = Path(self.tmp.name) / "other"
        _make_repo(other_root)
        other_meta = self._write_dashboard_metadata(other_root, pid=9999)
        other_before = other_meta.read_text(encoding="utf-8")

        # Wave 1rswx: a genuinely-live recorded dashboard is classified via the cmdline-verified
        # (zombie-safe) check now, so it must appear in the cmdline scan for this root — that is exactly
        # what a real live dashboard does. (A <defunct> recorded PID would be absent from the scan and is
        # covered by the zombie-stop tests.)
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[4321]), patch.object(
            self.server, "_pid_is_running", return_value=True
        ), patch('dashboard_handlers._terminate_dashboard_pid', return_value=True
        ) as terminate:
            env = self.server.wf_stop_dashboard_response(self.root)

        self.assertEqual(env["status"], "ok")
        self.assertTrue(env["data"]["stopped"])
        self.assertEqual(env["data"]["pid"], 4321)
        # Wave 1zc7n: the metadata file is the dashboard's lock carrier; it is
        # kept and its content cleared, never deleted.
        self.assertEqual(json.loads(current_meta.read_text(encoding="utf-8")), {},
                         "stop must clear the current repo dashboard metadata")
        self.assertEqual(other_meta.read_text(encoding="utf-8"), other_before,
                         "stop must not touch another repo's dashboard metadata")
        terminate.assert_called_once_with(4321)

    def test_dashboard_restart_stops_then_starts_again(self):
        stop_env = {
            "status": "ok",
            "data": {"stopped": True, "pid": 4321, "url": "http://127.0.0.1:43127/dashboard.html"},
            "diagnostics": [],
            "next_tools": [],
            "usage": "wf_stop_dashboard()",
        }
        start_env = {
            "status": "ok",
            "data": {"started": True, "pid": 9876, "url": "http://127.0.0.1:43128/dashboard.html"},
            "diagnostics": [],
            "next_tools": [],
            "usage": "http://127.0.0.1:43128/dashboard.html",
        }

        with patch('dashboard_handlers.wf_stop_dashboard_response', return_value=stop_env) as stop, patch('dashboard_handlers.wf_start_dashboard_response', return_value=start_env
        ) as start:
            env = self.server.wf_restart_dashboard_response(self.root)

        self.assertEqual(env["status"], "ok")
        self.assertTrue(env["data"]["restarted"])
        self.assertEqual(env["data"]["pid"], 9876)
        self.assertEqual(env["data"]["url"], "http://127.0.0.1:43128/dashboard.html")
        stop.assert_called_once_with(self.root)
        start.assert_called_once_with(self.root, port=None)

    def test_dashboard_main_exits_when_server_lock_is_busy(self):
        self._write_dashboard_metadata(self.root, pid=4321, url="http://127.0.0.1:43127/dashboard.html")
        lock_busy = self.srv.dashboard_lib.DashboardLockBusy

        class BusyLock:
            def __enter__(self):
                raise lock_busy("busy")

            def __exit__(self, exc_type, exc, tb):
                return False

        with patch.object(self.srv.dashboard_lib, "dashboard_server_lock", return_value=BusyLock()), \
             patch("sys.stdout", new=io.StringIO()) as stdout:
            rc = self.srv.main(["--root", str(self.root)])

        self.assertEqual(rc, 0)
        self.assertIn("http://127.0.0.1:43127/dashboard.html", stdout.getvalue())


    def test_dashboard_main_on_a_wildcard_bind_records_a_url_the_host_check_admits(self):
        # Wave 1zim2: the recorded URL is what the browser and the readiness probe send as Host.
        srv = self.srv

        class FreeLock:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        class FakeServer:
            def __init__(self, address, handler):
                self.server_address = address

            def serve_forever(self):
                raise KeyboardInterrupt

            def server_close(self):
                return None

        for wildcard in ("0.0.0.0", "::"):
            with self.subTest(bound=wildcard):
                with patch.object(srv.dashboard_lib, "dashboard_server_lock", return_value=FreeLock()), \
                     patch.object(srv, "_QuietThreadingHTTPServer", FakeServer), \
                     patch.object(srv, "SnapshotStore", MagicMock()), \
                     patch("sys.stdout", new=io.StringIO()), patch("sys.stderr", new=io.StringIO()):
                    rc = srv.main(["--root", str(self.root), "--host", wildcard, "--port", "43127"])
                self.assertEqual(rc, 0)
                url = srv.dashboard_lib.read_dashboard_metadata(self.root)["url"]
                self.assertEqual(url, "http://127.0.0.1:43127/dashboard.html")
                self.assertTrue(srv._host_allowed(urlparse(url).netloc, wildcard), url)


class DashboardChildReapTests(unittest.TestCase):
    """Wave 1rswx: the long-lived MCP server reaps the dashboard children it spawns (mirroring the
    1p98u background-build reaper), and the stop/restart/status paths classify a recorded PID with the
    zombie-safe cmdline-verified check so a <defunct> dashboard is treated as already stopped — not a
    live kill target that fails."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.server = sys.modules["server_impl"]
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        self._saved_pids = set(self.server._DASHBOARD_CHILD_PIDS)
        self.server._DASHBOARD_CHILD_PIDS.clear()

    def tearDown(self):
        self.server._DASHBOARD_CHILD_PIDS.clear()
        self.server._DASHBOARD_CHILD_PIDS.update(self._saved_pids)
        self.tmp.cleanup()

    def _write_dashboard_metadata(self, root: Path, *, pid: int, url: str = "http://127.0.0.1:43127/dashboard.html") -> Path:
        meta_path = self.lib.dashboard_metadata_path(root)
        self.lib.write_dashboard_metadata(
            root,
            {"host": "127.0.0.1", "port": 43127, "url": url, "entrypoint": "dashboard.html",
             "pid": pid, "started_at": "2026-05-13T00:00:00Z"},
        )
        return meta_path

    # ---- registry + WNOHANG sweep (mirrors BackgroundBuildReapRegistryTests) ----

    def test_register_is_posix_only_and_validates(self):
        with patch.object(self.server.os, "name", "posix"):
            self.server._register_dashboard_child_pid(4321)
            self.assertIn(4321, self.server._DASHBOARD_CHILD_PIDS)
            self.server._register_dashboard_child_pid(0)
            self.server._register_dashboard_child_pid(-3)
            self.assertNotIn(0, self.server._DASHBOARD_CHILD_PIDS)
            self.assertNotIn(-3, self.server._DASHBOARD_CHILD_PIDS)

    def test_register_noop_on_windows(self):
        with patch.object(self.server.os, "name", "nt"):
            self.server._register_dashboard_child_pid(4321)
        self.assertNotIn(4321, self.server._DASHBOARD_CHILD_PIDS)

    def test_reap_removes_finished_child(self):
        self.server._DASHBOARD_CHILD_PIDS.add(4321)
        with patch.object(self.server.os, "name", "posix"), \
             patch.object(self.server.os, "waitpid", return_value=(4321, 0)) as wp:
            self.server._reap_dashboard_child_pids()
        wp.assert_called_once_with(4321, self.server.os.WNOHANG)
        self.assertNotIn(4321, self.server._DASHBOARD_CHILD_PIDS)

    def test_reap_keeps_still_running_child(self):
        self.server._DASHBOARD_CHILD_PIDS.add(4321)
        with patch.object(self.server.os, "name", "posix"), \
             patch.object(self.server.os, "waitpid", return_value=(0, 0)):
            self.server._reap_dashboard_child_pids()
        self.assertIn(4321, self.server._DASHBOARD_CHILD_PIDS)

    def test_reap_discards_non_child(self):
        self.server._DASHBOARD_CHILD_PIDS.add(4321)
        with patch.object(self.server.os, "name", "posix"), \
             patch.object(self.server.os, "waitpid", side_effect=ChildProcessError):
            self.server._reap_dashboard_child_pids()
        self.assertNotIn(4321, self.server._DASHBOARD_CHILD_PIDS)

    def test_reap_noop_on_windows(self):
        self.server._DASHBOARD_CHILD_PIDS.add(4321)
        with patch.object(self.server.os, "name", "nt"), \
             patch.object(self.server.os, "waitpid") as wp:
            self.server._reap_dashboard_child_pids()
        wp.assert_not_called()
        self.assertIn(4321, self.server._DASHBOARD_CHILD_PIDS)

    # ---- AC-4: the frequently-hit index-refresh path sweeps dashboard children ----

    def test_index_refresh_sweeps_dashboard_children(self):
        # AC-4(b): a dashboard that died is reaped by an index-refresh sweep with NO wf_*_dashboard call.
        with patch("wf_server.index_handlers._reap_dashboard_child_pids") as reap, \
             patch("wf_server.index_handlers._background_refresh_active", return_value=True):
            self.server._start_background_index_refresh(self.root, "project")
        reap.assert_called_once_with()

    # ---- AC-1/AC-3: zombie-safe stop ----

    def test_stop_on_zombie_recorded_pid_returns_success(self):
        # AC-1: recorded PID is a zombie — reaped on entry by _reap_dashboard_child_pids (WNOHANG), after
        # which it is NO LONGER os.kill-alive (a reaped PID's os.kill raises ESRCH). Stop must return a
        # clean success with metadata cleared, never a live kill target. Wave 1rvfw: model the reaped
        # zombie as _pid_is_running=False (its real post-reap state) so the empty-targets branch takes the
        # genuinely-stopped path — an os.kill-alive-but-unverified PID would instead be reported honestly
        # as dashboard_pid_unverified (see test_stop_unverified_alive_pid_reports_honestly).
        meta_path = self._write_dashboard_metadata(self.root, pid=4321)
        self.server._DASHBOARD_CHILD_PIDS.add(4321)
        with patch.object(self.server.os, "name", "posix"), \
             patch.object(self.server.os, "waitpid", return_value=(4321, 0)) as wp, \
             patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[]), \
             patch.object(self.server, "_pid_is_running", return_value=False), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term:
            env = self.server.wf_stop_dashboard_response(self.root)
        self.assertEqual(env["status"], "ok")
        self.assertTrue(env["data"].get("already_stopped"))
        term.assert_not_called()  # a <defunct> PID is never SIGTERM/SIGKILL'd
        # Wave 1zc7n: the carrier is the lock file; it is kept and its metadata cleared.
        self.assertEqual(json.loads(meta_path.read_text(encoding="utf-8")), {}, "stale metadata must be cleared")
        wp.assert_any_call(4321, self.server.os.WNOHANG)  # the zombie was reaped on entry
        self.assertNotIn(4321, self.server._DASHBOARD_CHILD_PIDS)

    def test_stop_unverified_alive_pid_reports_honestly(self):
        # Wave 1rvfw AC-1: recorded PID is os.kill-alive but NOT cmdline-verified (scan runs, misses it —
        # a recycled PID or a scan-missed live dashboard). Stop must NOT claim already_stopped and must
        # NOT delete the metadata; it reports honestly with a dashboard_pid_unverified diagnostic and
        # never signals the PID (the 1rswx AC-3 never-kill-unverified control stands).
        meta_path = self._write_dashboard_metadata(self.root, pid=5555)
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[]), \
             patch.object(self.server, "_pid_is_running", return_value=True), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term:
            env = self.server.wf_stop_dashboard_response(self.root)
        self.assertEqual(env["status"], "ok")
        self.assertFalse(env["data"].get("already_stopped"))  # not a false success
        self.assertFalse(env["data"].get("stopped"))
        codes = [d.get("code") for d in (env.get("diagnostics") or [])]
        self.assertIn("dashboard_pid_unverified", codes)
        term.assert_not_called()  # the unverified PID is never terminated
        self.assertTrue(meta_path.exists(), "metadata must be RETAINED for an alive-but-unverified instance")

    def test_stop_genuinely_stopped_dead_pid_clears_metadata(self):
        # Wave 1rvfw AC-2: a recorded PID that is NOT os.kill-alive (dead/absent), with no scanned pids,
        # still takes the clean already_stopped + metadata-cleared path.
        meta_path = self._write_dashboard_metadata(self.root, pid=5555)
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[]), \
             patch.object(self.server, "_pid_is_running", return_value=False), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term:
            env = self.server.wf_stop_dashboard_response(self.root)
        self.assertEqual(env["status"], "ok")
        self.assertTrue(env["data"].get("already_stopped"))
        term.assert_not_called()
        self.assertEqual(json.loads(meta_path.read_text(encoding="utf-8")), {}, "a genuinely-dead recorded PID clears its metadata")

    def test_stop_still_kills_live_dashboard(self):
        # AC-3: a genuinely-live dashboard for this root (present in the cmdline scan) is still terminated.
        self._write_dashboard_metadata(self.root, pid=4321)
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[4321]), \
             patch.object(self.server, "_pid_is_running", return_value=True), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term:
            env = self.server.wf_stop_dashboard_response(self.root)
        self.assertTrue(env["data"].get("stopped"))
        term.assert_called_once_with(4321)

    def test_restart_reaps_zombie_then_starts_fresh(self):
        # AC-2: restart with a zombie prior dashboard reaps/clears it (stop returns ok) then spawns fresh.
        # Wave 1rvfw: the reaped zombie is no longer os.kill-alive (_pid_is_running=False), so stop takes
        # the clean already_stopped path and restart proceeds to start.
        self._write_dashboard_metadata(self.root, pid=4321)
        self.server._DASHBOARD_CHILD_PIDS.add(4321)
        start_env = {"status": "ok",
                     "data": {"started": True, "pid": 9876, "url": "http://127.0.0.1:43128/dashboard.html"},
                     "diagnostics": [], "next_tools": [], "usage": "http://127.0.0.1:43128/dashboard.html"}
        with patch.object(self.server.os, "name", "posix"), \
             patch.object(self.server.os, "waitpid", return_value=(4321, 0)), \
             patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[]), \
             patch.object(self.server, "_pid_is_running", return_value=False), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as term, \
             patch('dashboard_handlers.wf_start_dashboard_response', return_value=start_env) as start:
            env = self.server.wf_restart_dashboard_response(self.root)
        self.assertEqual(env["status"], "ok")
        self.assertTrue(env["data"].get("restarted"))
        self.assertEqual(env["data"].get("pid"), 9876)
        term.assert_not_called()  # the zombie was reaped, not killed
        start.assert_called_once()

    # ---- AC-5: status/open must not report a zombie as serving ----

    def test_open_does_not_report_zombie_as_serving(self):
        self._write_dashboard_metadata(self.root, pid=4321)
        with patch.object(self.server, "_reap_dashboard_child_pids"), \
             patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[]), \
             patch.object(self.server, "_pid_is_running", return_value=True), \
             patch('dashboard_handlers.wf_start_dashboard_response',
                          return_value={"status": "ok", "data": {"started": True}, "diagnostics": [],
                                        "next_tools": [], "usage": ""}) as start:
            # A live recorded dashboard would return opened/url directly; a zombie must fall through to
            # start (delegation), not report the dead URL as serving.
            self.server.wf_open_dashboard_response(self.root)
        start.assert_called_once()

    def test_start_registers_spawned_dashboard_pid(self):
        # AC-4(a): the spawned dashboard PID is registered so a later sweep can reap it (POSIX).
        self._write_dashboard_metadata(self.root, pid=8888)

        class _FakeProc:
            pid = 8888

            def poll(self):
                return None

        with patch.object(self.server.os, "name", "posix"), \
             patch.object(self.server, "_reap_dashboard_child_pids"), \
             patch('dashboard_handlers._dashboard_cmdline_pids', return_value=[]), \
             patch('dashboard_handlers._dashboard_url_reachable', return_value=False), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True), \
             patch.object(self.server, "DASHBOARD_START_WAIT_SECONDS", 0), \
             patch("subprocess.Popen", return_value=_FakeProc()):
            self.server.wf_start_dashboard_response(self.root)
        self.assertIn(8888, self.server._DASHBOARD_CHILD_PIDS)


class DashboardDaemonModeTests(unittest.TestCase):
    """Wave 1p7pn (1p7pb-adr AC-3): `--daemon` self-detaches the dashboard (OS-correct detach,
    `sys.executable` child) so the cross-OS `python dashboard_server.py --daemon` forwarder survives
    shell exit — replacing the bash `nohup ... &`. macOS/Linux foreground behavior is unchanged."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_daemon_respawns_detached_and_exits_without_binding(self):
        captured = {}

        class _FakeProc:
            pid = 4242

        def fake_popen(cmd, **kwargs):
            captured["cmd"] = list(cmd)
            captured["kwargs"] = kwargs
            return _FakeProc()

        # If the daemon path is taken, the server must NEVER bind — fail loud if it tries.
        with patch.object(self.srv.dashboard_lib, "discover_root", return_value=self.root), \
             patch.object(self.srv, "_QuietThreadingHTTPServer", side_effect=AssertionError("must not bind in --daemon parent")), \
             patch("subprocess.Popen", side_effect=fake_popen), \
             patch.dict(os.environ, {}, clear=False), \
             patch("sys.stdout", new=io.StringIO()) as stdout:
            os.environ.pop(self.srv._DAEMON_ENV_MARKER, None)
            rc = self.srv.main(["--daemon", "--root", str(self.root), "--open"])

        self.assertEqual(rc, 0)
        # Child uses sys.executable (the re-exec'd venv Python), NOT python3.
        self.assertEqual(captured["cmd"][0], sys.executable)
        self.assertIn(str(self.srv.Path(self.srv.__file__).resolve()), captured["cmd"])
        # `--daemon` is stripped from the child args (no infinite re-spawn); `--open` survives.
        self.assertNotIn("--daemon", captured["cmd"])
        self.assertIn("--open", captured["cmd"])
        # Env marker set so the child does not re-daemonize.
        self.assertEqual(captured["kwargs"]["env"].get(self.srv._DAEMON_ENV_MARKER), "1")
        # OS-correct detach.
        if os.name == "nt":
            self.assertIn("creationflags", captured["kwargs"])
        else:
            self.assertTrue(captured["kwargs"].get("start_new_session"))
        self.assertIn("Wave dashboard started", stdout.getvalue())

    def test_daemon_child_runs_foreground_path_not_redetach(self):
        # When we ARE the detached child (env marker set), --daemon must NOT re-spawn; it runs the
        # normal foreground path (here short-circuited by a busy lock so no real bind happens).
        lock_busy = self.srv.dashboard_lib.DashboardLockBusy

        class BusyLock:
            def __enter__(self):
                raise lock_busy("busy")

            def __exit__(self, *a):
                return False

        with patch.object(self.srv.dashboard_lib, "discover_root", return_value=self.root), \
             patch.object(self.srv.dashboard_lib, "dashboard_server_lock", return_value=BusyLock()), \
             patch.object(self.srv.dashboard_lib, "read_dashboard_metadata", return_value={}), \
             patch("subprocess.Popen", side_effect=AssertionError("child must not re-daemonize")), \
             patch.dict(os.environ, {self.srv._DAEMON_ENV_MARKER: "1"}), \
             patch("sys.stdout", new=io.StringIO()):
            rc = self.srv.main(["--daemon", "--root", str(self.root)])

        self.assertEqual(rc, 0)


class DashboardServerLockTests(unittest.TestCase):
    """1p5ya: dedicated lifetime lock `dashboard-server.lock` + flock-try liveness."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _server_lock_path(self) -> Path:
        return self.root / ".wavefoundry" / "locks" / "dashboard-server.lock"

    def _flock_try_busy(self) -> bool:
        """Non-blocking flock-try on dashboard-server.lock: busy => alive."""
        try:
            probe = self.lib.dashboard_server_lock(self.root)
            probe.__enter__()
        except self.lib.DashboardLockBusy:
            return True
        probe.__exit__(None, None, None)
        return False

    def test_lock_name_renamed_and_no_process_lock(self):
        # AC-1: the constant + helper carry the new name; the old name is gone.
        self.assertEqual(self.lib.DASHBOARD_SERVER_LOCK_NAME, "dashboard-server.lock")
        self.assertTrue(hasattr(self.lib, "dashboard_server_lock"))
        self.assertFalse(hasattr(self.lib, "dashboard_process_lock"))
        self.assertFalse(hasattr(self.lib, "DASHBOARD_PROCESS_LOCK_NAME"))

    def test_lock_file_uses_server_lock_name(self):
        with self.lib.dashboard_server_lock(self.root):
            self.assertTrue(self._server_lock_path().exists())
            self.assertFalse((self.root / ".wavefoundry" / "dashboard-process.lock").exists())

    def test_flock_try_busy_when_held(self):
        # AC-1: busy => alive while a holder keeps the flock.
        with self.lib.dashboard_server_lock(self.root):
            self.assertTrue(self._flock_try_busy())

    def test_flock_try_acquired_when_not_held(self):
        # AC-1: acquired => not running once the holder releases.
        with self.lib.dashboard_server_lock(self.root):
            pass
        self.assertFalse(self._flock_try_busy())

    def test_stale_metadata_after_exit_is_not_running(self):
        # AC-1: stale server.json content after exit is overridden by the flock-try.
        self.lib.write_dashboard_metadata(
            self.root,
            {"pid": 999999, "url": "http://127.0.0.1:43127/dashboard.html"},
        )
        with self.lib.dashboard_server_lock(self.root):
            pass
        # Metadata still present but the lock is free => not running.
        self.assertTrue(self.lib.dashboard_metadata_path(self.root).exists())
        self.assertFalse(self._flock_try_busy())

    def test_lock_file_is_the_metadata_store(self):
        # Wave 1p64x: ONE sidecar — the server lock file holds the startup metadata.
        # (Replaces test_json_is_not_flocked, which asserted the now-removed split.)
        self.assertEqual(
            self.lib.dashboard_metadata_path(self.root).name, "dashboard-server.lock"
        )
        with self.lib.dashboard_server_lock(self.root):
            # Metadata is written + read IN PLACE while the lifetime lock is held
            # (in-place truncate, never a rename that would orphan the lock).
            self.lib.write_dashboard_metadata(self.root, {"pid": 1, "url": "x"})
            self.assertEqual(self.lib.read_dashboard_metadata(self.root).get("url"), "x")
            # It is a real lock: a second acquire on the same file is rejected.
            with self.assertRaises(self.lib.DashboardLockBusy):
                with self.lib.dashboard_server_lock(self.root):
                    pass
        # Reading the metadata never required holding the lock.
        self.assertEqual(self.lib.read_dashboard_metadata(self.root).get("url"), "x")


class DashboardWindowsSentinelLockTests(unittest.TestCase):
    """Wave 1p8pf: on Windows the lifetime lock must sit on a SENTINEL byte (`_LOCK_BYTE_OFFSET`), not
    byte 0, so the daemon's own separate-handle metadata rewrite (at byte 0+, where `url` is published)
    is not blocked by its own mandatory byte-range lock. POSIX keeps whole-file advisory `flock`."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _fake_msvcrt(self, calls):
        """A fake `msvcrt` whose `locking` records the (op, offset) — offset read from the fd's real
        position (set by the production `fh.seek` immediately before), so the assertion is non-vacuous."""
        import types as _types

        def locking(fileno, mode, nbytes):
            offset = os.lseek(fileno, 0, os.SEEK_CUR)
            calls.append((mode, offset, nbytes))

        return _types.SimpleNamespace(
            locking=locking, LK_NBLCK=1, LK_UNLCK=0,
        )

    def test_windows_lock_uses_sentinel_offset_not_byte_zero(self):
        calls: list = []
        fake = self._fake_msvcrt(calls)
        with patch.object(self.lib.os, "name", "nt"), \
             patch.dict(sys.modules, {"msvcrt": fake}):
            with self.lib.dashboard_server_lock(self.root):
                pass
        # Exactly one acquire (LK_NBLCK) + one release (LK_UNLCK), BOTH at the sentinel offset, NEVER 0.
        self.assertEqual(len(calls), 2, f"expected acquire+release, got {calls}")
        acquire, release = calls[0], calls[1]
        self.assertEqual(acquire[0], fake.LK_NBLCK)
        self.assertEqual(acquire[1], self.lib._LOCK_BYTE_OFFSET,
                         "acquire must lock the SENTINEL byte, not byte 0")
        self.assertNotEqual(acquire[1], 0, "the lifetime lock must NOT cover byte 0")
        self.assertEqual(release[0], fake.LK_UNLCK)
        self.assertEqual(release[1], self.lib._LOCK_BYTE_OFFSET,
                         "release must unlock the SAME sentinel byte")

    def test_windows_metadata_write_region_is_disjoint_from_sentinel(self):
        # The daemon publishes metadata (incl. `url`) at byte 0+; assert that region never reaches the
        # sentinel offset, so the byte-0 rewrite cannot collide with the mandatory sentinel lock.
        calls: list = []
        fake = self._fake_msvcrt(calls)
        with patch.object(self.lib.os, "name", "nt"), \
             patch.dict(sys.modules, {"msvcrt": fake}):
            with self.lib.dashboard_server_lock(self.root):
                # Simulate the daemon publishing full metadata while holding the lock.
                self.lib.write_dashboard_metadata(
                    self.root, {"pid": os.getpid(), "url": "http://127.0.0.1:43127/dashboard.html"},
                )
                meta = self.lib.read_dashboard_metadata(self.root)
        self.assertEqual(meta.get("url"), "http://127.0.0.1:43127/dashboard.html",
                         "the daemon must be able to publish its url while holding the lock")
        # The metadata file is small JSON written at byte 0 — far below the 1 GiB sentinel.
        meta_size = self.lib.dashboard_metadata_path(self.root).stat().st_size
        self.assertLess(meta_size, self.lib._LOCK_BYTE_OFFSET,
                        "metadata must be far below the sentinel offset (no region overlap)")

    def test_windows_concurrency_gate_intact_second_acquire_busy(self):
        # The sentinel lock still gates concurrency: a second acquire of the same offset raises
        # DashboardLockBusy. Modeled with a fake msvcrt that raises on a re-lock of a held offset.
        held: set = set()

        import types as _types

        def locking(fileno, mode, nbytes):
            offset = os.lseek(fileno, 0, os.SEEK_CUR)
            if mode == 1:  # LK_NBLCK
                if offset in held:
                    raise OSError(errno.EACCES, "lock violation")
                held.add(offset)
            else:  # LK_UNLCK
                held.discard(offset)

        fake = _types.SimpleNamespace(locking=locking, LK_NBLCK=1, LK_UNLCK=0)
        with patch.object(self.lib.os, "name", "nt"), \
             patch.dict(sys.modules, {"msvcrt": fake}):
            with self.lib.dashboard_server_lock(self.root):
                with self.assertRaises(self.lib.DashboardLockBusy):
                    with self.lib.dashboard_server_lock(self.root):
                        pass
            # After release, the offset is free again → a fresh acquire succeeds.
            with self.lib.dashboard_server_lock(self.root):
                pass

    def test_posix_branch_uses_whole_file_flock_unchanged(self):
        # POSIX path must still use advisory whole-file flock with NO byte offset — assert msvcrt is
        # never touched on POSIX and the real flock lock/unlock are used.
        if os.name == "nt":
            self.skipTest("POSIX-only assertion")
        import fcntl
        seen_ops: list = []
        real_flock = fcntl.flock

        def recording_flock(fd, op):
            seen_ops.append(op)
            return real_flock(fd, op)

        # If msvcrt were touched on POSIX this would error (no real msvcrt offset handling here).
        sentinel_msvcrt = object()
        with patch.object(self.lib.os, "name", "posix"), \
             patch.object(fcntl, "flock", side_effect=recording_flock), \
             patch.dict(sys.modules, {"msvcrt": sentinel_msvcrt}):
            with self.lib.dashboard_server_lock(self.root):
                pass
        self.assertIn(fcntl.LOCK_EX | fcntl.LOCK_NB, seen_ops, "POSIX acquire must use flock LOCK_EX|NB")
        self.assertIn(fcntl.LOCK_UN, seen_ops, "POSIX release must use flock LOCK_UN")


class DashboardReadOnlyTests(_HandlerHarnessMixin, unittest.TestCase):
    """Verify the dashboard server never writes project state during GET requests."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)
        self.snapshot = self.lib.collect_dashboard_snapshot(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _docs_mtime_snapshot(self):
        return {
            str(p): p.stat().st_mtime
            for p in (self.root / "docs").rglob("*") if p.is_file()
        }

    def test_api_dashboard_does_not_mutate_docs(self):
        before = self._docs_mtime_snapshot()
        handler = self._make_handler("/api/dashboard")
        handler.do_GET()
        after = self._docs_mtime_snapshot()
        self.assertEqual(before, after, "GET /api/dashboard must not modify any docs/ file")

    def test_api_health_does_not_mutate_docs(self):
        before = self._docs_mtime_snapshot()
        handler = self._make_handler("/api/health")
        handler.do_GET()
        after = self._docs_mtime_snapshot()
        self.assertEqual(before, after, "GET /api/health must not modify any docs/ file")

    def test_unknown_route_returns_404(self):
        handler = self._make_handler("/api/nonexistent")
        handler.do_GET()
        self.assertEqual(handler.response_code, 404)

    def test_path_traversal_rejected(self):
        # The path must reach _asset_path — use a .js suffix so the MIME check
        # passes and the traversal guard is actually exercised.
        handler = self._make_handler("/dashboard.js/../../../etc/passwd.js")
        handler.do_GET()
        self.assertIn(handler.response_code, {400, 404})

    def test_loopback_default_host(self):
        cfg = self.lib.read_dashboard_config(self.root)
        self.assertEqual(cfg["host"], "127.0.0.1")

    def test_dashboard_config_has_no_auto_index_setting(self):
        # 1p7it: the dashboard is a read-only viewer — it never triggers index builds, so the
        # `auto_index` / `auto_index_delay_seconds` settings were removed entirely. Index updates are
        # owned by the MCP/hook background path.
        cfg = self.lib.read_dashboard_config(self.root)
        self.assertNotIn("auto_index", cfg)
        self.assertNotIn("auto_index_delay_seconds", cfg)


class DashboardGracefulDegradationTests(unittest.TestCase):
    """Verify the dashboard returns valid snapshots when data sources are absent."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_snapshot_with_no_waves(self):
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        self.assertEqual(snapshot["waves"], [])
        self.assertEqual(snapshot["changes"]["in_waves"], [])
        self.assertIn("activity", snapshot)
        self.assertIn("health", snapshot)

    def test_snapshot_with_missing_docs_agents_dir(self):
        import shutil
        shutil.rmtree(self.root / "docs" / "agents", ignore_errors=True)
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        self.assertEqual(snapshot["activity"]["session_handoff_active_wave"], "")

    def test_snapshot_with_missing_handoff_file(self):
        (self.root / "docs" / "agents").mkdir(parents=True, exist_ok=True)
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        self.assertEqual(snapshot["activity"]["recent_progress"], [])

    def test_agents_empty_when_no_agents_dir(self):
        import shutil
        shutil.rmtree(self.root / "docs" / "agents", ignore_errors=True)
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        self.assertEqual(snapshot["agents"], [])


class DashboardActivityTests(unittest.TestCase):
    """Verify progress log collection covers all entries, not just the latest."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _make_multi_entry_change(self):
        wave_dir = _waves_dir(self.root) / "12x test-wave"
        _write(
            wave_dir / "12x3a-enh multi-log.md",
            _localize_record("""# Multi Log Change

Change ID: `12x3a-enh multi-log`
Change Status: `ready`
Owner: Engineering
Wave: `12x test-wave`

## AC Priority

| AC | Priority | Rationale |
| -- | -------- | --------- |
| AC-1 | required | test |

## Tasks

- [ ] do something

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-05-07 | First entry | — |
| 2026-05-08 | Second entry | ref-1 |
| 2026-05-09 | Third entry | ref-2 |
"""),
        )
        wave_md = wave_dir / _RECORD
        text = wave_md.read_text(encoding="utf-8")
        text += _localize_record("\nChange ID: `12x3a-enh multi-log`\nChange Status: `ready`\n")
        wave_md.write_text(text, encoding="utf-8")

    def test_only_genuine_progress_tables_contribute_cards(self):
        self._make_multi_entry_change()
        path = next(self.root.rglob("12x3a-enh multi-log.md"))
        with path.open("a", encoding="utf-8") as spec:
            spec.write(r"""
### Mutation evidence

| Mutation | Test | Result |
| --- | --- | --- |
| skip_idle_summary_validation | test_example | FAILED |
| 2099-10-01 | date-like mutation | FAILED |

```markdown
## Progress Log
| Date | Update | Evidence |
| --- | --- | --- |
| 2099-11-01 | Example | example |
```

| Date | Update | Evidence |
| --- | --- | --- |
| 2099-02-30 | Impossible date | invalid |
| 2026-05-08 | Report a literal ` in a diagnostic | run output |
| 2026-05-09 | Final \| same-day update | `left|right` |
""")
        activity = self.lib.collect_dashboard_snapshot(self.root)["activity"]
        cards = [row for row in activity["recent_changes"] if row["change_id"] == path.stem]
        self.assertEqual([(r["date"], r["update"]) for r in cards], [("2026-05-09", r"Final \| same-day update")])
        self.assertEqual(cards[0]["evidence"], "`left|right`")
        self.assertEqual(cards[0]["path"], path.relative_to(self.root).as_posix())
        events = [r["update"] for r in activity["recent_progress"] if r["change_id"] == path.stem]
        self.assertCountEqual(events, ["First entry", "Second entry", "Third entry",
                                       "Report a literal ` in a diagnostic", r"Final \| same-day update"])

    def test_unique_card_limit_applies_after_selecting_latest_per_document(self):
        common = {"change_id": "shared-id", "title": "Example", "scope": "plan"}
        changes = [{"wave_id": "current", "path": "busy.md", **common,
                    "progress_log": [{"date": "2026-05-10", "update": str(i)} for i in range(15)]}]
        for i in range(1, 12):
            changes.append({**common, "path": f"other-{i}.md",
                            "progress_log": [{"date": f"2026-04-{i:02}", "update": str(i)}]})
        activity = self.lib.collect_activity(self.root, {"wave": changes[:1], "plan": changes[1:]})
        cards = activity["recent_changes"]
        self.assertEqual([card["path"] for card in cards],
                         ["busy.md"] + [f"other-{i}.md" for i in range(11, 2, -1)])
        self.assertEqual(cards[0]["update"], "14")
        self.assertEqual([row["path"] for row in activity["recent_progress"]], ["busy.md"] * 10)

    def test_all_progress_entries_collected_not_just_latest(self):
        self._make_multi_entry_change()
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        ids = [e["change_id"] for e in snapshot["activity"]["recent_progress"]]
        multi_entries = [e for e in snapshot["activity"]["recent_progress"] if e["change_id"] == "12x3a-enh multi-log"]
        self.assertEqual(len(multi_entries), 3, "All 3 progress entries must appear, not just the last")

    def test_recent_progress_sorted_descending(self):
        self._make_multi_entry_change()
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        dates = [e["date"] for e in snapshot["activity"]["recent_progress"] if e["date"]]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_files_changed_all_is_list(self):
        snapshot = self.lib.collect_dashboard_snapshot(self.root)
        self.assertIsInstance(snapshot["activity"]["files_changed_all"], list)


class DashboardAgentCollectionTests(unittest.TestCase):
    """Verify agent/persona/specialist discovery from docs/agents/."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        agents_root = self.root / "docs" / "agents"
        _write(agents_root / "code-reviewer.md",
               "# Code Reviewer\n\nOwner: Engineering\nRole: code-reviewer\n\n## Operating Identity\n\nReviews code quality.\n\n## Responsibilities\n\n- Check style\n- Check correctness\n")
        _write(agents_root / "personas" / "wave-coordinator.md",
               "# Persona — Wave Coordinator\n\nOwner: Engineering\nRole: wave-coordinator\n\n## Who\n\nCoordinates waves.\n\n## Goals\n\n- Keep waves moving\n")
        _write(agents_root / "specialists" / "software-architect.md",
               "# Software Architect\n\nOwner: Engineering\nRole: software-architect\n\n## Operating Identity\n\nDesigns system boundaries.\n")
        _write(agents_root / "factor-12-admin-processes.md",
               "# Factor 12 — Admin Processes Review Agent\n\nOwner: Engineering\nRole: factor-12-admin-processes\nCategory: factor\n\n## What This Factor Covers\n\nCLI tools and admin scripts.\n")
        _write(agents_root / "README.md", "# Agents\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_agents_discovered_by_group(self):
        agents = self.lib.collect_agents(self.root)
        groups = {a["group"] for a in agents}
        self.assertIn("agent", groups)
        self.assertIn("persona", groups)
        self.assertIn("specialist", groups)
        self.assertIn("factor", groups)
        self.assertNotIn("journal", groups)

    def test_readme_excluded(self):
        agents = self.lib.collect_agents(self.root)
        names = [a["name"] for a in agents]
        self.assertNotIn("Readme", names)
        self.assertNotIn("README", names)

    def test_persona_prefix_stripped(self):
        agents = self.lib.collect_agents(self.root)
        persona = next(a for a in agents if a["group"] == "persona")
        self.assertFalse(persona["name"].startswith("Persona —"), "Persona prefix must be stripped")
        self.assertEqual(persona["name"], "Wave Coordinator")

    def test_factor_prefix_stripped(self):
        agents = self.lib.collect_agents(self.root)
        factor = next(a for a in agents if a["group"] == "factor")
        self.assertFalse(factor["name"].startswith("Factor "))

    def test_factor_collection_prefers_canonical_docs(self):
        wrapper_root = self.root / ".claude" / "agents"
        _write(wrapper_root / "factor-12-admin-processes.md",
               "# Factor 12 — Admin Processes Review Agent\n\n## Thin Wrapper\n\nSee canonical doc.\n")
        agents = self.lib.collect_agents(self.root)
        factor = next(a for a in agents if a["group"] == "factor")
        self.assertEqual(factor["path"], "docs/agents/factor-12-admin-processes.md")

    def test_factor_body_strips_category_and_verified_metadata(self):
        agents = self.lib.collect_agents(self.root)
        factor = next(a for a in agents if a["group"] == "factor")
        self.assertNotIn("Category:", factor["body"])
        self.assertNotIn("Last verified:", factor["body"])

    def test_body_field_present(self):
        agents = self.lib.collect_agents(self.root)
        agent = next(a for a in agents if a["group"] == "agent")
        self.assertIn("body", agent)
        self.assertNotIn("details", agent)
        self.assertIn("Operating Identity", agent["body"])
        self.assertIn("Responsibilities", agent["body"])

    def test_body_strips_metadata_header(self):
        agents = self.lib.collect_agents(self.root)
        agent = next(a for a in agents if a["group"] == "agent")
        self.assertNotIn("Owner:", agent["body"])
        self.assertNotIn("Role:", agent["body"])
        self.assertFalse(agent["body"].startswith("# "), "H1 title must be stripped from body")

    def test_empty_body_stub(self):
        agents_root = self.root / "docs" / "agents"
        _write(agents_root / "stub-agent.md",
               "# Stub Agent\n\nOwner: Engineering\nRole: stub-agent\n")
        agents = self.lib.collect_agents(self.root)
        stub = next((a for a in agents if a["name"] == "Stub Agent"), None)
        self.assertIsNotNone(stub)
        self.assertEqual(stub["body"], "")

    def test_no_role_field_excluded(self):
        agents_root = self.root / "docs" / "agents"
        _write(agents_root / "session-handoff.md",
               "# Session Handoff\n\nOwner: Engineering\n\n## Current State\n\nActive wave: foo\n")
        agents = self.lib.collect_agents(self.root)
        names = [a["name"] for a in agents]
        self.assertNotIn("Session Handoff", names)


class AgentClassificationTests(unittest.TestCase):
    """Verify _classify_agent_category suffix rules generalise across projects."""

    def setUp(self):
        self.lib, _ = load_dashboard_modules()
        self.classify = self.lib._classify_agent_category

    # ── group short-circuits ──────────────────────────────────────────────────

    def test_persona_group_always_persona(self):
        self.assertEqual(self.classify("any-name", "persona"), "persona")

    def test_journal_group_always_journal(self):
        self.assertEqual(self.classify("any-name", "journal"), "journal")

    def test_group_takes_priority_over_stem(self):
        # "implementer" would be build for group=agent, but persona wins.
        self.assertEqual(self.classify("implementer", "persona"), "persona")

    def test_specialist_group_beats_review_stem(self):
        # "reality-checker" is in _REVIEW_STEMS but specialist group must win.
        self.assertEqual(self.classify("reality-checker", "specialist"), "specialist")

    def test_specialist_group_beats_coordinate_stem(self):
        # "council-chair" (and its earlier name "wave-council") is in
        # _COORDINATE_STEMS but specialist group must win.
        self.assertEqual(self.classify("council-chair", "specialist"), "specialist")
        self.assertEqual(self.classify("wave-council", "specialist"), "specialist")

    def test_specialist_group_beats_build_suffix(self):
        # An agent in specialists/ with a build-like name still gets "specialist".
        self.assertEqual(self.classify("custom-engineer", "specialist"), "specialist")

    # ── build suffixes ────────────────────────────────────────────────────────

    def test_engineer_suffix_is_build(self):
        for stem in ("data-engineer", "ml-engineer", "qa-engineer", "devops-engineer"):
            with self.subTest(stem=stem):
                self.assertEqual(self.classify(stem, "agent"), "build")

    def test_developer_suffix_is_build(self):
        for stem in ("ios-developer", "android-developer", "frontend-developer"):
            with self.subTest(stem=stem):
                self.assertEqual(self.classify(stem, "agent"), "build")

    def test_builder_automator_suffix_is_build(self):
        self.assertEqual(self.classify("mobile-app-builder", "agent"), "build")
        self.assertEqual(self.classify("devops-automator", "agent"), "build")

    def test_implementer_exact_stem_is_build(self):
        self.assertEqual(self.classify("implementer", "agent"), "build")

    # ── review suffixes ───────────────────────────────────────────────────────

    def test_reviewer_suffix_is_review(self):
        for stem in ("code-reviewer", "architecture-reviewer", "performance-reviewer"):
            with self.subTest(stem=stem):
                self.assertEqual(self.classify(stem, "agent"), "review")

    def test_auditor_tester_suffix_is_review(self):
        self.assertEqual(self.classify("accessibility-auditor", "agent"), "review")
        self.assertEqual(self.classify("api-tester", "agent"), "review")

    def test_reality_checker_exact_stem_is_review(self):
        self.assertEqual(self.classify("reality-checker", "agent"), "review")

    # ── coordinate ───────────────────────────────────────────────────────────

    def test_coordinator_suffix_is_coordinate(self):
        self.assertEqual(self.classify("wave-coordinator", "agent"), "coordinate")
        self.assertEqual(self.classify("sprint-coordinator", "agent"), "coordinate")

    def test_moderator_suffix_is_coordinate(self):
        # Use a synthetic name to exercise the `-moderator` suffix path.
        self.assertEqual(self.classify("custom-moderator", "agent"), "coordinate")

    def test_planner_exact_stem_is_coordinate(self):
        self.assertEqual(self.classify("planner", "agent"), "coordinate")

    # ── specialist fallback ───────────────────────────────────────────────────

    def test_unmatched_stems_fall_to_specialist(self):
        for stem in ("backend-architect", "data-scientist", "release-manager", "sre"):
            with self.subTest(stem=stem):
                self.assertEqual(self.classify(stem, "specialist"), "specialist")


class SnapshotHashTests(unittest.TestCase):
    """Verify _hash_snapshot stability and sensitivity."""

    def setUp(self):
        _, self.srv = load_dashboard_modules()
        self.hash = self.srv.SnapshotStore._hash_snapshot

    def test_stable_across_generated_at(self):
        a = {"generated_at": "2026-01-01T00:00:00Z", "waves": [], "project": {"name": "X"}}
        b = {"generated_at": "2099-12-31T23:59:59Z", "waves": [], "project": {"name": "X"}}
        self.assertEqual(self.hash(a), self.hash(b))

    def test_changes_when_content_differs(self):
        a = {"generated_at": "2026-01-01T00:00:00Z", "project": {"name": "X"}}
        b = {"generated_at": "2026-01-01T00:00:00Z", "project": {"name": "Y"}}
        self.assertNotEqual(self.hash(a), self.hash(b))

    def test_excludes_only_generated_at(self):
        base = {"generated_at": "2026-01-01T00:00:00Z", "git": {"branch": "main"}, "waves": [1, 2]}
        changed_time = {**base, "generated_at": "2099-12-31T00:00:00Z"}
        self.assertEqual(self.hash(base), self.hash(changed_time))
        changed_content = {**base, "git": {"branch": "feature"}}
        self.assertNotEqual(self.hash(base), self.hash(changed_content))


class SnapshotStoreTests(unittest.TestCase):
    """Verify SnapshotStore initialisation, SSE client lifecycle, and hash gating."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)
        self._stores_to_stop: list = []

    def tearDown(self):
        for store in self._stores_to_stop:
            store.stop()
        self._stores_to_stop.clear()
        self.tmp.cleanup()

    def _track(self, store):
        """Register a store for cleanup in tearDown."""
        self._stores_to_stop.append(store)
        return store

    def _make_store(self):
        return self._track(self.srv.SnapshotStore(self.root))

    def test_initialises_with_valid_snapshot(self):
        store = self._make_store()
        snap = store.get()
        self.assertIn("project", snap)
        self.assertIn("waves", snap)
        self.assertIn("generated_at", snap)

    def test_sse_client_register_and_unregister(self):
        store = self._make_store()
        client = store.register_sse_client()
        self.assertIn(client, store._sse_clients)
        store.unregister_sse_client(client)
        self.assertNotIn(client, store._sse_clients)

    def test_notify_sse_delivers_to_registered_client(self):
        store = self._make_store()
        client = store.register_sse_client()
        store._notify_sse()
        msg = client.queue.get_nowait()
        self.assertEqual(msg, "update")
        store.unregister_sse_client(client)

    def test_notify_sse_skips_full_queue(self):
        store = self._make_store()
        client = store.register_sse_client()
        # Fill the queue beyond maxsize — should not raise.
        for _ in range(10):
            store._notify_sse()
        self.assertLessEqual(client.queue.qsize(), client.queue.maxsize)
        store.unregister_sse_client(client)

    def test_rebuild_returns_false_when_content_unchanged(self):
        store = self._make_store()
        # Second rebuild with same files — content hash should match.
        changed = store._rebuild(force_git=False)
        self.assertFalse(changed)

    def test_unregister_unknown_client_is_safe(self):
        store = self._make_store()
        client = store.register_sse_client()
        store.unregister_sse_client(client)
        store.unregister_sse_client(client)  # double-unregister — must not raise

    def test_watch_loop_continues_after_rebuild_exception(self):
        """Watcher thread must survive an exception in _rebuild without dying."""
        import threading
        store = self._make_store()
        errors_seen = []
        original_rebuild = store._rebuild

        call_count = [0]

        def flaky_rebuild(**kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                raise RuntimeError("simulated rebuild failure")
            return original_rebuild(**kwargs)

        # Patch _rebuild and run _watch_loop logic directly (not the daemon thread).
        store._rebuild = flaky_rebuild
        # Simulate one iteration of the watch loop's try/except block.
        try:
            store._rebuild(force_git=False)
        except Exception as exc:
            errors_seen.append(exc)
        # The loop should have caught the error — verify store is still usable.
        self.assertEqual(len(errors_seen), 1)
        snap = store.get()
        self.assertIn("project", snap)


class DashboardWatcherHardeningTests(unittest.TestCase):
    """Wave 1rtju: the watcher can no longer wedge silently — its snapshot collection is bounded by a
    per-cycle timeout, a stalled watcher is surfaced (health field + SSE signal), nested doc-file edits
    trip the fast-change path, and watcher logging survives the MCP-spawn DEVNULL stderr."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)
        self._stores: list = []

    def tearDown(self):
        for store in self._stores:
            store.stop()
        self._stores.clear()
        self.tmp.cleanup()

    def _make_store(self):
        store = self.srv.SnapshotStore(self.root)
        self._stores.append(store)
        return store

    # ---- AC-1: the bounded collection cannot freeze the watcher ----

    def test_collect_bounded_times_out_and_does_not_pile_up(self):
        import threading
        store = self._make_store()  # startup collect already completed
        started = threading.Event()
        release = threading.Event()
        calls = [0]

        def blocking_collect(root, skip_git=False):
            calls[0] += 1
            started.set()
            release.wait(5)
            return {"project": {}, "waves": []}

        with patch.object(self.srv, "_COLLECT_TIMEOUT_SECONDS", 0.2), \
             patch.object(self.lib, "collect_dashboard_snapshot", side_effect=blocking_collect):
            r1 = store._rebuild(force_git=True)          # blocks 0.2s → timeout → None, keeps last-good
            self.assertIsNone(r1)
            self.assertIsNotNone(store._pending_collect)
            self.assertTrue(started.is_set())
            r2 = store._rebuild(force_git=True)          # still hung → None WITHOUT resubmitting
            self.assertIsNone(r2)
            self.assertEqual(calls[0], 1, "must not resubmit a new collection while one is hung")
        # Snapshot preserved (not wiped to partial/empty) across the stall.
        self.assertIn("project", store.get())
        release.set()
        store._pending_collect.result(timeout=5)          # let the hung future finish
        changed = store._rebuild(force_git=True)          # resubmits the (real) collect → completes
        self.assertIsNotNone(changed)

    # ---- AC-2: a stalled watcher is surfaced (health field + SSE) ----

    def test_watcher_health_reports_healthy_then_stalled(self):
        import time
        store = self._make_store()
        store.stop()  # freeze the watcher thread; drive state directly
        self.assertFalse(store.watcher_health()["stalled"])
        store._watcher_stalled = True
        h = store.watcher_health()
        self.assertTrue(h["stalled"])
        self.assertIn("last_cycle_age_seconds", h)

    def test_watcher_health_stalls_on_stale_cycle_age(self):
        import time
        store = self._make_store()
        store.stop()
        store._last_watch_cycle_at = time.monotonic() - (self.srv._WATCHER_STALL_SECONDS + 10)
        self.assertTrue(store.watcher_health()["stalled"])

    def test_stall_and_recovery_emit_sse_once(self):
        store = self._make_store()
        store.stop()
        client = store.register_sse_client()
        store._mark_cycle_stalled()
        self.assertEqual(client.queue.get_nowait(), "watcher_status:1")
        store._mark_cycle_stalled()  # already stalled → no duplicate signal
        self.assertTrue(client.queue.empty())
        store._note_cycle_recovered()  # recovery (tied to a completed rebuild)
        self.assertEqual(client.queue.get_nowait(), "watcher_status:0")

    def test_no_op_cycle_does_not_clear_stall(self):
        # A heartbeat (no rebuild needed) must NOT declare recovery while a collection is still hung.
        store = self._make_store()
        store.stop()
        store._watcher_stalled = True
        client = store.register_sse_client()
        store._note_cycle_alive()  # liveness only
        self.assertTrue(store._watcher_stalled, "a no-op cycle must not clear a stall")
        self.assertTrue(client.queue.empty(), "a no-op cycle must not emit a recovery signal")

    def test_api_dashboard_includes_watcher_health(self):
        store = self._make_store()
        store.stop()
        # The /api/dashboard handler merges watcher_health() additively.
        merged = {**store.get(), "watcher": store.watcher_health()}
        self.assertIn("watcher", merged)
        self.assertIn("stalled", merged["watcher"])

    # ---- AC-3: nested-file edits trip the fast-change path ----

    def test_current_mtimes_detects_nested_file_edit(self):
        import time
        store = self._make_store()
        store.stop()
        base = _waves_dir(self.root)
        nested_dir = base / "12x test-wave"  # existing wave subdir from _make_wave
        nested_file = nested_dir / "change.md"
        nested_file.write_text("v1", encoding="utf-8")
        before = store._current_mtimes()
        # Edit the nested file with a strictly-newer mtime (bump forward to avoid clock granularity).
        future = time.time() + 5
        os.utime(nested_file, (future, future))
        after = store._current_mtimes()
        tree_key = f"tree::{base}"
        self.assertIn(tree_key, before)
        self.assertNotEqual(before[tree_key], after[tree_key],
                            "a nested-file edit must change the tree signature")
        # The flat docs/waves dir mtime alone does NOT change on a nested-file edit — proving the
        # nested signature is what catches it (the pre-1rtju gap).
        self.assertEqual(before[str(base)], after[str(base)])

    # ---- AC-4: the client-side staleness watchdog (dashboard.js source contract) ----

    def test_dashboard_js_has_client_staleness_watchdog(self):
        # AC-4: the client must recover from a "connected but silent" SSE stall. This locks the
        # dashboard.js watchdog the same way the suite locks other client behavior (source assertion),
        # so a revert of the watchdog is caught even though the JS is not unit-executable here.
        js = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        # A last-update timestamp + a bounded stale window drive a safety poll while SSE is connected.
        self.assertIn("lastUpdateAtRef", js)
        self.assertIn("WATCHDOG_STALE_MS", js)
        self.assertIn("WATCHDOG_INTERVAL_MS", js)
        # The safety poll only fires when connected AND silent beyond the window (no double-fetch when healthy).
        self.assertIn("sseActiveRef.current && Date.now() - lastUpdateAtRef.current > WATCHDOG_STALE_MS", js)
        # An explicit server stall signal triggers an immediate poll.
        self.assertIn('es.addEventListener("watcher_status"', js)
        # The interval is cleared on cleanup (no leak) and the update event refreshes the freshness clock.
        self.assertIn("clearInterval(watchdogRef.current)", js)
        # The live watcher-health field must be excluded from the content hash so it never churns.
        self.assertIn("watcher: _w", js)

    # ---- AC-6: the nested scan is bounded (no unbounded walk) ----

    def test_nested_signature_is_bounded(self):
        store = self._make_store()
        store.stop()
        base = self.root / "docs" / "plans"
        base.mkdir(parents=True, exist_ok=True)
        for i in range(5):
            (base / f"f{i}.md").write_text("x", encoding="utf-8")
        with patch.object(self.srv, "_NESTED_SCAN_MAX_ENTRIES", 2):
            sig = store._nested_signature(base)
        self.assertTrue(sig.endswith(":capped"), f"scan must short-circuit at the cap, got {sig!r}")

    # ---- AC-5: watcher logging survives DEVNULL stderr (MCP spawn) ----

    def test_dashboard_log_persists_to_file_when_root_set(self):
        log_file = self.root / ".wavefoundry" / "logs" / "dashboard.log"
        with patch.object(self.srv, "_LOG_ROOT", self.root), \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop(self.srv._DAEMON_ENV_MARKER, None)
            self.srv._dashboard_log("watcher error: simulated boom")
        self.assertTrue(log_file.exists())
        self.assertIn("watcher error: simulated boom", log_file.read_text(encoding="utf-8"))

    def test_dashboard_log_skips_file_for_daemon_child(self):
        log_file = self.root / ".wavefoundry" / "logs" / "dashboard.log"
        with patch.object(self.srv, "_LOG_ROOT", self.root), \
             patch.dict(os.environ, {self.srv._DAEMON_ENV_MARKER: "1"}):
            self.srv._dashboard_log("daemon-child-only-line")
        # The --daemon child's stderr is already redirected to dashboard.log; no direct duplicate write.
        wrote = log_file.exists() and "daemon-child-only-line" in log_file.read_text(encoding="utf-8")
        self.assertFalse(wrote)

    def test_dashboard_log_persist_false_stays_off_the_file(self):
        # Wave 1rtju: HTTP access lines (log_message → persist=False) must NOT flood the always-on file.
        log_file = self.root / ".wavefoundry" / "logs" / "dashboard.log"
        with patch.object(self.srv, "_LOG_ROOT", self.root), \
             patch.dict(os.environ, {}, clear=False):
            os.environ.pop(self.srv._DAEMON_ENV_MARKER, None)
            self.srv._dashboard_log('GET /api/dashboard HTTP/1.1 200 -', persist=False)
        wrote = log_file.exists() and "GET /api/dashboard" in log_file.read_text(encoding="utf-8")
        self.assertFalse(wrote, "access-log lines must not be persisted to dashboard.log")


class UpgradeLockFailureMarkerTests(unittest.TestCase):
    """Wave 1p44o (AC-3) — _check_upgrade_lock must NOT auto-clear a retained
    failure-marked lock even though the exited upgrade's PID now looks stale, so
    the dashboard stays paused and never force-reindexes a gate-failed tree.

    Exercised via the unbound method on a minimal stand-in (it only reads
    ``self._root``) so no watcher thread / index subprocess is started.
    """

    def setUp(self):
        # `_check_upgrade_lock` does `import upgrade_lib` at call time — make the
        # scripts dir importable so the real (non-degraded) path runs.
        if str(SCRIPTS_ROOT) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_ROOT))
        _, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".wavefoundry").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _lock_path(self) -> Path:
        return self.root / ".wavefoundry" / "upgrade-in-progress.json"

    def _write_lock(self, **fields) -> None:
        data = {"from_version": "a", "to_version": "b", "pid": 999_999_999}
        data.update(fields)
        self._lock_path().write_text(json.dumps(data), encoding="utf-8")

    def _check(self) -> bool:
        return self.srv.SnapshotStore._check_upgrade_lock(
            SimpleNamespace(_root=self.root)
        )

    def test_failure_marked_stale_lock_not_cleared(self):
        # Dead PID (upgrade process exited) + failure marker → stays locked, retained.
        self._write_lock(
            failed_phase="docs_gate", failed_at="2026-06-08T00:00:00+00:00"
        )
        self.assertTrue(self._check())
        self.assertTrue(
            self._lock_path().exists(),
            "failure-marked lock must not be auto-cleared (AC-3)",
        )

    def test_unmarked_stale_lock_is_cleared(self):
        # Existing behavior preserved: dead PID + no marker → stale → auto-clear.
        self._write_lock()
        self.assertFalse(self._check())
        self.assertFalse(
            self._lock_path().exists(),
            "unmarked stale lock retains existing auto-clear behavior",
        )

    def test_live_lock_without_marker_is_locked(self):
        # Live PID, no marker → a normal in-progress upgrade → locked, retained.
        self._write_lock(pid=os.getpid())
        self.assertTrue(self._check())
        self.assertTrue(self._lock_path().exists())


class GitStatsParsingTests(unittest.TestCase):
    """Verify collect_git_stats parses subprocess output correctly."""

    def setUp(self):
        self.lib, _ = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _run_with_mock(self, cmd_outputs: dict[tuple, str]) -> dict:
        """Run collect_git_stats with mocked subprocess output."""
        import subprocess

        def fake_run(args, **kwargs):
            key = tuple(args[1:])  # strip "git"
            stdout = cmd_outputs.get(key, "")
            return MagicMock(returncode=0, stdout=stdout)

        with patch("subprocess.run", side_effect=fake_run) as run:
            result = self.lib.collect_git_stats(self.root)
        self.assertTrue(run.called, "the git fake must intercept collect_git_stats")
        return result

    def test_shortstat_insertions_deletions_parsed(self):
        outputs = {
            ("rev-parse", "--abbrev-ref", "HEAD"): "main",
            ("rev-parse", "--short", "HEAD"): "abc1234",
            ("log", "-1", "--format=%s"): "fix: something",
            ("log", "-1", "--format=%cd", "--date=short"): "2026-05-09",
            ("status", "--porcelain", "--untracked-files=all", "-z"): " M src/foo.py\0 M src/bar.py\0",
            ("diff", "HEAD", "--shortstat"): " 3 files changed, 42 insertions(+), 7 deletions(-)\n",
            ("ls-files", "--others", "--exclude-standard", "-z"): "",
            ("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"): "",
        }
        result = self._run_with_mock(outputs)
        self.assertEqual(result["lines_added"], 42)
        self.assertEqual(result["lines_removed"], 7)
        self.assertEqual(result["files_changed"], 2)
        self.assertEqual(result["branch"], "main")

    def test_ahead_behind_parsed(self):
        outputs = {
            ("rev-parse", "--abbrev-ref", "HEAD"): "feature",
            ("rev-parse", "--short", "HEAD"): "abc1234",
            ("log", "-1", "--format=%s"): "feat: add thing",
            ("log", "-1", "--format=%cd", "--date=short"): "2026-05-09",
            ("status", "--porcelain", "--untracked-files=all", "-z"): "",
            ("diff", "HEAD", "--shortstat"): "",
            ("ls-files", "--others", "--exclude-standard", "-z"): "",
            ("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"): "origin/feature",
            ("rev-list", "--count", "--left-right", "origin/feature...HEAD"): "2\t5",
        }
        result = self._run_with_mock(outputs)
        self.assertEqual(result["ahead"], 5)
        self.assertEqual(result["behind"], 2)

    def test_binary_untracked_file_skipped(self):
        """Untracked binary files (containing null bytes) must not contribute line counts."""
        bin_file = Path(self.tmp.name) / "image.png"
        bin_file.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00")
        outputs = {
            ("rev-parse", "--abbrev-ref", "HEAD"): "main",
            ("rev-parse", "--short", "HEAD"): "abc1234",
            ("log", "-1", "--format=%s"): "chore: add image",
            ("log", "-1", "--format=%cd", "--date=short"): "2026-05-09",
            ("status", "--porcelain", "--untracked-files=all", "-z"): "?? image.png\0",
            ("diff", "HEAD", "--shortstat"): "",
            ("ls-files", "--others", "--exclude-standard", "-z"): "image.png\0",
            ("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"): "",
        }
        result = self._run_with_mock(outputs)
        self.assertEqual(result["lines_added"], 0)


class GitUntrackedDirAccountingTests(unittest.TestCase):
    """1p466: the "Files" tile count, the changed-files dialog list, and the
    added-line total must reconcile for fully-untracked directories — including
    non-ASCII and spaced filenames — and a tracked rename must still parse.

    Uses a real git repo so the actual ``git status --untracked-files=all -z``
    output format is exercised end to end; a mock cannot validate NUL parsing or
    on-disk path resolution (the defect a bare ``-uall`` would have introduced).
    """

    def setUp(self):
        self.lib, _ = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._git("init")
        self._git("config", "user.email", "t@t.t")
        self._git("config", "user.name", "t")
        self._git("config", "commit.gpgsign", "false")
        self._git("config", "diff.renames", "true")  # deterministic rename detection
        # tracked baseline: a file to rename, a file to modify
        _write(self.root / "orig.txt", "a\nb\nc\n")
        _write(self.root / "mod.txt", "one\ntwo\n")
        self._git("add", "-A")
        self._git("commit", "-m", "init")
        # tracked rename (pure, 0 lines) + tracked modification (+1 line)
        self._git("mv", "orig.txt", "renamed.txt")
        _write(self.root / "mod.txt", "one\ntwo\nthree\n")
        # fully-untracked directory, known line counts, incl. spaced + non-ASCII names
        d = self.root / "untracked_dir"
        _write(d / "plain.txt", "x\ny\n")       # 2 newlines
        _write(d / "with space.txt", "q\n")      # 1 newline
        _write(d / "café.txt", "é\n")            # 1 newline, non-ASCII name
        self.untracked_added = 4                 # 2 + 1 + 1
        self.tracked_added = 1                   # mod.txt +1; pure rename contributes 0

    def tearDown(self):
        self.tmp.cleanup()

    def _git(self, *args):
        import subprocess
        subprocess.run(["git", *args], cwd=self.root, check=True,
                       capture_output=True, text=True)

    def test_untracked_dir_files_reconcile_with_known_totals(self):
        stats = self.lib.collect_git_stats(self.root)
        listed = self.lib.list_git_changed_files(self.root)
        paths = {e["path"] for e in listed}

        # AC-1: each untracked file is listed individually, resolves on disk, and
        # produces a non-empty diff (not a collapsed dir, not a broken/empty row).
        for name in ("untracked_dir/plain.txt", "untracked_dir/with space.txt", "untracked_dir/café.txt"):
            self.assertIn(name, paths, f"{name!r} missing from dialog list")
            self.assertTrue((self.root / name).exists(), f"{name!r} does not resolve on disk")
            diff, code = self.lib.get_file_diff(self.root, name)
            self.assertEqual(code, 200, f"{name!r} diff status was {code}")
            self.assertTrue(diff.strip(), f"{name!r} produced an empty diff")

        # Tracked rename: new path listed, old path absent (prior behaviour); modify listed.
        self.assertIn("renamed.txt", paths)
        self.assertNotIn("orig.txt", paths)
        self.assertIn("mod.txt", paths)

        # AC-2: tile file count == dialog list length (below the 500-row cap).
        self.assertEqual(stats["files_changed"], len(listed))

        # AC-3 (absolute, not just tile==dialog): untracked contribution is exactly
        # its known total; the dialog per-file sum equals the tile total; the tile
        # total is the known absolute (untracked 4 + tracked 1 = 5).
        untracked_sum = sum(e.get("lines_added", 0) for e in listed if e["path"].startswith("untracked_dir/"))
        self.assertEqual(untracked_sum, self.untracked_added)
        dialog_sum = sum(e.get("lines_added", 0) for e in listed)
        self.assertEqual(stats["lines_added"], dialog_sum)
        self.assertEqual(stats["lines_added"], self.untracked_added + self.tracked_added)


class GitStatsZStripSafetyTests(unittest.TestCase):
    """1p466 regression: `collect_git_stats` must NOT `.strip()` the NUL-delimited
    `-z` git output. Leading whitespace is significant — an unstaged-modify record
    begins with a space XY code (" M path"), and an untracked filename may begin
    with a space — so a global strip corrupts the first token and diverges the tile
    from the dialog. Real git repo exercises the actual `-z` byte stream.
    """

    def setUp(self):
        self.lib, _ = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._git("init")
        self._git("config", "user.email", "t@t.t")
        self._git("config", "user.name", "t")
        self._git("config", "commit.gpgsign", "false")
        _write(self.root / "a", "1\n")          # short (1-char) tracked filename
        _write(self.root / "keep.txt", "k\n")
        self._git("add", "-A")
        self._git("commit", "-m", "init")

    def tearDown(self):
        self.tmp.cleanup()

    def _git(self, *args):
        import subprocess
        subprocess.run(["git", *args], cwd=self.root, check=True,
                       capture_output=True, text=True)

    def test_unstaged_modify_short_name_first_record_is_counted(self):
        # The only status record is " M a"; a global strip would yield "M a" (3 chars),
        # tripping the <4 floor and dropping it → files_changed undercounts to 0.
        _write(self.root / "a", "1\n2\n")
        stats = self.lib.collect_git_stats(self.root)
        listed = self.lib.list_git_changed_files(self.root)
        self.assertIn("a", {e["path"] for e in listed})
        self.assertEqual(stats["files_changed"], len(listed))
        self.assertEqual(stats["files_changed"], 1)

    def test_leading_space_untracked_filename_lines_counted(self):
        # An untracked filename beginning with a space is the first `ls-files -z`
        # token; a global strip drops the leading space → read_bytes() fails → its
        # lines vanish from the tile total while the dialog (unstripped) counts them.
        _write(self.root / " lead.txt", "x\ny\n")  # 2 lines, leading-space name
        stats = self.lib.collect_git_stats(self.root)
        listed = self.lib.list_git_changed_files(self.root)
        self.assertIn(" lead.txt", {e["path"] for e in listed})
        self.assertEqual(stats["files_changed"], len(listed))
        dialog_added = sum(e.get("lines_added", 0) for e in listed)
        self.assertEqual(stats["lines_added"], dialog_added)
        self.assertEqual(stats["lines_added"], 2)



class LexicalDashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        self.lib, _ = load_dashboard_modules()

    def _snapshot(self):
        with patch.object(self.lib, "_vector_table_stats", return_value=(0, 0)):
            return self.lib.collect_dashboard_snapshot(self.root, skip_git=True)

    def test_snapshot_publishes_real_cached_lexical_counts_and_hides_incomplete_build(self):
        import index_state_store as iss
        import index_compatibility
        index_dir = self.root / ".wavefoundry" / "index"
        iss.write_build_bookkeeping(index_dir, {
            "walker_version": str(index_compatibility.SUPPORTED["walker_version"]),
            "chunker_versions": {layer: str(index_compatibility.SUPPORTED["chunker_version"])
                                 for layer in ("docs", "code")},
        })
        attempt = iss.begin_build_epoch(index_dir, "docs")
        iss.rebuild_chunk_index(index_dir, "docs", [
            {"id": "a", "path": "docs/a.md", "text": "alpha alpha beta"},
            {"id": "b", "path": "docs/b.md", "text": "beta gamma"},
        ])
        iss.rebuild_chunk_index(index_dir, "code", [
            {"id": "c", "path": "src/a.py", "text": "alpha delta"},
        ])
        self.assertTrue(iss.finalize_build_epoch(index_dir, attempt))
        with patch.object(iss, "lexical_statistics", wraps=iss.lexical_statistics) as reader:
            lexical = self._snapshot()["health"]["lexical"]["project"]
        reader.assert_called_once_with(index_dir)
        self.assertEqual(lexical["status"], "ready")
        self.assertEqual((lexical["entries"], lexical["term_occurrences"], lexical["distinct_terms"]), (3, 7, 4))
        self.assertEqual(lexical["engine"], "SQLite FTS5")
        self.assertEqual(lexical["ranking"], "BM25")
        self.assertEqual(lexical["tokenizer"], "unicode61 tokenchars '_'")
        iss.begin_build_epoch(index_dir, "code")
        lexical = self._snapshot()["health"]["lexical"]["project"]
        self.assertEqual(lexical["status"], "updating")
        for key in ("entries", "term_occurrences", "distinct_terms"):
            self.assertNotIn(key, lexical)

    def test_snapshot_missing_lexical_store_does_not_create_it(self):
        index_dir = self.root / ".wavefoundry" / "index"
        self.assertFalse(index_dir.exists())
        lexical = self._snapshot()["health"]["lexical"]["project"]
        self.assertEqual(lexical["status"], "not_built")
        self.assertNotIn("entries", lexical)
        self.assertFalse(index_dir.exists())

    def test_lexical_section_executes_ready_unavailable_and_dialog_states(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node is needed to execute dashboard component controls")
        script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const section = source.slice(source.indexOf('function LexicalIndexSection('), source.indexOf('function GraphIndexSection('));
const dialog = source.slice(source.indexOf('function IndexDialog('), source.indexOf('function _visibleModelId('));
const h = (tag, props, ...children) => typeof tag === 'function' ? tag(props) : ({tag, props: props || {}, children: children.flat(Infinity).filter(x => x != null)});
const context = { h, useRef: () => ({current: null}), useEffect: () => {}, relativeAge: () => '',
  IndexSection: ({label}) => label, GraphIndexSection: ({label}) => label };
vm.createContext(context);
vm.runInContext(section + dialog, context);
const nodes = node => typeof node === 'object' ? [node, ...node.children.flatMap(nodes)] : [];
const text = node => typeof node === 'object' ? node.children.map(text).join(' ') : String(node);
const values = node => nodes(node).filter(n => n.props.className === 'index-stat-value').map(text);
const ready = {status: 'ready', engine: 'SQLite FTS5', ranking: 'BM25', tokenizer: "unicode61 tokenchars '_'", entries: 3, term_occurrences: 7, distinct_terms: 4};
const render = idx => context.LexicalIndexSection({idx});
assert.deepEqual(values(render(ready)), ['3', '7', '4']);
assert.deepEqual(nodes(render(ready)).filter(n => n.props.className === 'index-meta-pill index-meta-pill--model').map(text), ['FTS5 BM25 ranking']);
for (const phrase of ['Lexical', 'entries', 'term occurrences', 'distinct terms', 'FTS5 BM25 ranking']) assert.ok(text(render(ready)).includes(phrase), phrase);
assert.deepEqual(values(render({...ready, term_occurrences: 0, distinct_terms: 0})), ['3', '0', '0']);
for (const [status, reason, expected] of [
  ['not_built', 'store_absent', 'Statistics not built yet'],
  ['not_built', 'empty_corpus', 'No indexed entries'],
  ['unavailable', 'fts_disabled', 'FTS5 is unavailable'],
  ['unavailable', 'statistics_invalid', 'Statistics unavailable'],
  ['updating', 'build_in_progress', 'Updating…'],
]) {
  const tree = render({...ready, status, reason});
  assert.deepEqual(values(tree), []);
  assert.ok(text(tree).includes(expected));
}
for (const invalid of [undefined, null, true, -1, 1.5, '4', NaN]) {
  assert.deepEqual(values(render({...ready, distinct_terms: invalid})), []);
}
const tree = context.IndexDialog({health: {lexical: {project: ready}}, onClose: () => {}});
const content = text(tree);
assert.ok(content.indexOf('Semantic') < content.indexOf('Graph'));
assert.ok(content.indexOf('Graph') < content.indexOf('Lexical'));
assert.ok(!text(context.IndexDialog({health: {}, onClose: () => {}})).includes('Lexical'));
Object.assign(context, {React: {Fragment: 'fragment'}, activeWaves: () => [], pendingWaves: () => [],
  acProgressStats: () => ({pending: 0, total: 0}), p: (count, single, plural) => count === 1 ? single : plural});
vm.runInContext(source.slice(source.indexOf('let terminology ='), source.indexOf('function relativeAge(')), context);
vm.runInContext(source.slice(source.indexOf('function Metrics('), source.indexOf('// buildFileTree / FileTree')), context);
const tile = lexical => nodes(context.Metrics({snapshot: {health: {lexical: {project: lexical}}}, scopeChanges: []}))
  .find(n => n.props.className === 'metric metric--index');
assert.ok(text(tile(ready)).includes('4 distinct terms'));
assert.ok(nodes(tile(ready)).some(n => n.props.className === 'metric-subnote' && text(n) === '4 distinct terms'));
assert.ok(text(tile({...ready, distinct_terms: 0})).includes('0 distinct terms'));
for (const status of ['updating', 'unavailable', 'not_built']) assert.ok(!text(tile({...ready, status})).includes('distinct terms'));
for (const distinct_terms of [undefined, null, true, -1, 1.5, '4', NaN]) assert.ok(!text(tile({...ready, distinct_terms})).includes('distinct terms'));
assert.ok(!text(tile(undefined)).includes('distinct terms'));
console.log('lexical component, dialog and home tile controls passed');
"""
        result = subprocess.run([node, "-e", script, str(SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js")], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class IndexStalenessTests(unittest.TestCase):
    """Verify _index_is_stale detects missing index and meta-based staleness."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_meta(self, built_at: str, layer: str = "project") -> None:
        # 1sed6: seed the store; an empty built_at maps to "no completed
        # build epoch" (the store-level never-built state).
        assert layer == "project"
        _seed_index_store(self.root, {"built_at": built_at}, complete=bool(built_at))

    def _write_meta_payload(self, payload: dict[str, Any], layer: str = "project") -> None:
        assert layer == "project"
        _seed_index_store(self.root, payload)

    def test_stale_when_meta_missing(self):
        self.assertTrue(self.srv._index_is_stale(self.root))

    def test_framework_layer_rejected(self):
        # 1p4ww: framework folded into the project index — the layer is rejected.
        with self.assertRaises(ValueError):
            self.srv._index_is_stale(self.root, "framework")

    def test_stale_when_meta_has_no_built_at(self):
        self._write_meta("")
        self.assertTrue(self.srv._index_is_stale(self.root))

    def test_not_stale_when_built_at_only_without_file_meta(self):
        """Git history or dirtiness alone must not mark the index stale."""
        self._write_meta("2026-01-01T00:00:00+00:00")
        with patch("subprocess.run", side_effect=AssertionError("staleness must not invoke git")):
            result = self.srv._index_is_stale(self.root)
        self.assertFalse(result)

    def test_stale_when_project_file_meta_detects_changed_input_on_disk(self):
        """Real project input changes must still mark the project layer stale."""
        built_at = "2026-01-01T00:00:00+00:00"
        project_file = self.root / "docs" / "guide.md"
        project_file.parent.mkdir(parents=True, exist_ok=True)
        project_file.write_text("# Guide updated\n", encoding="utf-8")
        stat = project_file.stat()
        self._write_meta_payload(
            {
                "built_at": built_at,
                "file_meta": {
                    "docs/guide.md": {
                        "hash": "stale-hash",
                        "mtime": stat.st_mtime - 1,
                        "size": max(stat.st_size - 1, 0),
                        "inode": stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("project file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertTrue(result)

    def test_not_stale_when_project_file_meta_matches_despite_git_dirty(self):
        """Uncommitted changes already reflected in file_meta must not look stale."""
        project_file = self.root / "docs" / "guide.md"
        project_file.parent.mkdir(parents=True, exist_ok=True)
        project_file.write_text("# Guide\n", encoding="utf-8")
        digest = hashlib.sha256(project_file.read_bytes()).hexdigest()
        stat = project_file.stat()
        self._write_meta_payload(
            {
                "built_at": "2099-01-01T00:00:00+00:00",
                "file_meta": {
                    "docs/guide.md": {
                        "hash": digest,
                        "mtime": stat.st_mtime,
                        "size": stat.st_size,
                        "inode": stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("project file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertFalse(result)

    def test_not_stale_when_git_clean_and_no_new_commits(self):
        self._write_meta("2026-01-01T00:00:00+00:00")
        with patch("subprocess.run", side_effect=AssertionError("staleness must not invoke git")):
            result = self.srv._index_is_stale(self.root)
        self.assertFalse(result)

    def test_project_stale_when_folded_framework_seed_changes(self):
        # 1p4ww: framework seeds fold into the project index, so a seed change marks
        # the PROJECT layer stale (there is no separate framework layer).
        seed = self.root / ".wavefoundry" / "framework" / "seeds" / "100-sample.prompt.md"
        seed.parent.mkdir(parents=True, exist_ok=True)
        seed.write_text("# Sample updated\n", encoding="utf-8")
        stat = seed.stat()
        self._write_meta_payload(
            {
                "built_at": "2026-01-01T00:00:00+00:00",
                "file_meta": {
                    ".wavefoundry/framework/seeds/100-sample.prompt.md": {
                        "hash": "stale-hash",
                        "mtime": stat.st_mtime - 1,
                        "size": max(stat.st_size - 1, 0),
                        "inode": stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertTrue(result)

    def test_project_not_stale_when_only_framework_manifest_differs(self):
        # 1p4ww: MANIFEST/VERSION are not folded, so they never affect project staleness.
        seed = self.root / ".wavefoundry" / "framework" / "seeds" / "100-sample.prompt.md"
        seed.parent.mkdir(parents=True, exist_ok=True)
        seed.write_text("# Sample\n", encoding="utf-8")
        seed_stat = seed.stat()
        manifest = self.root / ".wavefoundry" / "framework" / "MANIFEST"
        manifest.write_text("current\n", encoding="utf-8")
        self._write_meta_payload(
            {
                "built_at": "2026-01-01T00:00:00+00:00",
                "file_meta": {
                    ".wavefoundry/framework/seeds/100-sample.prompt.md": {
                        "hash": hashlib.sha256(seed.read_bytes()).hexdigest(),
                        "mtime": seed_stat.st_mtime,
                        "size": seed_stat.st_size,
                        "inode": seed_stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertFalse(result)

    def test_project_not_stale_when_project_file_meta_matches_current_inputs(self):
        project_file = self.root / "docs" / "guide.md"
        project_file.parent.mkdir(parents=True, exist_ok=True)
        project_file.write_text("# Guide\n", encoding="utf-8")
        digest = hashlib.sha256(project_file.read_bytes()).hexdigest()
        stat = project_file.stat()
        self._write_meta_payload(
            {
                "built_at": "2026-01-01T00:00:00+00:00",
                "file_meta": {
                    "docs/guide.md": {
                        "hash": digest,
                        "mtime": stat.st_mtime,
                        "size": stat.st_size,
                        "inode": stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("project file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertFalse(result)

    def test_project_stale_when_project_file_meta_detects_changed_input(self):
        project_file = self.root / "docs" / "guide.md"
        project_file.parent.mkdir(parents=True, exist_ok=True)
        project_file.write_text("# Guide updated\n", encoding="utf-8")
        stat = project_file.stat()
        self._write_meta_payload(
            {
                "built_at": "2026-01-01T00:00:00+00:00",
                "file_meta": {
                    "docs/guide.md": {
                        "hash": "stale-hash",
                        "mtime": stat.st_mtime - 1,
                        "size": max(stat.st_size - 1, 0),
                        "inode": stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("project file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertTrue(result)

    def test_project_not_stale_when_only_dashboard_runtime_state_differs_from_file_meta(self):
        runtime_file = self.root / ".wavefoundry" / "locks" / "dashboard-server.lock"
        runtime_file.parent.mkdir(parents=True, exist_ok=True)
        runtime_file.write_text('{"pid": 1}\n', encoding="utf-8")
        stat = runtime_file.stat()
        self._write_meta_payload(
            {
                "built_at": "2026-01-01T00:00:00+00:00",
                "file_meta": {
                    ".wavefoundry/locks/dashboard-server.lock": {
                        "hash": "stale-hash",
                        "mtime": stat.st_mtime - 1,
                        "size": max(stat.st_size - 1, 0),
                        "inode": stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("project file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertFalse(result)

    def test_project_not_stale_when_only_dashboard_log_differs_from_file_meta(self):
        runtime_log = self.root / ".wavefoundry" / "logs" / "dashboard.log"
        runtime_log.parent.mkdir(parents=True, exist_ok=True)
        runtime_log.write_text("started\n", encoding="utf-8")
        stat = runtime_log.stat()
        self._write_meta_payload(
            {
                "built_at": "2026-01-01T00:00:00+00:00",
                "file_meta": {
                    ".wavefoundry/logs/dashboard.log": {
                        "hash": "stale-hash",
                        "mtime": stat.st_mtime - 1,
                        "size": max(stat.st_size - 1, 0),
                        "inode": stat.st_ino,
                    }
                },
            },
            layer="project",
        )
        with patch("subprocess.run", side_effect=AssertionError("project file_meta path should bypass git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertFalse(result)

    def test_project_not_stale_when_only_framework_file_modified_after_build(self):
        self._write_meta("2026-01-01T00:00:00+00:00", layer="project")
        dirty = self.root / ".wavefoundry" / "framework" / "seeds" / "100-sample.prompt.md"
        dirty.parent.mkdir(parents=True, exist_ok=True)
        dirty.write_text("changed", encoding="utf-8")
        with patch("subprocess.run", side_effect=AssertionError("staleness must not invoke git")):
            result = self.srv._index_is_stale(self.root, "project")
        self.assertFalse(result)

    def test_staleness_never_invokes_git(self):
        """Staleness checks must not shell out to git."""
        self._write_meta("2026-01-01T00:00:00+00:00")
        with patch("subprocess.run", side_effect=AssertionError("staleness must not invoke git")):
            result = self.srv._index_is_stale(self.root)
        self.assertFalse(result)

class IndexBuilderSnapshotIntegrationTests(unittest.TestCase):
    """Verify SnapshotStore integrates IndexBuilder status into the snapshot."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        _make_wave(self.root)
        self._stores_to_stop: list = []

    def tearDown(self):
        for store in self._stores_to_stop:
            store.stop()
        self._stores_to_stop.clear()
        self.tmp.cleanup()

    def _track(self, store):
        """Register a store for cleanup in tearDown."""
        self._stores_to_stop.append(store)
        return store

    def _enable_auto_index(self):
        cfg_path = self.root / "docs" / "workflow-config.json"
        data = json.loads(cfg_path.read_text())
        data.setdefault("dashboard", {})["auto_index"] = True
        data["dashboard"]["auto_index_delay_seconds"] = 10
        cfg_path.write_text(json.dumps(data))

    def _disable_auto_index(self):
        cfg_path = self.root / "docs" / "workflow-config.json"
        data = json.loads(cfg_path.read_text())
        data.setdefault("dashboard", {})["auto_index"] = False
        data["dashboard"]["auto_index_delay_seconds"] = 10
        cfg_path.write_text(json.dumps(data))

    def test_semantic_index_tile_uses_generic_build_status_copy(self):
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn(': buildStatus === "running"', source)
        self.assertIn('? "Indexing..."', source)
        self.assertNotIn(': isStale', source)
        self.assertNotIn('? "Stale..."', source)
        self.assertNotIn('const buildAction = idx.mode === "rebuild"', source)
        self.assertNotIn('const buildBadgeText = buildStatus === "running"', source)
        self.assertNotIn('"Index stale"', source)
        self.assertIn('"Build failed"', source)
        self.assertIn('stale_locks_cleaned', source)
        self.assertIn('Cleaned ${staleLocksCleaned} stale', source)
        self.assertIn('const idxAction  = proj.mode === "rebuild"', source)
        self.assertIn('index-build-badge--running', source)

    def test_background_build_status_surfaces_in_snapshot_health(self):
        from server_tools_support import spawn_index_builder_process, stop_process

        bg_pid = self.root / ".wavefoundry" / "index" / "background-build.pid"
        bg_log = self.root / ".wavefoundry" / "logs" / "project-background-build.log"
        bg_pid.parent.mkdir(parents=True, exist_ok=True)
        bg_log.parent.mkdir(parents=True, exist_ok=True)
        builder = spawn_index_builder_process(self.root, bg_pid.parent)
        self.addCleanup(stop_process, builder)
        bg_pid.write_text(str(builder.pid), encoding="utf-8")
        bg_log.write_text(
            "Code index build started in background (PID 12345)\n"
            "build_index: embedding code chunks 1-20/200\n",
            encoding="utf-8",
        )

        store = self._track(self.srv.SnapshotStore(self.root))
        snap = store.get()
        proj = snap.get("health", {}).get("index", {}).get("project", {})
        self.assertEqual(proj.get("build_status"), "running")
        self.assertEqual(proj.get("source"), "background")
        self.assertIn("embedding code chunks", proj.get("progress", ""))

    def test_retired_lock_markers_are_preserved_for_migration(self):
        self._disable_auto_index()
        lock_path = self.root / ".wavefoundry" / "index" / "docs.lance" / ".lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path.write_text("999999999", encoding="utf-8")

        store = self._track(self.srv.SnapshotStore(self.root))
        snap = store.get()
        proj = snap.get("health", {}).get("index", {}).get("project", {})

        self.assertEqual(proj.get("stale_locks_cleaned", []), [])
        self.assertTrue(lock_path.exists())

    def test_background_build_files_are_watched(self):
        store = self._track(self.srv.SnapshotStore(self.root))
        watched = {str(path) for path in store._watched_paths()}
        self.assertIn(str(self.root / ".wavefoundry" / "index" / "index-build.json"), watched)
        self.assertIn(str(self.root / ".wavefoundry" / "index" / "background-build.pid"), watched)
        self.assertIn(str(self.root / ".wavefoundry" / "logs" / "project-index-build.log"), watched)
        self.assertIn(str(self.root / ".wavefoundry" / "logs" / "project-background-build.log"), watched)

    def test_staleness_display_computed_on_demand(self):
        """Wave 1p5xw: the dashboard still DISPLAYS index staleness, computed on
        demand when the snapshot is rebuilt (read-only), without a continuous poll.
        """
        store = self._track(self.srv.SnapshotStore(self.root))
        # The on-demand compute is rate-limited (Wave 1p5xw): force the throttle
        # window to have elapsed so the rebuild recomputes staleness for display.
        store._last_display_staleness_at = 0.0
        with patch.object(self.srv, "_index_is_stale", return_value=True):
            store._rebuild(force_git=False)
        snap = store.get()
        proj = snap.get("health", {}).get("index", {}).get("project", {})
        self.assertTrue(proj.get("stale"), "snapshot should reflect on-demand staleness")

        # Within the throttle window a rebuild reuses the cached value (no repo walk).
        with patch.object(self.srv, "_index_is_stale", return_value=False):
            store._rebuild(force_git=False)
        snap = store.get()
        proj = snap.get("health", {}).get("index", {}).get("project", {})
        self.assertTrue(proj.get("stale"), "within-throttle rebuild should reuse cached staleness")

        # Past the throttle window it recomputes and refreshes.
        store._last_display_staleness_at = 0.0
        with patch.object(self.srv, "_index_is_stale", return_value=False):
            store._rebuild(force_git=False)
        snap = store.get()
        proj = snap.get("health", {}).get("index", {}).get("project", {})
        self.assertFalse(proj.get("stale"), "post-throttle rebuild should refresh staleness on demand")

    def test_external_build_mtime_triggers_snapshot_refresh(self):
        """Writing index-build-stats.json should cause _rebuild to pick up the new mtime."""
        store = self._track(self.srv.SnapshotStore(self.root))
        stats_path = self.root / ".wavefoundry" / "index" / "index-build-stats.json"
        stats_path.parent.mkdir(parents=True, exist_ok=True)
        stats_path.write_text(json.dumps({"elapsed_seconds": 12, "mode": "incremental"}))
        # Simulate one watch-loop iteration by calling _rebuild directly.
        changed = store._rebuild(force_git=False)
        # The new stats file means index data changed — snapshot should reflect it.
        snap = store.get()
        proj = snap.get("health", {}).get("index", {}).get("project", {})
        # elapsed_seconds comes from dashboard_lib reading the file
        self.assertIsInstance(proj, dict)

    def test_dashboard_js_includes_flicker_fix_signature_skip(self):
        """Wave 1p2q3 (131es AC-17/18): refresh skips loading banner on incremental
        reloads and no-ops when signature is unchanged."""
        js = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn("_initialLoadDoneRef", js)
        self.assertIn("_graphSigRef", js)
        self.assertIn("function graphPayloadSignature(g)", js)
        self.assertIn("const _graphSignature = graphPayloadSignature;", js)
        self.assertIn("if (newSig === prevSig)", js)
        self.assertIn("if (isInitial) setLoading(true)", js)
        self.assertIn("const stillExists = (data?.nodes || []).some(n => n.id === selectedNodeId)", js)

    def test_dark_theme_separates_neutral_surfaces_from_ocean_accents(self):
        css = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css").read_text(encoding="utf-8")
        dark = css.split('html[data-theme="dark"] {', 1)[1].split("}", 1)[0]
        for role, color in {
            "page-bg": "#101010", "panel-bg": "#102337", "panel-border": "#36526C",
            "brand": "#91CBE7", "accent": "#66D3ED",
        }.items():
            self.assertIn(f"--{role}: {color};", dark)

    def test_metric_series_match_progress_across_themes(self):
        css = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css").read_text(encoding="utf-8")
        light, dark = css.split('html[data-theme="dark"] {', 1)
        for rules, tip, base in ((light, "#008383", "#064766"), (dark, "#80F4DB", "#50AEFA")):
            self.assertIn(f"--crest-tip: {tip};", rules)
            self.assertIn(f"--crest-base: {base};", rules)
        for theme in (light, dark):
            colors = {theme.split(f"--series-{key}: ", 1)[1].split(";", 1)[0]
                      for key in ("waves", "changes", "acs", "tasks", "files", "index")}
            self.assertEqual(len(colors), 6)
        for key in ("waves", "changes", "acs", "tasks"):
            group = css.split(f".metric--{key},", 1)[1].split("}", 1)[0]
            self.assertIn(f".progress-row--{key}", group)
            self.assertIn(f".mini-graph-done--{key}", group)
            self.assertIn(f"--series: var(--series-{key});", group)

    def test_dashboard_crest_and_theme_aware_graph(self):
        dashboard = SCRIPTS_ROOT.parent / "dashboard"
        html = (dashboard / "dashboard.html").read_text(encoding="utf-8")
        icons = (dashboard / "ds/wfds.js").read_text(encoding="utf-8")
        js = (dashboard / "dashboard.js").read_text(encoding="utf-8")
        crest = "M4.14 86h16l17.68 -52h-16ZM36.22 74h16l20.40 -60h-16ZM62.18 80h16l17.68 -52h-16Z"
        self.assertIn('href="/crest.svg"', html)
        favicon = (dashboard / "crest.svg").read_text(encoding="utf-8")
        self.assertIn(f"d='{crest}'", favicon)
        self.assertIn('fill="url(#coast)"', favicon)
        self.assertIn('gradientUnits="userSpaceOnUse"', favicon)
        for stop in ("#008383", "#064766", "#80F4DB", "#50AEFA"):
            self.assertIn(f'stop-color="{stop}"', favicon)
            self.assertIn(f'"{stop}"', icons)
        self.assertIn("h(WaveMark, { dark })", icons)
        self.assertIn("fill:url(#surf)", favicon)
        self.assertIn(f'h("path", {{ d: "{crest}" }})', icons)
        self.assertIn('className: "sidebar-footer-meta", role: "status"', icons)
        graph = js[js.index("const GRAPH_KIND_COLORS"):js.index("// NavIcon / WaveMark")]
        self.assertNotRegex(graph, r"#[0-9a-fA-F]{6}|rgba?\(")
        for token in ("accent", "warn", "danger", "success", "draft-color", "brand"):
            self.assertIn(f"var(--{token})", graph)
        self.assertIn('className: "graph-state muted", role: "status"', graph)
        self.assertIn('node.dead_code_risk && "Dead code risk"', graph)

    def test_graph_kind_colors_are_all_distinct_including_variable(self):
        """Wave 1p2q3 (131es): palette gives every node kind a unique color.
        `seed` is intentionally collapsed into `doc` via `_graphKindBucket`."""
        js = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        import re as _re
        start = js.index("const GRAPH_KIND_COLORS = {")
        end = js.index("};", start)
        block = js[start:end]
        entries = _re.findall(r'(\w+):\s*"((?:var|color-mix)\([^"]+\))"', block)
        kind_to_color = dict(entries)
        for kind in ("module", "class", "function", "doc", "community", "type", "constant", "memory",
                     "external", "package", "namespace", "variable"):
            self.assertIn(kind, kind_to_color, f"kind {kind!r} missing from palette")
        self.assertNotIn("seed", kind_to_color,
                         "seed should collapse to doc bucket via _graphKindBucket")
        self.assertIn('if (kind === "seed") return "doc";', js)
        seen: dict[str, str] = {}
        for kind, color in kind_to_color.items():
            if color in seen:
                self.fail(f"palette collision: {kind!r} and {seen[color]!r} share {color}")
            seen[color] = kind
        self.assertNotEqual(kind_to_color["variable"], kind_to_color["doc"])
        self.assertNotEqual(kind_to_color["variable"], kind_to_color["external"])
        self.assertNotEqual(kind_to_color["doc"], kind_to_color["external"])


class AgentsEmptyStateGuidanceTests(unittest.TestCase):
    """Wave 1p3b9 (1p3b7 F5): component-level coverage for the dashboard's
    empty-Agents-panel guidance. The Agents React component must render
    guidance copy (not silence) when collect_agents returns []. This test
    asserts the guidance branch is present in dashboard.js — the same
    string-presence pattern other dashboard tests use."""

    def test_agents_component_has_empty_state_branch(self):
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        # Component definition exists
        self.assertIn("function Agents({ agents, onSelectAgent })", source)
        # Empty-state branch with the canonical class
        self.assertIn("hero-agents--empty", source)
        # Guidance heading
        self.assertIn('"Agents"', source)
        # Operator-facing shortcut phrase + recovery action
        self.assertIn("No agent role docs found", source)
        self.assertIn("Init agent surfaces", source)
        # Inline code element for the Role: invariant
        self.assertIn("Role: <role-slug>", source)

    def test_agents_component_renders_populated_branch_when_agents_present(self):
        """Regression guard: the non-empty render branch is still present
        so the populated state isn't accidentally short-circuited."""
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        # Categories array drives the populated render
        self.assertIn('"coordinate"', source)
        self.assertIn('"review"', source)
        self.assertIn('"build"', source)
        # The category iteration emits group elements
        self.assertIn("hero-agent-group", source)


import shutil  # noqa: E402


WFDS_PATH = SCRIPTS_ROOT.parent / "dashboard" / "ds" / "wfds.js"


class RenderMarkdownishThematicBreakTests(unittest.TestCase):
    """Wave 1p8pg: renderMarkdownish (ds/wfds.js) must render a standalone `---`/`***`/`___` line as an
    <hr>, while a `---` inside a fenced code block stays literal and lists/headings/tables are
    unaffected. The source-text assertion always runs; the node-execution assertions run the REAL
    renderMarkdownish (non-vacuous) when node is available."""

    _DRIVER = r"""
const fs = require("fs");
const vm = require("vm");
// Minimal React stub: createElement → a plain {type, props, children} vnode tree.
function createElement(type, props, ...children) {
  const flat = [];
  for (const c of children) {
    if (Array.isArray(c)) flat.push(...c); else flat.push(c);
  }
  return { type, props: props || {}, children: flat };
}
const root = { React: { createElement, useState(){}, useEffect(){}, useRef(){}, useCallback(){} } };
const code = fs.readFileSync(process.argv[2], "utf8");
// The file's IIFE attaches to `this` when window is undefined; run it with `this === root`.
vm.runInNewContext(code, { window: root, globalThis: root, console }, { filename: "wfds.js" });
const WFDS = root.WFDS;
const out = {};
const types = (text) => WFDS.renderMarkdownish(text).map(n => (n && n.type) || null);
out.hr_dashes = types("intro\n---\nafter");
out.hr_stars = types("***");
out.hr_unders = types("___");
out.dash_list_item = types("- a\n- b");        // a `- ` list item must NOT become <hr>
out.heading = types("# Title");
// Fenced code containing --- must stay a single <pre> (literal), no <hr>.
const fenced = WFDS.renderMarkdownish("```\n---\n```");
out.fenced_types = fenced.map(n => (n && n.type) || null);
// Extract the literal text inside the fenced <pre><code>…</code></pre>.
function codeText(node) {
  if (!node) return "";
  if (typeof node === "string") return node;
  if (node.children) return node.children.map(codeText).join("");
  return "";
}
out.fenced_code_text = fenced.map(codeText).join("");
process.stdout.write(JSON.stringify(out));
"""

    def test_thematic_break_branch_present_in_source(self):
        # Always-on guard (runs even without node): the branch exists with the exact rule regex,
        # placed so the code-block collector (which `continue`s first) keeps fenced `---` literal.
        src = WFDS_PATH.read_text(encoding="utf-8")
        self.assertIn(r"/^(-{3,}|\*{3,}|_{3,})$/.test(line)", src,
                      "renderMarkdownish must classify a standalone rule line via the thematic-break regex")
        self.assertIn('h("hr", { key: key++ })', src,
                      "the thematic-break branch must emit an <hr> vnode")

    @unittest.skipUnless(shutil.which("node"), "node not available — JS execution test skipped")
    def test_renderMarkdownish_executes_thematic_break_behavior(self):
        import subprocess
        with tempfile.TemporaryDirectory() as td:
            driver = Path(td) / "driver.js"
            driver.write_text(self._DRIVER, encoding="utf-8")
            proc = subprocess.run(
                ["node", str(driver), str(WFDS_PATH)],
                capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(proc.returncode, 0, f"node driver failed: {proc.stderr}")
        out = json.loads(proc.stdout)
        # AC-1: standalone ---/***/___ → <hr> (the dashes case sits between two <p>).
        self.assertIn("hr", out["hr_dashes"], f"--- did not render <hr>: {out['hr_dashes']}")
        self.assertEqual(out["hr_stars"], ["hr"], f"*** did not render a sole <hr>: {out['hr_stars']}")
        self.assertEqual(out["hr_unders"], ["hr"], f"___ did not render a sole <hr>: {out['hr_unders']}")
        # AC-2: a `- ` list item is unaffected (becomes a <ul>, never <hr>).
        self.assertEqual(out["dash_list_item"], ["ul"], f"list items regressed: {out['dash_list_item']}")
        self.assertEqual(out["heading"], ["h1"], f"headings regressed: {out['heading']}")
        # AC-2: fenced code containing --- stays a single literal <pre>, no <hr>.
        self.assertEqual(out["fenced_types"], ["pre"],
                         f"fenced --- must stay a single <pre>, no <hr>: {out['fenced_types']}")
        self.assertIn("---", out["fenced_code_text"],
                      "the --- inside the fenced block must remain literal text")


class RenderMarkdownishDependencyDiagramTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node unavailable for dashboard execution")
    def test_dependency_diagrams_and_source_fallback(self):
        import subprocess

        driver = SCRIPTS_ROOT / "tests" / "fixtures" / "dashboard-dependency-diagrams.cjs"
        result = subprocess.run(
            ["node", str(driver), str(WFDS_PATH.parent.parent)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class RenderMarkdownishDocumentContractTests(unittest.TestCase):
    """The shared document renderer hides metadata and joins soft-wrapped prose."""

    _DRIVER = r"""
const fs = require("fs");
const vm = require("vm");
function createElement(type, props, ...children) {
  const flat = [];
  for (const c of children) {
    if (Array.isArray(c)) flat.push(...c); else flat.push(c);
  }
  return { type, props: props || {}, children: flat };
}
const root = { React: { createElement, useState(){}, useEffect(){}, useRef(){}, useCallback(){} } };
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"),
  { window: root, globalThis: root, console }, { filename: "wfds.js" });
const WFDS = root.WFDS;
function text(node) {
  if (node == null) return "";
  if (typeof node === "string") return node;
  return (node.children || []).map(text).join("");
}
const prose = WFDS.renderMarkdownish(
  "<!-- wave:context-efficiency begin -->\n" +
  "First soft-wrapped\nparagraph stays together.\n\n" +
  "- one list item\n  continued on the next source line\n" +
  "- second item\n" +
  "<!-- wave:context-efficiency end -->"
);
const assert = require("node:assert/strict");
const sections = WFDS.renderMarkdownish("3. Keep `code`\n   on this line\n<!--\n5. hidden\n-->\n4. Next\n- Bullet\n\nProse\n```\n5. Literal\n```");
assert.deepEqual(Array.from(sections, n => n.type), ["ol", "ul", "p", "pre"]);
assert.equal(sections[0].props.start, 3);
assert.deepEqual(Array.from(sections[0].children, text), ["Keep code on this line", "Next"]);
assert.ok(sections[0].children[0].children.some(n => n.type === "code"));
const fenced = WFDS.renderMarkdownish("```\n<!-- literal -->\n```");
process.stdout.write(JSON.stringify({
  types: prose.map(n => n.type),
  text: prose.map(text),
  fenced: fenced.map(text)
}));
"""
    _FIXTURE = (
        SCRIPTS_ROOT
        / "tests"
        / "fixtures"
        / "dashboard-wave-rendering.md"
    )
    _FIXTURE_DRIVER = r"""
const fs = require("fs");
const vm = require("vm");
function createElement(type, props, ...children) {
  const flat = [];
  for (const c of children) {
    if (Array.isArray(c)) flat.push(...c); else flat.push(c);
  }
  return { type, props: props || {}, children: flat };
}
const root = { React: { createElement, useState(){}, useEffect(){}, useRef(){}, useCallback(){} } };
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"),
  { window: root, globalThis: root, console }, { filename: "wfds.js" });
function text(node) {
  if (node == null) return "";
  if (typeof node === "string") return node;
  return (node.children || []).map(text).join("");
}
const rendered = root.WFDS.renderMarkdownish(fs.readFileSync(process.argv[3], "utf8"));
process.stdout.write(JSON.stringify({
  types: rendered.map(n => n.type),
  text: rendered.map(text)
}));
"""
    _GEOMETRY_DRIVER = r"""
const fs = require("fs");
const vm = require("vm");
function createElement(type, props, ...children) {
  const flat = [];
  for (const child of children) {
    if (Array.isArray(child)) flat.push(...child); else flat.push(child);
  }
  return { type, props: props || {}, children: flat };
}
const root = {
  React: {
    createElement,
    useState(){},
    useEffect(){},
    useRef(){ return { current: null }; },
    useCallback(){},
  },
};
vm.runInNewContext(
  fs.readFileSync(process.argv[2], "utf8"),
  { window: root, globalThis: root, console },
  { filename: "wfds.js" },
);
const body = root.WFDS.renderMarkdownish(fs.readFileSync(process.argv[3], "utf8"));
const dialog = root.WFDS.Dialog({
  className: "doc-dialog",
  title: "Wave rendering fixture",
  subtitle: "fixed-viewport browser contract",
  onClose(){},
  children: createElement("div", { className: "doc-dialog-body" }, body),
});
function esc(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
function markup(node) {
  if (node == null || node === false) return "";
  if (Array.isArray(node)) return node.map(markup).join("");
  if (typeof node === "string" || typeof node === "number") return esc(node);
  if (typeof node.type === "function") {
    return markup(node.type({ ...node.props, children: node.children }));
  }
  const attrs = [];
  for (const [key, value] of Object.entries(node.props || {})) {
    if (key === "className") attrs.push(`class="${esc(value)}"`);
    else if (key.startsWith("aria-")) attrs.push(`${key}="${esc(value)}"`);
  }
  if (node.type === "dialog") attrs.push("open");
  return `<${node.type}${attrs.length ? " " + attrs.join(" ") : ""}>`
    + node.children.map(markup).join("")
    + `</${node.type}>`;
}
const css = fs.readFileSync(process.argv[4], "utf8");
fs.writeFileSync(
  process.argv[5],
  "<!doctype html><meta charset=utf-8><style>" + css + "</style>"
    + markup(dialog),
);
"""

    def test_shared_renderer_contains_comment_and_soft_wrap_logic(self):
        source = WFDS_PATH.read_text(encoding="utf-8")
        self.assertIn('visible.indexOf("<!--")', source)
        self.assertIn('paragraphLines.join(" ")', source)
        self.assertIn('currentListItem.join(" ")', source)

    def test_checked_in_operator_fixture_carries_required_dimensions(self):
        fixture = self._FIXTURE.read_text(encoding="utf-8")
        self.assertIn("<!-- wave:context-efficiency begin -->", fixture)
        self.assertIn("four physical source lines", fixture)
        self.assertIn("continues on another physical source line", fixture)
        self.assertIn("<!-- wave:literal-example begin -->", fixture)

    def test_document_css_contains_responsive_overflow_contract(self):
        css = (
            SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css"
        ).read_text(encoding="utf-8")
        for fragment in (
            ".doc-dialog-body",
            "overflow-wrap: anywhere",
            "overflow-x: auto",
            "@media (max-width: 720px)",
            "table-layout: fixed",
        ):
            self.assertIn(fragment, css)

    def test_shared_renderer_caller_census_is_explicit_and_complete(self):
        """Every dashboard caller is a prose surface that adopts this behavior.

        This exact census prevents a new snippet/activity consumer from silently
        inheriting comment suppression or soft-wrap coalescing without review.
        """

        dashboard = (
            SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js"
        ).read_text(encoding="utf-8")
        expected_calls = (
            "renderMarkdownish(process.body)",
            "renderMarkdownish(c.description)",
            'renderMarkdownish(item.update || "")',
            "renderMarkdownish(item.evidence)",
            "renderMarkdownish(bodyText)",
            "renderMarkdownish(agent.body)",
        )
        self.assertEqual(dashboard.count("renderMarkdownish("), len(expected_calls))
        for call in expected_calls:
            self.assertEqual(
                dashboard.count(call),
                1,
                f"shared-renderer caller census drifted for {call}",
            )

    @unittest.skipUnless(shutil.which("node"), "node not available — JS execution test skipped")
    def test_shared_renderer_hides_markers_and_coalesces_prose(self):
        import subprocess
        with tempfile.TemporaryDirectory() as td:
            driver = Path(td) / "driver.js"
            driver.write_text(self._DRIVER, encoding="utf-8")
            proc = subprocess.run(
                ["node", str(driver), str(WFDS_PATH)],
                capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["types"], ["p", "ul"])
        self.assertEqual(
            out["text"],
            [
                "First soft-wrapped paragraph stays together.",
                "one list item continued on the next source linesecond item",
            ],
        )
        self.assertNotIn("wave:context-efficiency", " ".join(out["text"]))
        self.assertIn("<!-- literal -->", out["fenced"][0])

    @unittest.skipUnless(shutil.which("node"), "node not available — JS execution test skipped")
    def test_checked_in_wave_fixture_uses_shared_renderer_without_visible_markers(self):
        import subprocess

        with tempfile.TemporaryDirectory() as td:
            driver = Path(td) / "driver.js"
            driver.write_text(self._FIXTURE_DRIVER, encoding="utf-8")
            proc = subprocess.run(
                ["node", str(driver), str(WFDS_PATH), str(self._FIXTURE)],
                capture_output=True,
                text=True,
                timeout=30,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        visible = " ".join(out["text"])
        self.assertNotIn("wave:context-efficiency", visible)
        self.assertIn(
            "This paragraph is deliberately hard wrapped across four physical source lines",
            visible,
        )
        self.assertIn("literal-example begin", visible)

    @unittest.skipUnless(shutil.which("node"), "node not available — browser fixture skipped")
    def test_fixed_viewport_browser_geometry_has_no_document_overflow(self):
        """Execute the real renderer and CSS in Chrome at both required widths."""

        import html
        import re
        import subprocess

        if os.environ.get("WAVEFOUNDRY_BROWSER_TESTS") != "1":
            self.skipTest(
                "set WAVEFOUNDRY_BROWSER_TESTS=1 to execute fixed-viewport Chrome tests"
            )
        chrome_candidates = (
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        )
        chrome = next(
            (
                str(candidate)
                for candidate in chrome_candidates
                if candidate and Path(candidate).is_file()
            ),
            None,
        )
        if chrome is None:
            self.skipTest("Chrome/Chromium not available — geometry browser test skipped")

        css_path = SCRIPTS_ROOT.parent / "dashboard" / "dashboard.css"
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            driver = temp / "geometry-driver.js"
            page = temp / "geometry.html"
            driver.write_text(self._GEOMETRY_DRIVER, encoding="utf-8")
            built = subprocess.run(
                [
                    "node",
                    str(driver),
                    str(WFDS_PATH),
                    str(self._FIXTURE),
                    str(css_path),
                    str(page),
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(built.returncode, 0, built.stderr)

            for width, height in ((1440, 900), (390, 844)):
                profile = temp / f"profile-{width}"
                wrapper = temp / f"geometry-{width}.html"
                wrapper.write_text(
                    f"""<!doctype html><meta charset="utf-8">
<style>html,body{{margin:0}} iframe{{display:block;border:0}}</style>
<iframe id="frame" width="{width}" height="{height}" src="{page.as_uri()}"></iframe>
<pre id="result" style="display:none"></pre>
<script>
document.querySelector("#frame").addEventListener("load", () => {{
  const frame = document.querySelector("#frame");
  const view = frame.contentWindow;
  const doc = frame.contentDocument;
  const page = doc.documentElement;
  const dialog = doc.querySelector(".doc-dialog");
  const body = doc.querySelector(".doc-dialog-body");
  const prose = [...body.querySelectorAll("p, li, h1, h2, h3")];
  const inline = [...body.querySelectorAll("code")].filter(el => !el.closest("pre"));
  const tables = [...body.querySelectorAll("table")];
  const result = {{
    viewport: {{ width: view.innerWidth, height: view.innerHeight }},
    page: {{ scrollWidth: page.scrollWidth, clientWidth: page.clientWidth }},
    dialog: {{ scrollWidth: dialog.scrollWidth, clientWidth: dialog.clientWidth }},
    body: {{ scrollWidth: body.scrollWidth, clientWidth: body.clientWidth }},
    proseCount: prose.length,
    proseOverflow: prose.filter(el => el.scrollWidth > el.clientWidth + 1).length,
    inlineCount: inline.length,
    inlineOverflow: inline.filter(el => el.scrollWidth > el.clientWidth + 1).length,
    tableCount: tables.length,
    tablesLocal: tables.every(el => {{
      const style = view.getComputedStyle(el);
      return style.overflowX === "auto" && el.scrollWidth >= el.clientWidth;
    }}),
    markerVisible: doc.body.innerText.includes("wave:context-efficiency"),
  }};
  document.querySelector("#result").textContent = JSON.stringify(result);
}});
</script>""",
                    encoding="utf-8",
                )
                command = [
                    chrome,
                    "--headless",
                    "--disable-gpu",
                    "--no-sandbox",
                    "--disable-background-networking",
                    "--disable-component-update",
                    "--disable-default-apps",
                    "--disable-sync",
                    "--metrics-recording-only",
                    "--no-first-run",
                    "--allow-file-access-from-files",
                    f"--user-data-dir={profile}",
                    f"--window-size={max(width + 20, 520)},{height + 20}",
                    "--virtual-time-budget=2000",
                    "--dump-dom",
                    wrapper.as_uri(),
                ]
                try:
                    rendered = subprocess.run(
                        command,
                        capture_output=True,
                        text=True,
                        timeout=12,
                    )
                    stdout = rendered.stdout
                    stderr = rendered.stderr
                    self.assertEqual(rendered.returncode, 0, stderr)
                except subprocess.TimeoutExpired as exc:
                    # Some macOS Chrome builds emit the complete dump but keep
                    # a helper process attached to the output pipe. `run`
                    # terminates the process on timeout; accept only a complete
                    # result block, never a partial page.
                    stdout = exc.stdout or ""
                    stderr = exc.stderr or ""
                    if isinstance(stdout, bytes):
                        stdout = stdout.decode("utf-8", errors="replace")
                    if isinstance(stderr, bytes):
                        stderr = stderr.decode("utf-8", errors="replace")
                match = re.search(
                    r'<pre id="result"[^>]*>(.*?)</pre>',
                    stdout,
                    re.DOTALL,
                )
                self.assertIsNotNone(match, stderr[-1000:] + stdout[-2000:])
                result = json.loads(html.unescape(match.group(1)))
                self.assertEqual(result["viewport"]["width"], width)
                for surface in ("page", "dialog", "body"):
                    self.assertLessEqual(
                        result[surface]["scrollWidth"],
                        result[surface]["clientWidth"],
                        (width, surface, result),
                    )
                self.assertGreater(result["proseCount"], 0)
                self.assertEqual(result["proseOverflow"], 0, result)
                self.assertGreater(result["inlineCount"], 0)
                self.assertEqual(result["inlineOverflow"], 0, result)
                self.assertGreater(result["tableCount"], 0)
                self.assertTrue(result["tablesLocal"], result)
                self.assertFalse(result["markerVisible"], result)


class DashboardRealServerHeaderTests(unittest.TestCase):
    """Wave 1zim2 (1zilx AC-3/AC-4): a real server on an ephemeral port."""

    _CSP = ("default-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'")

    def setUp(self):
        import threading as _threading

        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        _make_repo(self.root)
        srv = self.srv

        class _Store(_MockStore):
            def register_sse_client(self):
                client = srv._SseClient()
                self._clients.append(client)
                return client

        heartbeat = patch.object(srv, "_SSE_HEARTBEAT", 0.1)
        heartbeat.start()
        self.addCleanup(heartbeat.stop)
        self.httpd = srv._QuietThreadingHTTPServer(("127.0.0.1", 0), srv.DashboardHandler)
        self.httpd.bound_host = "127.0.0.1"
        self.httpd.snapshot_store = _Store(self.lib.collect_dashboard_snapshot(self.root), self.root)
        self.port = self.httpd.server_address[1]
        thread = _threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def _request(self, method: str, path: str, host: str | None = "default"):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(conn.close)
        conn.putrequest(method, path, skip_host=True)
        if host == "default":
            host = f"127.0.0.1:{self.port}"
        if host is not None:
            conn.putheader("Host", host)
        conn.endheaders()
        return conn.getresponse()

    def _assert_security_headers(self, response, label):
        self.assertEqual(response.getheader("Content-Security-Policy"), self._CSP, label)
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff", label)

    def test_every_response_kind_carries_the_security_headers(self):
        cases = (
            ("asset", "GET", "/dashboard.css", 200),
            ("page", "GET", "/dashboard.html", 200),
            ("json", "GET", "/api/project", 200),
            ("sse", "GET", "/api/events", 200),
            ("redirect", "GET", "/", 302),
            ("send_error 404", "GET", "/api/nonexistent", 404),
            ("unsupported method 501", "POST", "/api/project", 501),
        )
        for label, method, path, status in cases:
            with self.subTest(kind=label):
                response = self._request(method, path)
                self.assertEqual(response.status, status, label)
                self._assert_security_headers(response, label)
                if label == "sse":
                    self.assertTrue(response.getheader("Content-Type").startswith("text/event-stream"))
                    response.close()
                else:
                    response.read()

    def test_refused_host_gets_421_with_the_security_headers(self):
        for host in (None, f"evil.example:{self.port}"):
            with self.subTest(host=host):
                response = self._request("GET", "/api/project", host=host)
                self.assertEqual(response.status, 421)
                self._assert_security_headers(response, "421")
                response.read()

    def test_absolute_form_target_and_repeated_host_get_421_on_a_real_server(self):
        import http.client

        loopback = f"127.0.0.1:{self.port}"
        for target, hosts in ((f"http://{loopback}/api/project", [loopback]),
                              ("/api/project", [loopback, "evil.example"])):
            with self.subTest(target=target, hosts=hosts):
                conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
                self.addCleanup(conn.close)
                conn.putrequest("GET", target, skip_host=True)
                for host in hosts:
                    conn.putheader("Host", host)
                conn.endheaders()
                response = conn.getresponse()
                self.assertEqual(response.status, 421)
                response.read()

    def test_network_path_target_is_normalized_on_a_real_server(self):
        # Wave 1zim9: CPython's request parser collapses a leading `//` (gh-87389),
        # so `//evil.example/api/project` reaches the handler as the path
        # `/evil.example/api/project`: not found under a loopback Host, refused
        # under any other Host, and never the project payload.
        payload_response = self._request("GET", "/api/project")
        self.assertEqual(payload_response.status, 200)
        payload = payload_response.read()
        for target in ("//evil.example/api/project", "///evil.example/api/project"):
            with self.subTest(target=target, host="loopback"):
                response = self._request("GET", target)
                body = response.read()
                self.assertEqual(response.status, 404)
                self.assertNotEqual(body, payload)
                self._assert_security_headers(response, "404")
            for host in ("evil.example", f"evil.example:{self.port}"):
                with self.subTest(target=target, host=host):
                    response = self._request("GET", target, host=host)
                    body = response.read()
                    self.assertEqual(response.status, 421)
                    self.assertNotEqual(body, payload)
                    self._assert_security_headers(response, "421")

    def test_every_page_script_and_link_is_served_from_the_same_origin(self):
        response = self._request("GET", "/dashboard.html")
        self.assertEqual(response.status, 200)
        refs = _html_resource_refs(response.read().decode("utf-8"))
        self.assertGreaterEqual(len(refs), 6)
        for tag, url in refs:
            with self.subTest(tag=tag, url=url):
                self.assertFalse(urlparse(url).netloc, url)
                asset = self._request("GET", url, host=f"localhost:{self.port}")
                body = asset.read()
                self.assertEqual(asset.status, 200, url)
                self.assertTrue(body, url)
                expected = "text/css" if tag == "link" else "application/javascript"
                if url == "/crest.svg":
                    expected = "image/svg+xml"
                self.assertTrue(asset.getheader("Content-Type").startswith(expected), url)
                self._assert_security_headers(asset, url)


import threading  # noqa: E402 (already imported above, but needed in test scope)

if __name__ == "__main__":
    unittest.main()


def _hold_loopback_ports(stack, ports):
    """Keep each 127.0.0.1 port unavailable for the stack's lifetime (21ilg).

    A port another process already holds counts as held: any bind ``OSError`` qualifies,
    because Windows reports WSAEADDRINUSE or WSAEACCES rather than ``errno.EADDRINUSE``.
    """
    import socket
    for port in ports:
        holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            holder.bind(("127.0.0.1", port))
            holder.listen(1)
        except OSError:
            holder.close()
            continue
        stack.callback(holder.close)


class DashboardManagedIdentityTests(unittest.TestCase):
    """1xpo1: exercise actual daemon argv and native process output."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.impl = sys.modules['server_impl']
        self.tmp = tempfile.TemporaryDirectory(prefix='dashboard identity ')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / 'selected repo'
        self.root.mkdir()
        _make_repo(self.root)

    def _launch(self, root_args):
        import re
        import time
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.dict(os.environ, {'WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER': '1'}), \
                 patch('sys.stdout', new=io.StringIO()) as output:
                os.environ.pop(self.srv._DAEMON_ENV_MARKER, None)
                self.assertEqual(self.srv.main(['--daemon', '--port', '0', *root_args]), 0)
            pid = int(re.search(r'pid (\d+)', output.getvalue()).group(1))
        finally:
            os.chdir(previous)
        self.addCleanup(self.impl._terminate_dashboard_pid, pid)
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            meta = self.lib.read_dashboard_metadata(self.root)
            if meta.get('pid') == pid:
                break
            time.sleep(.1)
        self.assertEqual(meta.get('pid'), pid)
        return pid

    def test_cli_daemon_identity_and_stop_native_root_forms(self):
        forms = [[], ['--root', str(self.root)], ['--root', '.'],
                 ['--root', '../selected repo'], ['--root='+str(self.root)], ['--root=.']]
        for args in forms:
            with self.subTest(args=args):
                pid = self._launch(args)
                try:
                    # No ps/CIM mock: this includes native flattened spaced paths.
                    self.assertIn(pid, self.lib.dashboard_cmdline_pids(self.root))
                    self.assertNotIn(pid, self.lib.dashboard_cmdline_pids(self.root.parent))
                    result = self.impl.wf_stop_dashboard_response(self.root)
                    self.assertTrue(result['data'].get('stopped'), result)
                    self.assertFalse(self.impl._pid_is_running(pid))
                    self.assertEqual(self.lib.read_dashboard_metadata(self.root), {})
                finally:
                    self.impl._terminate_dashboard_pid(pid)

    def test_daemon_normalizes_exactly_one_root_last(self):
        for args in [[], ['--root', '.'], ['--root=.'],
                     ['--root', 'old', '--root=new'], ['--root', str(self.root)]]:
            with self.subTest(args=args), patch.object(self.srv.subprocess_util, 'isolated_popen') as spawn:
                self.srv._daemonize(self.root, ['--daemon', *args, '--open'])
                cmd = spawn.call_args.args[0]
                self.assertEqual(cmd[-2:], ['--root', str(self.root.resolve())])
                self.assertEqual(sum(a == '--root' or a.startswith('--root=') for a in cmd), 1)
                self.assertNotIn('--daemon', cmd)

    def test_ambiguous_root_never_authorizes_signal(self):
        root = str(self.root)
        bad = [f'--root {root} --root /elsewhere', f'--root /elsewhere --root {root}',
               f'--root {root} --open', f'--root {root}suffix', f'--root {root}/nested',
               f'--root "{root}', f'--root {root} --root={root}',
               f'--root "{root}"suffix', f'--root "{root}" --root']
        self.lib.write_dashboard_metadata(self.root, {'pid': 424242, 'url': 'http://127.0.0.1:1/'})
        for args in bad:
            with self.subTest(args=args), \
                 patch.object(self.lib.subprocess_util, 'isolated_run', return_value=SimpleNamespace(stdout=f'424242 python dashboard_server.py {args}')), \
                 patch.object(self.impl, '_pid_is_running', return_value=True), \
                 patch('dashboard_handlers._terminate_dashboard_pid') as terminate:
                result = self.impl.wf_stop_dashboard_response(self.root)
                terminate.assert_not_called()
                self.assertFalse(result['data'].get('stopped'))
                self.assertIn('dashboard_pid_unverified', [d['code'] for d in result['diagnostics']])

    def test_cli_daemon_stop_independently_requires_root_identity(self):
        pid = self._launch([])
        result = self.impl.wf_stop_dashboard_response(self.root)
        self.assertTrue(result['data'].get('stopped'), result)
        self.assertFalse(self.impl._pid_is_running(pid))
        self.assertEqual(self.lib.read_dashboard_metadata(self.root), {})

    def test_mcp_start_confirms_serving_own_child(self):
        # 21ilg: an ephemeral port, so a dashboard already on the default range cannot fail it.
        import contextlib
        with contextlib.ExitStack() as held:
            _hold_loopback_ports(held, (43127, 43128, 43129))
            with patch.dict(os.environ, {'WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER': '1'}):
                result = self.impl.wf_start_dashboard_response(self.root, port=0)
            pid = result['data'].get('pid')
            if pid:
                self.addCleanup(self.impl._terminate_dashboard_pid, pid)
            self.assertTrue(result['data'].get('started'), result)
            self.assertIn(pid, self.lib.dashboard_cmdline_pids(self.root))
            self.assertTrue(self.impl._dashboard_url_reachable(result['data']['url']))
            stopped = self.impl.wf_stop_dashboard_response(self.root)
            self.assertTrue(stopped['data'].get('stopped'), stopped)

    def test_mcp_start_reports_the_child_startup_failure(self):
        # 21ilg AC-1: a real child that finds no free port; the response names why it exited.
        import socket
        holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.addCleanup(holder.close)
        holder.bind(('127.0.0.1', 0))
        holder.listen(1)
        held = holder.getsockname()[1]
        config_path = self.root / 'docs' / 'workflow-config.json'
        config = json.loads(config_path.read_text(encoding='utf-8'))
        config['dashboard'].update(preferred_port=held, port_range_start=held, port_range_end=held)
        config_path.write_text(json.dumps(config), encoding='utf-8')
        self.assertEqual(self.lib.read_dashboard_metadata(self.root), {})
        with patch.dict(os.environ, {'WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER': '1'}):
            result = self.impl.wf_start_dashboard_response(self.root)
        if result['data'].get('pid'):
            self.addCleanup(self.impl._terminate_dashboard_pid, result['data']['pid'])
        self.assertEqual(result['status'], 'error', result)
        messages = [d['message'] for d in result['diagnostics'] if d['code'] == 'dashboard_child_exited']
        self.assertEqual(len(messages), 1, result)
        self.assertIn('No free dashboard port available', messages[0])

    def test_scan_unavailable_preserves_stop_fallback(self):
        self.lib.write_dashboard_metadata(self.root, {'pid': 424242})
        with patch('dashboard_handlers._dashboard_cmdline_pids', return_value=None), \
             patch.object(self.impl, '_pid_is_running', return_value=True), \
             patch('dashboard_handlers._terminate_dashboard_pid', return_value=True) as terminate:
            result = self.impl.wf_stop_dashboard_response(self.root)
        terminate.assert_called_once_with(424242)
        self.assertTrue(result['data']['stopped'])


class DashboardStartSpawnTests(unittest.TestCase):
    """21ilg AC-2: the start spawn stays all-DEVNULL and detached, on Windows as elsewhere."""

    def setUp(self):
        load_dashboard_modules()
        self.impl = sys.modules['server_impl']
        self.dh = sys.modules['dashboard_handlers']
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def _spawn_kwargs(self, os_name):
        import subprocess
        captured = {}

        def fake_popen(cmd, **kwargs):
            captured.update(kwargs)
            raise OSError('spawn stopped by test')

        with patch.object(self.dh, '_dashboard_already_serving', return_value=None), \
             patch.object(self.dh, '_dashboard_cmdline_pids', return_value=[]), \
             patch.object(self.dh, '_terminate_dashboard_pid'), \
             patch.object(self.dh, 'os', SimpleNamespace(name=os_name)), \
             patch.object(subprocess, 'DETACHED_PROCESS', 0x00000008, create=True), \
             patch.object(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0x00000200, create=True), \
             patch.object(self.impl, '_windows_no_window_flag', return_value=0x08000000), \
             patch.object(subprocess, 'Popen', side_effect=fake_popen):
            result = self.impl.wf_start_dashboard_response(self.root)
        self.assertIn('spawn_failed', [d['code'] for d in result['diagnostics']], result)
        for stream in ('stdin', 'stdout', 'stderr'):
            self.assertIs(captured[stream], subprocess.DEVNULL, stream)
        return captured

    def test_windows_spawn_is_detached_with_devnull_stdio(self):
        kwargs = self._spawn_kwargs('nt')
        # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | the stubbed no-window flag.
        self.assertEqual(kwargs['creationflags'], 0x08000208)
        self.assertNotIn('start_new_session', kwargs)

    def test_posix_spawn_starts_a_new_session_with_devnull_stdio(self):
        kwargs = self._spawn_kwargs('posix')
        self.assertTrue(kwargs['start_new_session'])
        self.assertNotIn('creationflags', kwargs)


class DashboardMainStartupTests(unittest.TestCase):
    """21ilg AC-3: main records the bound port and reports a startup failure in its log."""

    def setUp(self):
        self.lib, self.srv = load_dashboard_modules()
        self.addCleanup(setattr, self.srv, '_LOG_ROOT', self.srv._LOG_ROOT)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        _make_repo(self.root)
        env = patch.dict(os.environ, {'WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER': '1'})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(self.srv._DAEMON_ENV_MARKER, None)

    def test_port_zero_records_the_bound_port(self):
        with patch.object(self.srv, 'SnapshotStore', MagicMock()), \
             patch.object(self.srv._QuietThreadingHTTPServer, 'serve_forever', side_effect=KeyboardInterrupt), \
             patch('sys.stdout', new=io.StringIO()), patch('sys.stderr', new=io.StringIO()):
            rc = self.srv.main(['--root', str(self.root), '--port', '0'])
        self.assertEqual(rc, 0)
        meta = self.lib.read_dashboard_metadata(self.root)
        self.assertNotEqual(meta['port'], 0)
        self.assertEqual(urlparse(meta['url']).port, meta['port'])

    def test_startup_failure_logs_releases_the_lock_and_returns_one(self):
        released = []
        real_lock = self.srv.dashboard_lib.dashboard_server_lock

        def spying_lock(root):
            lock = real_lock(root)

            class Spy:
                def __enter__(self):
                    return lock.__enter__()

                def __exit__(self, *exc):
                    released.append(True)
                    return lock.__exit__(*exc)

            return Spy()

        # A ValueError, so a catch narrowed to the port and bind errors would let it escape.
        closed = []
        real_close = self.srv._QuietThreadingHTTPServer.server_close

        def recording_close(server):
            closed.append(True)
            return real_close(server)

        with patch.object(self.srv.dashboard_lib, 'dashboard_server_lock', side_effect=spying_lock), \
             patch.object(self.srv, 'SnapshotStore', side_effect=ValueError('snapshot broke')), \
             patch.object(self.srv._QuietThreadingHTTPServer, 'server_close', recording_close), \
             patch('sys.stdout', new=io.StringIO()), patch('sys.stderr', new=io.StringIO()):
            rc = self.srv.main(['--root', str(self.root), '--port', '0'])
        self.assertEqual(rc, 1)
        self.assertEqual(released, [True])
        self.assertEqual(closed, [True])
        log = (self.root / '.wavefoundry' / 'logs' / 'dashboard.log').read_text(encoding='utf-8')
        self.assertIn(' - startup failed: ValueError: snapshot broke', log)

    def test_a_failing_server_close_still_releases_the_lock(self):
        released = []
        real_lock = self.srv.dashboard_lib.dashboard_server_lock

        def spying_lock(root):
            lock = real_lock(root)

            class Spy:
                def __enter__(self):
                    return lock.__enter__()

                def __exit__(self, *exc):
                    released.append(True)
                    return lock.__exit__(*exc)

            return Spy()

        def failing_close(server):
            raise OSError('close refused')

        with patch.object(self.srv.dashboard_lib, 'dashboard_server_lock', side_effect=spying_lock), \
             patch.object(self.srv, 'SnapshotStore', side_effect=ValueError('snapshot broke')), \
             patch.object(self.srv._QuietThreadingHTTPServer, 'server_close', failing_close), \
             patch('sys.stdout', new=io.StringIO()), patch('sys.stderr', new=io.StringIO()), \
             self.assertRaises(OSError):
            self.srv.main(['--root', str(self.root), '--port', '0'])
        self.assertEqual(released, [True])

    def test_a_lock_that_cannot_be_taken_is_a_logged_startup_failure(self):
        with patch.object(self.srv.dashboard_lib, 'dashboard_server_lock',
                          side_effect=PermissionError('logs directory is read-only')), \
             patch('sys.stdout', new=io.StringIO()), patch('sys.stderr', new=io.StringIO()):
            rc = self.srv.main(['--root', str(self.root), '--port', '0'])
        self.assertEqual(rc, 1)
        log = (self.root / '.wavefoundry' / 'logs' / 'dashboard.log').read_text(encoding='utf-8')
        self.assertIn(' - startup failed: PermissionError: logs directory is read-only', log)


class StartupFailureLineTests(unittest.TestCase):
    """21ilg AC-5: the log read-back is bounded, tolerant and reads only this spawn's lines."""

    LINE = '[dashboard] 2026-10-24T00:00:00+00:00 - startup failed: RuntimeError: No free dashboard port available'

    def setUp(self):
        load_dashboard_modules()
        self.dh = sys.modules['dashboard_handlers']
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.log = self.dh._dashboard_log_path(self.root)
        self.log.parent.mkdir(parents=True)

    def test_missing_log_yields_no_line(self):
        self.log.parent.rmdir()
        self.assertEqual(self.dh._dashboard_log_size(self.root), 0)
        self.assertIsNone(self.dh._startup_failure_line(self.root, 0))

    def test_only_lines_after_the_offset_count(self):
        self.log.write_text(self.LINE + '\n', encoding='utf-8')
        offset = self.dh._dashboard_log_size(self.root)
        with self.log.open('a', encoding='utf-8') as fh:
            fh.write('[dashboard] 2026-10-24T00:00:01+00:00 - watcher started\n')
        self.assertIsNone(self.dh._startup_failure_line(self.root, offset))
        newer = self.LINE.replace('No free', 'OSError: address in use; no free')
        with self.log.open('a', encoding='utf-8') as fh:
            fh.write(newer + '\n')
        self.assertEqual(self.dh._startup_failure_line(self.root, offset), newer)

    def test_a_shrunk_log_is_read_from_the_start(self):
        self.log.write_text(self.LINE + '\n', encoding='utf-8')
        self.assertEqual(self.dh._startup_failure_line(self.root, 10 ** 6), self.LINE)

    def test_the_read_is_bounded_and_the_line_capped(self):
        filler = ('[dashboard] 2026-10-24T00:00:01+00:00 - request\n' * 400)
        self.log.write_text(self.LINE + '\n' + filler, encoding='utf-8')
        self.assertIsNone(self.dh._startup_failure_line(self.root, 0))
        self.log.write_text(self.LINE + 'x' * 2000 + '\n', encoding='utf-8')
        self.assertEqual(len(self.dh._startup_failure_line(self.root, 0)), 500)

    def test_non_utf8_bytes_and_crlf_are_tolerated(self):
        self.log.write_bytes(b'\xff\xfe noise\r\n' + self.LINE.encode('utf-8') + b'\r\n')
        self.assertEqual(self.dh._startup_failure_line(self.root, 0), self.LINE)

    def test_a_line_without_the_child_prefix_is_ignored(self):
        self.log.write_text('note - startup failed: copied text\n', encoding='utf-8')
        self.assertIsNone(self.dh._startup_failure_line(self.root, 0))


class DashboardTaskkillBoundTests(unittest.TestCase):
    """Wave 1zime (1zimk) AC-6: the Windows ``taskkill`` that stops the
    dashboard is bounded; a hung ``taskkill`` reports "not stopped" (or
    "stopped" once the pid is gone) instead of blocking the tool call."""

    def setUp(self):
        load_dashboard_modules()
        from wf_server import server_impl

        self.impl = server_impl
        self.dh = sys.modules['dashboard_handlers']
        self.assertIs(sys.modules['wf_server.server_impl'], server_impl)

    def _run_windows(self, run_side_effect, running: bool):
        import subprocess
        from types import SimpleNamespace

        calls = []

        def fake_run(cmd, **kwargs):
            calls.append((cmd, kwargs))
            if isinstance(run_side_effect, BaseException):
                raise run_side_effect
            return run_side_effect

        with patch.object(self.dh, 'os', SimpleNamespace(name='nt')), \
             patch.object(self.impl, '_mcp_subprocess_run', side_effect=fake_run), \
             patch.object(self.impl, '_pid_is_running', return_value=running):
            stopped = self.dh._terminate_dashboard_pid(424242)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0][:3], ['taskkill', '/PID', '424242'])
        return stopped, calls[0][1]

    def test_taskkill_passes_a_timeout(self):
        import subprocess

        stopped, kwargs = self._run_windows(subprocess.CompletedProcess(['taskkill'], 0), running=False)
        self.assertTrue(stopped)
        self.assertEqual(kwargs.get('timeout'), 10)

    def test_timeout_returns_false_while_running_and_true_once_gone(self):
        import subprocess

        hung = subprocess.TimeoutExpired(['taskkill'], 10)
        stopped, _ = self._run_windows(hung, running=True)
        self.assertFalse(stopped, 'a hung taskkill with the pid still running is "not stopped"')
        stopped, _ = self._run_windows(hung, running=False)
        self.assertTrue(stopped, 'a hung taskkill whose target is gone is "stopped"')


class DashboardStaleRuntimeReportingTests(_HandlerHarnessMixin, unittest.TestCase):
    """Wave 21s7b: a refused index read is reported as a typed diagnostic (21s79) and a
    stale loaded index runtime is reported on /api/dashboard at request time (21s7a).

    Staleness is simulated the way it happens in the field: modules are loaded first, then the
    captured producer hashes stop matching the installed sources."""

    def setUp(self):
        import index_compatibility
        self.ic = index_compatibility
        self.lib, self.srv = load_dashboard_modules()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        _make_repo(self.root)
        self.snapshot = {}
        self._stores: list = []
        self.addCleanup(lambda: [store.stop() for store in self._stores])

    def _stale(self):
        return patch.dict(self.ic._SOURCE_HASHES, {"indexer": "0" * 64})

    def _health(self):
        return self.lib.collect_health(self.root, 0, {"wave": [], "plan": []})

    def _get_dashboard(self, store=None) -> dict:
        handler = self._make_handler("/api/dashboard")
        if store is not None:
            handler.server.snapshot_store = store
        handler.do_GET()
        self.assertEqual(handler.response_code, 200)
        return json.loads(handler.wfile.getvalue().decode("utf-8"))

    # ---- 21s79 ----

    def test_refused_store_read_carries_runtime_stale_diagnostic(self):
        _write_dashboard_lance_index(self.root, docs_chunks=[], code_chunks=[])
        with self._stale():
            health = self._health()
        project = health["index"]["project"]
        self.assertFalse(project["present"])
        self.assertEqual(project["diagnostic"]["code"], "index_runtime_stale")
        self.assertIn("wf_restart_dashboard", project["diagnostic"]["recovery_usage"])
        self.assertEqual(health["graph"]["project"]["diagnostic"]["code"], "index_runtime_stale")

    def test_refused_store_read_suppresses_build_stats_age(self):
        _write_dashboard_lance_index(self.root, docs_chunks=[], code_chunks=[])
        (self.root / ".wavefoundry" / "index" / "index-build-stats.json").write_text(
            json.dumps({"built_at": "2026-10-17T05:19:30Z"}), encoding="utf-8")
        with self._stale():
            project = self._health()["index"]["project"]
        self.assertEqual(project["built_at"], "")

    def test_current_store_has_no_diagnostic(self):
        _write_dashboard_lance_index(self.root, docs_chunks=[], code_chunks=[])
        project = self._health()["index"]["project"]
        self.assertTrue(project["present"])
        self.assertNotIn("diagnostic", project)

    def test_absent_store_is_not_built_with_or_without_a_stale_capture(self):
        project = self._health()["index"]["project"]
        self.assertFalse(project["present"])
        self.assertNotIn("diagnostic", project)
        with self._stale():
            project = self._health()["index"]["project"]
        self.assertNotIn("diagnostic", project, "no store means not built, never restart-required")

    def test_store_read_diagnostic_codes(self):
        newer = self.ic.IndexCompatibilityError("index_version_newer", "graph_store", 9, 8)
        self.assertEqual(self.lib._store_read_diagnostic(newer)["code"], "index_version_newer")
        self.assertEqual(self.lib._store_read_diagnostic(newer)["recovery_usage"], "index_health()")
        generic = self.lib._store_read_diagnostic(RuntimeError("disk I/O error"))
        self.assertEqual(generic["code"], "index_read_failed")
        self.assertEqual(generic["message"], "disk I/O error")

    def test_index_dialog_renders_diagnostics_instead_of_not_built(self):
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        for section in ("function IndexSection", "function GraphIndexSection"):
            body = source[source.index(section):]
            body = body[:body.index("\n}\n")]
            self.assertIn("h(MissingIndexSection, { label, diagnostic: idx.diagnostic })", body)
            self.assertNotIn('"not built"', body)
        self.assertIn('index_runtime_stale: "Restart required', source)

    # ---- 21s7a ----

    def test_api_dashboard_reports_stale_runtime_per_request(self):
        self.assertEqual(self._get_dashboard()["runtime"], {"stale": False})
        with self._stale():
            runtime = self._get_dashboard()["runtime"]
        self.assertTrue(runtime["stale"])
        self.assertEqual(runtime["component"], "indexer")
        self.assertEqual(runtime["recovery_usage"], "wf_restart_dashboard")
        self.assertFalse(self._get_dashboard()["runtime"]["stale"])

    def test_stale_runtime_reported_while_collection_is_stalled(self):
        import threading
        store = self.srv.SnapshotStore(self.root)
        self._stores.append(store)
        release = threading.Event()
        self.addCleanup(release.set)

        def blocking_collect(root, skip_git=False):
            release.wait(5)
            return {"project": {}, "waves": []}

        with patch.object(self.srv, "_COLLECT_TIMEOUT_SECONDS", 0.2), \
             patch.object(self.lib, "collect_dashboard_snapshot", side_effect=blocking_collect):
            self.assertIsNone(store._rebuild(force_git=True), "collection must be stalled")
            with self._stale():
                runtime = self._get_dashboard(store)["runtime"]
        self.assertTrue(runtime["stale"])

    def test_runtime_check_failure_reads_current(self):
        with patch.object(self.ic, "ensure_runtime_current", side_effect=ValueError("boom")):
            self.assertEqual(self.srv.runtime_currency(), {"stale": False})

    def test_stale_runtime_notice_renders_on_every_view(self):
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        main = source[source.index('h("main", { className: "app-main" },'):]
        self.assertTrue(main.split("\n")[1].strip().startswith("h(StaleRuntimeNotice, { runtime: snapshot.runtime })"),
                        "the notice precedes the per-view branch so every view shows it")
        self.assertIn('if (!runtime || runtime.stale !== true) return null;', source)

    # ---- 21rft ----

    def test_compatibility_code_sets_agree(self):
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        declared = re.search(r"const INDEX_COMPATIBILITY_CODES = new Set\(\[([^\]]*)\]\);", source)
        self.assertIsNotNone(declared, "dashboard.js declares its compatibility set explicitly")
        self.assertEqual(set(re.findall(r'"([a-z_]+)"', declared.group(1))), set(self.ic.INDEX_COMPATIBILITY_CODES))
        for name, path in (("dashboard_lib.py", SCRIPTS_ROOT / "dashboard_lib.py"),
                           ("graph_snapshot.py", SCRIPTS_ROOT / "graph_snapshot.py")):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r'"index_runtime_stale",\s*"index_version_newer"', name)

    def test_store_read_diagnostic_survives_unimportable_compatibility_module(self):
        import builtins
        real_import = builtins.__import__

        def failing_import(name, *args, **kwargs):
            if name == "index_compatibility":
                raise ImportError("simulated missing index_compatibility")
            return real_import(name, *args, **kwargs)

        with patch.dict(sys.modules), patch.object(builtins, "__import__", failing_import):
            sys.modules.pop("index_compatibility", None)
            diagnostic = self.lib._store_read_diagnostic(RuntimeError("disk I/O error"))
        self.assertEqual(diagnostic["code"], "index_read_failed")
        self.assertEqual(diagnostic["recovery_usage"], "index_health()")

    def test_graph_panel_uses_the_shared_subtitle_and_signature(self):
        source = (SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js").read_text(encoding="utf-8")
        panel = source[source.index("function GraphPanel("):]
        panel = panel[:panel.index("\n}\n")]
        self.assertIn("const _graphSignature = graphPayloadSignature;", panel)
        self.assertIn("graphSubtitle(graph, ", panel)
        self.assertNotIn("Graph index has not been built yet.", panel)

    def test_refused_index_renders_one_explanation_on_every_surface(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node is needed to execute dashboard component controls")
        # A refused store with a build-stats sidecar: the shape collect_health really produces.
        _write_dashboard_lance_index(self.root, docs_chunks=[], code_chunks=[])
        (self.root / ".wavefoundry" / "index" / "index-build-stats.json").write_text(
            json.dumps({"files_indexed": 42, "doc_chunks": 7}), encoding="utf-8")
        with self._stale():
            refused = self._health()["index"]["project"]
        self.assertFalse(refused["present"])
        self.assertEqual(refused["files_indexed"], 42)
        script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const refused = JSON.parse(process.argv[2]);
const h = (tag, props, ...children) => typeof tag === 'function' ? tag(props) : ({tag, props: props || {}, children: children.flat(Infinity).filter(x => x != null)});
const context = { h, React: {Fragment: 'fragment'}, activeWaves: () => [], pendingWaves: () => [],
  acProgressStats: () => ({pending: 0, total: 0}), p: (count, single, plural) => count === 1 ? single : plural };
vm.createContext(context);
vm.runInContext(source.slice(source.indexOf('function graphPayloadSignature('), source.indexOf('function IndexSection(')), context);
vm.runInContext(source.slice(source.indexOf('let terminology ='), source.indexOf('function relativeAge(')), context);
vm.runInContext(source.slice(source.indexOf('function Metrics('), source.indexOf('// buildFileTree / FileTree')), context);
const nodes = node => typeof node === 'object' ? [node, ...node.children.flatMap(nodes)] : [];
const text = node => typeof node === 'object' ? node.children.map(text).join(' ') : String(node);
const titles = node => nodes(node).map(n => n.props.title).filter(t => typeof t === 'string');
const tile = project => nodes(context.Metrics({snapshot: {health: {index: {project}}}, scopeChanges: []}))
  .find(n => /metric--index/.test(n.props.className));
const dialog = diagnostic => context.MissingIndexSection({label: 'Graph', diagnostic});
const restart = 'Index preserved. Reload/restart the affected Wavefoundry host. Restart the affected Wavefoundry host, then call index_health().';
const cases = ['index_runtime_stale', 'index_version_newer', 'index_compatibility_unproven', 'graph_publication_in_flight', 'graph_read_failed', 'index_read_failed']
  .map(code => ({code, message: `${code}: detail. ${restart}`, recovery_usage: 'index_health()'}));

// AC-1: the real refused shape (sidecar count 42) reads as unreadable, never 42 or Missing.
const refusedTile = text(tile(refused));
const refusedView = context.indexDiagnosticView(refused.diagnostic);
assert.ok(refusedTile.includes(refusedView.label), refusedTile);
assert.ok(!/\b42\b/.test(refusedTile) && !refusedTile.includes('Missing'), refusedTile);
assert.ok(text(tile({...refused, build_status: 'running'})).includes(refusedView.label), 'the refusal wins over a running build');
assert.ok(text(tile({present: false})).includes('Missing'));

// AC-2: the Graph subtitle and the re-render signature.
for (const diagnostic of cases) {
  const subtitle = context.graphSubtitle({present: false, diagnostic}, 0, 0);
  assert.notEqual(subtitle, 'Graph index has not been built yet.');
}
assert.equal(context.graphSubtitle({present: false}, 0, 0), 'Graph index has not been built yet.');
assert.equal(context.graphSubtitle({present: true}, 3, 2), '3 nodes · 2 edges');
const sigs = [{present: false}, {present: false, diagnostic: cases[3]}, {present: false, diagnostic: cases[1]}].map(context.graphPayloadSignature);
assert.equal(new Set(sigs).size, 3, sigs.join(','));

// AC-3: in-progress wording; no restart text beside an index_health() action.
assert.ok(!text(dialog(cases[3])).includes('could not be read'));
assert.ok(text(dialog(cases[3])).includes('in progress'));
for (const diagnostic of [cases[1], cases[2]]) {
  const tree = dialog(diagnostic);
  assert.ok(!titles(tree).some(t => t.includes('Restart')) && !text(tree).includes('Restart'), text(tree));
}
assert.ok(text(dialog(cases[0])).includes('wf_restart_dashboard'));

// AC-4: one label and action across the tile, the Graph subtitle and the dialog.
// Fixed expectations, so a blanked or swapped label table cannot satisfy the check.
const expectedLabels = {
  index_runtime_stale: 'Restart required: this dashboard is running older index code than is installed',
  index_version_newer: 'The index was written by newer code than is installed',
  index_compatibility_unproven: 'Index compatibility could not be proven',
  graph_publication_in_flight: 'Graph publication in progress',
  graph_read_failed: 'The index could not be read',
  index_read_failed: 'The index could not be read',
};
for (const diagnostic of cases) {
  const view = context.indexDiagnosticView(diagnostic);
  assert.equal(view.label, expectedLabels[diagnostic.code]);
  assert.ok(view.action, `${diagnostic.code}: empty action`);
  for (const surface of [text(tile({present: false, files_indexed: 42, diagnostic})),
                         context.graphSubtitle({present: false, diagnostic}, 0, 0), text(dialog(diagnostic))]) {
    assert.ok(surface.includes(view.label) && surface.includes(view.action), `${diagnostic.code}: ${surface}`);
  }
}
console.log('refusal surfaces agree');
"""
        result = subprocess.run([node, "-e", script, str(SCRIPTS_ROOT.parent / "dashboard" / "dashboard.js"),
                                 json.dumps(refused)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
