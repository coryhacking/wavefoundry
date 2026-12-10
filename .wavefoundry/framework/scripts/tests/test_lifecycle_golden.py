"""Golden snapshot of the prepare / review / close response envelopes (wave 1y0h0 / 1y044).

`1y044` extracts the lifecycle checks into ordered gate units with no behavior
change. AC-1's oracle is this file: three fixture repositories are driven
through the three response functions in every mode the change touches, each
envelope is serialized deterministically, and the result is compared
byte-for-byte to the committed fixture ``fixtures/lifecycle-gate-golden.json``.
Regeneration is explicit and happens only under ``WF_UPDATE_LIFECYCLE_GOLDEN=1``.
Replacing a fixture that already exists needs ``WF_OVERWRITE_LIFECYCLE_GOLDEN=1``
beside it, so an ambient variable cannot rewrite drift into a committed fixture
and report success (wave 1yd99).

The capture is taken at the response-function level, not through the registered
handlers, so handler telemetry never enters the golden. Three producers reach a
mutating envelope that ``dry_run`` never touches and are patched here because
their output is not a function of the fixture:

* ``_run_post_write_lint`` — ``_attach_lint_to_response`` calls it on every
  successful mutating envelope, and it spawns ``run_validate_changed`` as a
  real subprocess whose payload varies with git availability and interpreter
  resolution. It returns early on ``dry_run`` and on error envelopes, so the
  patch is load-bearing only on captures that reach a successful envelope.
* ``_auto_populate_memory_for_wave`` — mints record ids from the clock.
* ``_maybe_optimize_index_on_close`` — reports byte counts.

The last two fire only on a close that completes its transition. No fixture
here completes one, so they are belt-and-braces; patching them keeps the golden
deterministic if a later fixture does.
"""
from __future__ import annotations

import copy
import importlib
import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from server_tools_support import _make_repo, load_server
from review_evidence import COUNCIL_ACTOR, requires_intent_fit
import vocabulary_profile

_GOLDEN_NOUNS = {
    "CONTAINER_NAME": "Wave", "CONTAINER_NAME_PLURAL": "Waves",
    "ITEM_NAME": "Spec", "ITEM_NAME_PLURAL": "Specs",
    "CONTAINER_NAME_ARTICLE": "a", "ITEM_NAME_ARTICLE": "a",
}

TESTS_DIR = Path(__file__).resolve().parent
GOLDEN_PATH = TESTS_DIR / "fixtures" / "lifecycle-gate-golden.json"
UPDATE_ENV = "WF_UPDATE_LIFECYCLE_GOLDEN"
OVERWRITE_ENV = "WF_OVERWRITE_LIFECYCLE_GOLDEN"
FIXTURE_SCHEMA = "1"

# Publication of the prepare policy state is guarded on the workflow config
# carrying a `wave_review` block; `_make_repo` writes only the id policy, so a
# fixture that must reach `_publish_prepare_policy_state` declares one here.
_WAVE_REVIEW_CONFIG = {
    "lifecycle_id_policy": {"epoch_utc": "2020-02-02T02:02:00Z", "hour_offset": 0},
    # The exact enablement/mode truth table normalize_wave_review_policy
    # enforces. A block missing either key is INVALID, not absent, and every
    # lifecycle response then short-circuits on review_policy_reprepare_required
    # before reaching any span this change extracts.
    "wave_review": {"enabled": True, "delivery_mode": "targeted"},
    "required_review_lanes": ["code-reviewer"],
}


def _write_config(root: Path, config: dict) -> None:
    (root / "docs" / "workflow-config.json").write_text(
        json.dumps(config, sort_keys=True), encoding="utf-8"
    )


def _change_doc(change_id: str) -> str:
    return (
        f"# {change_id}\n\n"
        "## Rationale\n\nFixture change document.\n\n"
        "## Requirements\n\n1. Fixture requirement.\n\n"
        "## Scope\n\nFixture scope.\n\n"
        "## Acceptance Criteria\n\n- [x] AC-1: fixture criterion.\n\n"
        "## Tasks\n\n- [x] Fixture task.\n\n"
        "## AC Priority\n\n"
        "| AC   | Priority | Rationale |\n"
        "| ---- | -------- | --------- |\n"
        "| AC-1 | required | fixture   |\n\n"
        "## Progress Log\n\n"
        "| Date | Update | Evidence |\n"
        "| ---- | ------ | -------- |\n"
        "| 2026-01-01 | Fixture | this document |\n\n"
        "## Decision Log\n\n"
        "| Date | Decision | Reason | Alternatives |\n"
        "| ---- | -------- | ------ | ------------ |\n"
        "| 2026-01-01 | Fixture | fixture | fixture |\n\n"
        "## Risks\n\n"
        "| Risk | Mitigation |\n"
        "| ---- | ---------- |\n"
        "| Fixture | Fixture |\n"
    )


def _build_one(srv, root: Path, slug: str, *, status: str) -> tuple[Path, str]:
    """Create one declared wave through the real producers.

    `wf_create_wave_response` writes the skeleton a declared wave actually
    needs: the `review-evidence-source` header, exactly one Finding Synthesis
    projection with its markers, the Review Evidence section, and an empty
    sibling ledger. Hand-authoring that shape is what a fixture must not do —
    every field the validator checks would then be a guess.
    """
    created = srv.wf_create_wave_response(root, slug, mode="create")["data"]
    wave_id = created["wave_id"]
    wave_md = root / created["path"]
    change_id = f"{wave_id.split()[0]}z-ref fixture-change"
    (wave_md.parent / f"{change_id}.md").write_text(_change_doc(change_id), encoding="utf-8")
    srv.wf_add_change_response(root, wave_id, change_id, mode="create")
    if status != "planned":
        text = wave_md.read_text(encoding="utf-8")
        wave_md.write_text(
            text.replace("Status: planned", f"Status: {status}", 1), encoding="utf-8"
        )
    return wave_md, wave_id


def _approval_evidence(actor: str, signoff_key: str | None = None) -> dict:
    # Wave 21j63: a council approval carries the intent verdict.
    return {
        "observed": f"{actor} verified the fixture scope",
        "artifact_or_test_id": f"lifecycle-golden-fixture:{actor}",
        **({"intent_fit": "establishes"} if requires_intent_fit(signoff_key) else {}),
    }


_APPROVAL_INTEGRITY = {
    "test_ran_without_unintended_skip": True,
    "public_path_reached": True,
    "boundary_values_realistic": True,
    "assertions_non_vacuous": True,
    "known_bad_detected": True,
    "known_bad_detection_method": "fixture control",
}


def seed_state(srv, root: Path, wave_id: str, approvals: tuple[str, ...]) -> None:
    """Drive the real producers so fixture state is what production writes.

    The receipt comes from a real ``ready`` pass and the approvals from real
    review events, rather than from hand-authored JSONL that can drift from
    the record shapes the readers expect.
    """
    with patch.object(srv, "run_validate", _stub_validate), \
         patch.object(srv, "run_garden", _stub_garden), \
         patch.object(srv, "_run_post_write_lint", lambda *a, **k: {"mode": "stubbed"}):
        srv.wf_prepare_wave_response(root, wave_id, mode="ready")
        if approvals:
            # A wave carrying approvals must also carry the run record for that
            # phase; without it the readers reject the marked wave and every
            # response short-circuits before the spans under extraction.
            srv.wf_review_event_response(
                root,
                wave_id,
                "run",
                COUNCIL_ACTOR,
                "lifecycle-golden-readiness-run",
                mode="create",
                run_kind="readiness",
                fresh_context=True,
                independent=True,
                evidence=_approval_evidence(COUNCIL_ACTOR),
                integrity_checks=dict(_APPROVAL_INTEGRITY),
            )
        for signoff_key in approvals:
            actor = COUNCIL_ACTOR if signoff_key.startswith(("wave-council", "council-")) else signoff_key
            srv.wf_review_event_response(
                root,
                wave_id,
                "approval",
                actor,
                f"lifecycle-golden-{signoff_key}",
                mode="create",
                signoff_key=signoff_key,
                approval_phase="readiness",
                fresh_context=True,
                independent=True,
                evidence=_approval_evidence(actor, signoff_key),
                integrity_checks=dict(_APPROVAL_INTEGRITY),
            )


def _stub_validate(root, *args, **kwargs):
    return {"passed": True, "errors": [], "warnings": [], "output": "docs-lint: ok\n"}


def _stub_garden(root, *args, **kwargs):
    # Mirrors run_garden's real summary contract: a passing run that updated
    # nothing. Keeping the producer's field names means a change to that
    # contract shows up here rather than being masked by a convenient stub.
    return {
        "passed": True,
        "files_updated": 0,
        "updated": [],
        "output": "docs-gardener: ok\n",
    }


def _scrub(node, root: Path):
    """Replace absolute fixture paths so the golden is machine-independent."""
    if isinstance(node, dict):
        return {key: _scrub(value, root) for key, value in sorted(node.items())}
    if isinstance(node, list):
        return [_scrub(item, root) for item in node]
    if isinstance(node, str):
        return node.replace(str(root), "<repo>")
    return node


def build_fixtures(base: Path, srv) -> dict[str, tuple[Path, str]]:
    """The three fixture repositories AC-1 names, at three different depths.

    Each is a real declared wave built by the create/admit producers, then
    seeded by real prepare and review events, so the golden exercises the
    spans this change extracts rather than three copies of one early return:

    * ``planned_with_verdict`` holds the council signoff, so prepare carries
      past the activation cluster into the readiness check.
    * ``active_typed_approvals`` additionally holds its required lane. That
      extra lane separates it from ``planned_with_verdict`` at prepare only.
    * ``missing_lane`` records nothing and blocks at activation, which sits
      after publication, so its mutating capture still reaches all three
      writes.

    What the captures actually show, re-derived from the committed golden with
    each fixture's own wave identifier normalized away (wave 1yd99). The review
    capture is identical across all three. ``active_typed_approvals`` and
    ``planned_with_verdict`` are identical at both close captures and are
    separated only at prepare; ``missing_lane`` is separated at close as well.
    Raw, no two fixtures are byte-identical anywhere, because the identifier
    differs. An earlier version of this docstring claimed the extra lane makes
    review and close reach the shared delivery evaluation, which the captures do
    not show.
    """
    # Freeze producer inputs, not response IDs: receipts digest those IDs too.
    # Reset the producer's process-local allocation floor for each independent
    # fixture batch, then restore it so this suite cannot affect other tests.
    clock = datetime(2026, 9, 18, 16, 40, tzinfo=timezone.utc)
    ids = srv._lifecycle_module()
    # Coverage reports the local account attached to each seeded approval.
    # Supply fixture provenance at the producer so the full response stays portable.
    from operator_identity import LOCAL_USER_SOURCE
    fixture_identity = {"name": "fixtureuser", "source": LOCAL_USER_SOURCE}
    with patch.object(srv, "resolve_local_user", return_value=(fixture_identity, "")), \
         patch.object(ids, "current_utc_time", return_value=clock), \
         patch.object(ids, "_last_assigned_prefix", None), \
         patch.object(ids, "_last_assigned_policy", None):
        fixtures: dict[str, tuple[Path, str]] = {}

        planned = _make_repo(base / "planned_with_verdict")
        _write_config(planned, _WAVE_REVIEW_CONFIG)
        _, planned_id = _build_one(srv, planned, "fixture-planned", status="planned")
        seed_state(srv, planned, planned_id, ("wave-council-readiness",))
        fixtures["planned_with_verdict"] = (planned, planned_id)

        active = _make_repo(base / "active_typed_approvals")
        _write_config(active, _WAVE_REVIEW_CONFIG)
        _, active_id = _build_one(srv, active, "fixture-active", status="active")
        seed_state(srv, active, active_id, ("wave-council-readiness", "code-reviewer"))
        fixtures["active_typed_approvals"] = (active, active_id)

        missing = _make_repo(base / "missing_lane")
        _write_config(missing, _WAVE_REVIEW_CONFIG)
        _, missing_id = _build_one(srv, missing, "fixture-missing-lane", status="planned")
        seed_state(srv, missing, missing_id, ())
        fixtures["missing_lane"] = (missing, missing_id)

        return fixtures


def capture(srv, root: Path, wave_id: str) -> dict:
    """Every envelope `1y044` touches, on one fixture repository.

    Each mutating capture runs on a fresh copy, so an earlier write never
    changes a later capture's input.
    """
    captures: dict[str, object] = {}

    def _run(label, fn, mode_kwargs):
        # Response labels contain colons; Windows directory names cannot.
        directory_label = label.replace(":", "-")
        work = root.parent / f"{root.name}__{directory_label}"
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(root, work)
        with patch.object(srv, "run_validate", _stub_validate), \
             patch.object(srv, "run_garden", _stub_garden), \
             patch.object(srv, "_run_post_write_lint", lambda *a, **k: {"mode": "stubbed"}), \
             patch.object(srv, "_auto_populate_memory_for_wave", lambda *a, **k: None), \
             patch.object(srv, "_maybe_optimize_index_on_close", lambda *a, **k: None):
            response = fn(work, wave_id, **mode_kwargs)
        captures[label] = _scrub(response, work)

    _run("prepare:dry_run", srv.wf_prepare_wave_response, {"mode": "dry_run"})
    _run("prepare:ready", srv.wf_prepare_wave_response, {"mode": "ready"})
    _run("prepare:create", srv.wf_prepare_wave_response, {"mode": "create"})
    _run("review:implementation", srv.wf_review_wave_response, {"phase": "implementation"})
    _run("close:dry_run", srv.wf_close_wave_response, {"mode": "dry_run"})
    _run("close:create", srv.wf_close_wave_response, {"mode": "create"})
    return captures


def render(document) -> bytes:
    text = json.dumps(document, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    return text.replace("\r\n", "\n").encode("utf-8")


def check_golden(document: dict, fixture_path: Path, environ=None) -> list[str]:
    env = os.environ if environ is None else environ
    rendered = render(document)
    if env.get(UPDATE_ENV) == "1":
        # Wave 1yd99: regenerating over an existing committed fixture rewrites
        # drift into it and reports success, so an ambient variable exported in a
        # shell or CI job silently disarms this oracle.  The refusal keys on
        # fixture existence, so generating a fixture that does not yet exist is
        # unaffected and the landed known-bad below stays green.
        if fixture_path.exists() and env.get(OVERWRITE_ENV) != "1":
            return [
                f"lifecycle golden refused to overwrite {fixture_path}: "
                f"set {OVERWRITE_ENV}=1 beside {UPDATE_ENV}=1 to replace a committed fixture"
            ]
        fixture_path.parent.mkdir(parents=True, exist_ok=True)
        fixture_path.write_bytes(rendered)
        return []
    if not fixture_path.exists():
        return [
            f"lifecycle golden missing: {fixture_path} "
            f"(run with {UPDATE_ENV}=1 to generate it)"
        ]
    on_disk = fixture_path.read_bytes()
    if on_disk == rendered:
        return []
    try:
        expected = json.loads(on_disk.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"lifecycle golden unreadable: {fixture_path}: {exc}"]
    lines: list[str] = []
    _diff(expected, json.loads(rendered.decode("utf-8")), "", lines)
    return lines or [f"lifecycle golden differs byte-wise at {fixture_path}"]


def _diff(expected, actual, path: str, lines: list[str]) -> None:
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(set(expected) | set(actual)):
            child = f"{path}/{key}" if path else key
            if key not in actual:
                lines.append(f"removed {child}")
            elif key not in expected:
                lines.append(f"added {child}")
            else:
                _diff(expected[key], actual[key], child, lines)
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            lines.append(f"length {path}: {len(expected)} -> {len(actual)}")
        for index, (exp, act) in enumerate(zip(expected, actual)):
            _diff(exp, act, f"{path}[{index}]", lines)
        # Name the elements the zip above cannot reach, so a diff always says
        # WHAT was added or removed rather than only that a count moved.
        for index in range(len(actual), len(expected)):
            lines.append(f"removed {path}[{index}]: {expected[index]!r}")
        for index in range(len(expected), len(actual)):
            lines.append(f"added {path}[{index}]: {actual[index]!r}")
    elif expected != actual:
        lines.append(f"changed {path}: {expected!r} -> {actual!r}")


class LifecycleGoldenTests(unittest.TestCase):
    """AC-1: the envelopes are unchanged by the extraction."""

    @classmethod
    def setUpClass(cls):
        cls.srv = load_server()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def surface(self) -> dict:
        with patch.multiple(importlib.import_module("vocabulary_profile"), **_GOLDEN_NOUNS):
            fixtures = build_fixtures(self.base, self.srv)
            document = {"fixture_schema": FIXTURE_SCHEMA, "fixtures": {}}
            for name, (root, wave_id) in sorted(fixtures.items()):
                document["fixtures"][name] = capture(self.srv, root, wave_id)
        return document

    def test_golden_ignores_ambient_display_nouns(self):
        with patch.multiple(importlib.import_module("vocabulary_profile"), CONTAINER_NAME="Set", ITEM_NAME="Unit",
                            CONTAINER_NAME_PLURAL="Sets", ITEM_NAME_PLURAL="Units"):
            self.assertEqual(check_golden(self.surface(), GOLDEN_PATH, environ={}), [])

    def test_lifecycle_envelopes_match_the_committed_golden(self):
        # 1yd98 AC-8: an empty environment mapping, not the ambient one.  The
        # helper rewrites the fixture and returns clean whenever the regeneration
        # variable is set, so with the ambient mapping this comparison can satisfy
        # itself and, worse, bake drift into the committed fixture.  This is the
        # only call in the suite that compares against the committed golden, so
        # repointing it here removes the ambient path entirely.
        lines = check_golden(self.surface(), GOLDEN_PATH, environ={})
        self.assertEqual(lines, [], "lifecycle envelopes drifted:\n" + "\n".join(lines))

    def test_regeneration_refuses_to_overwrite_a_committed_fixture(self):
        """1yd99 AC-2: the ambient variable alone cannot rewrite a fixture that exists.

        Proven in a temp fixture so the committed file is never touched.
        """
        import tempfile

        document = {"probe": "one"}
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "golden.json"
            # Generating a fixture that does not yet exist is unchanged.
            self.assertEqual(check_golden(document, fixture, environ={UPDATE_ENV: "1"}), [])
            self.assertTrue(fixture.exists())
            original = fixture.read_bytes()
            # Regenerating over it is refused, and the fixture is left alone.
            drifted = {"probe": "two"}
            lines = check_golden(drifted, fixture, environ={UPDATE_ENV: "1"})
            self.assertTrue(lines)
            self.assertIn("refused to overwrite", lines[0])
            self.assertEqual(fixture.read_bytes(), original)
            # The second explicit flag permits it.
            self.assertEqual(
                check_golden(drifted, fixture, environ={UPDATE_ENV: "1", OVERWRITE_ENV: "1"}), [])
            self.assertNotEqual(fixture.read_bytes(), original)

    def test_only_declared_observability_additions_since_extraction_golden(self):
        before = json.loads(GOLDEN_PATH.with_name("lifecycle-gate-pre-configured-golden.json").read_text())
        after = json.loads(GOLDEN_PATH.read_text())
        # 21luf adds only the exact advisory workspace object at these twelve
        # sites. Fixture copies deliberately retain an owner from their old
        # repository identity, so reads preserve the unproven directory.
        work_routes = {"prepare:create", "prepare:dry_run", "prepare:ready", "review:implementation"}
        work_additions = []
        for name, responses in after["fixtures"].items():
            for route, response in responses.items():
                data = response.get("data", {})
                if route in work_routes:
                    old_data = before["fixtures"][name][route]["data"]
                    self.assertNotIn("work_area", old_data)
                    self.assertEqual(data.pop("work_area"), {
                        "path": ".wavefoundry/work/" + old_data["wave_id"].split(" ", 1)[0],
                        "available": False,
                        "notice": "work_ownership_unproven; work preserved",
                    }, f"{name} {route}")
                    work_additions.append((name, route))
                else:
                    self.assertNotIn("work_area", data, f"{name} {route}")
        self.assertEqual(len(work_additions), 12)
        self.assertEqual({name for name, _ in work_additions}, set(before["fixtures"]))
        # Readiness-convergence adds Prepare-only observation; preserve every
        # preexisting field, outcome and diagnostic from the extraction oracle.
        for responses in after['fixtures'].values():
            for route, response in responses.items():
                if route.startswith('prepare:'):
                    self.assertIn('readiness_receipts', response['data'])
                    response['data'].pop('readiness_receipts')
                    response['diagnostics'] = [
                        diagnostic for diagnostic in response['diagnostics']
                        if diagnostic.get('code') not in {
                            'readiness_receipt_publications_high',
                            'readiness_lane_approvals_missing',
                        }
                    ]
        # Wave 1zime (1ziml AC-7): hint fields, three messages, the council
        # brief text, one advisory and one data field changed; nothing else.
        # Each delta is reverted onto the old value so the walk below still
        # proves every status, code and advisory flag unchanged.
        # Wave 1zls7 (1zlu0 Requirement 7): the `open_changes_remaining`
        # message names each open change id with its status; that message is
        # the one declared delta for this code, reverted the same way.
        hint_message_codes = {"missing_wave_council_signoff", "missing_required_lane",
                              "readiness_lane_approvals_missing", "open_changes_remaining"}
        for name, responses in after['fixtures'].items():
            for route, response in responses.items():
                old_response = before['fixtures'][name][route]
                # Wave 207lx adds typed authority facts only to specialist
                # lane rows. These fixtures have no findings or delivery
                # approvals: their absent delivery state is pinned explicitly.
                for row in response.get('data', {}).get('lane_results', []):
                    if 'approval_state' not in row:
                        continue
                    self.assertEqual(route, 'review:implementation')
                    self.assertEqual(row['lane'], 'code-reviewer')
                    self.assertEqual(row['signoff_key'], row['lane'])
                    self.assertEqual(row['approval_phase'], 'delivery')
                    self.assertEqual(row['approval_state'], 'absent')
                    self.assertFalse(row['approval_recorded'])
                    self.assertFalse(row['approval_current'])
                    self.assertFalse(row['recorded_signoff'])
                    self.assertEqual(row['state'], 'pending')
                    self.assertEqual(row['expected_actor'], row['lane'])
                    self.assertEqual(row['blocking_finding_ids'], [])
                    self.assertEqual(row['unresolved_required_lanes'], [])
                    self.assertFalse(row['has_unresolved_blocking_findings'])
                    self.assertEqual(row['why'], 'no current executed approval')
                    self.assertEqual(row['next_action'], 'record approval evidence for code-reviewer')
                    for key in ('signoff_key', 'approval_phase', 'approval_state',
                                'approval_recorded', 'approval_current', 'state',
                                'expected_actor', 'blocking_finding_ids',
                                'unresolved_required_lanes', 'has_unresolved_blocking_findings',
                                'why', 'next_action'):
                        row.pop(key)
                if route.startswith('prepare:'):
                    # All nine Prepare captures begin with the first receipt already published.
                    data = response["data"]
                    self.assertEqual(data.pop("readiness_coverage_stage"), "published", (name, route))
                    self.assertEqual(data.pop("pending_readiness_lanes"),
                                     [] if name == "active_typed_approvals" else ["code-reviewer"])
                    policy = data["review_policy"]
                    coverage = policy.pop("readiness_coverage")
                    rows = coverage.pop("obligations")
                    self.assertEqual(coverage, {"current_receipt_id": policy["receipt"]["receipt_id"],
                                                "prior_receipt_id": None, "removed_lanes": []})
                    self.assertEqual([row["signoff_key"] for row in rows],
                                     ["code-reviewer", "council-readiness"])
                    for row in rows:
                        key = row["signoff_key"]
                        approved = (name == "active_typed_approvals" or
                                    (name == "planned_with_verdict" and key == "council-readiness"))
                        self.assertEqual(row, {
                            "signoff_key": key, "approval_phase": "readiness",
                            "expected_actor": "council-chair" if key == "council-readiness" else key,
                            "approval_current": approved, "approval_recorded": approved,
                            "approval_state": "approved" if approved else "absent",
                            "state": "approved" if approved else "pending",
                            "blocking_finding_ids": [], "unresolved_required_lanes": [],
                            "has_unresolved_blocking_findings": False,
                            "next_action": "none" if approved else f"record approval evidence for {key}",
                            "why": (f"{'council-chair' if key == 'council-readiness' else key} "
                                    "approved readiness after every affected repair "
                                    "(local account: fixtureuser)" if approved else "no current executed approval"),
                        }, (name, route))
                    instructions = data["council_brief"]["instructions"]
                    self.assertLess(instructions.index("wf_prepare_wave(mode='ready')"),
                                    instructions.index("wf_review_event(event='approval'"))
                    # Wave 1zlu1 (1zlu4): Prepare reports the delivery roster.
                    # These fixtures declare no phase lanes, so it equals the
                    # readiness roster and nothing applies at delivery only.
                    self.assertEqual(response['data'].pop('delivery_only_lanes', []), [])
                    policy = response['data'].get('review_policy')
                    if isinstance(policy, dict):
                        self.assertEqual(policy.pop('delivery_lanes'), policy['required_lanes'])
                        self.assertEqual(policy.pop('delivery_only_lanes'), [])
                        # The section parser changed in 23tcx (v8), and the
                        # cross-platform declaration arrived in 24jwg (v9). Only
                        # evaluator version and derived identity differ for these
                        # comment-free plans without OS names.
                        previous = old_response["data"]["review_policy"]
                        receipt = policy["receipt"]
                        self.assertEqual(previous["receipt"]["evaluator_version"], 7)
                        self.assertEqual(receipt["evaluator_version"], 9)
                        self.assertEqual(policy["policy_input_digest"], receipt["policy_input_digest"])
                        for field in ("policy_input_digest", "receipt_id"):
                            self.assertNotEqual(receipt[field], previous["receipt"][field])
                            receipt[field] = previous["receipt"][field]
                        receipt["evaluator_version"] = previous["receipt"]["evaluator_version"]
                        policy["policy_input_digest"] = previous["policy_input_digest"]
                    response['diagnostics'] = [
                        diagnostic for diagnostic in response['diagnostics']
                        if diagnostic.get('code') != 'wave_objective_unpopulated'
                    ]
                for key in ('usage', 'next_tools'):
                    if key in old_response:
                        response[key] = old_response[key]
                brief = (response.get('data') or {}).get('council_brief')
                old_brief = (old_response.get('data') or {}).get('council_brief')
                if isinstance(brief, dict) and isinstance(old_brief, dict):
                    for key in ('instructions', 'verdict_format'):
                        brief[key] = old_brief[key]
                # Wave 21j63 (21kk5): the guided schema gains one council
                # entry naming the intent verdict; it is the declared addition.
                schema = ((response.get('data') or {}).get('review_actions') or {}).get(
                    'caller_input_schema')
                if isinstance(schema, dict):
                    council = schema['evidence'].pop('council_approval')
                    self.assertIn('intent_fit', council['required_fields'])
                    # Wave 23n00: only the known-bad check gains the scoped
                    # specialist-readiness null option and rationale guidance.
                    checks = schema['integrity_checks']
                    self.assertEqual(checks['known_bad_detected']['null_allowed_for'],
                                     ['operator-signoff', 'specialist-readiness-with-scope-rationale'])
                    checks['known_bad_detected']['null_allowed_for'] = ['operator-signoff']
                    self.assertEqual(checks['known_bad_detection_method'].pop('meaning'),
                                     'Detection method, or inspected-scope rationale for an unaffected specialist readiness lane')
                if route.startswith('close:'):
                    # Wave 1zoju (1zodx): close gains the blocking
                    # `change_status_drift` gate; these fixtures'
                    # specs carry no header status, so every close
                    # capture reports it. It is the one declared addition.
                    response['diagnostics'] = [
                        diagnostic for diagnostic in response['diagnostics']
                        if diagnostic.get('code') != 'change_status_drift'
                    ]
                old_diagnostics = old_response.get('diagnostics') or []
                new_diagnostics = response.get('diagnostics') or []
                self.assertEqual([d.get('code') for d in new_diagnostics],
                                 [d.get('code') for d in old_diagnostics], f"{name} {route}")
                for new_diag, old_diag in zip(new_diagnostics, old_diagnostics):
                    for key in ('recovery_tools', 'recovery_usage'):
                        new_diag.pop(key, None)
                        if key in old_diag:
                            new_diag[key] = old_diag[key]
                    if new_diag.get('code') in hint_message_codes:
                        new_diag['message'] = old_diag['message']
        additions = []
        completion_paths = {
            f"$.fixtures.{name}.{route}.data"
            for name in ("active_typed_approvals", "missing_lane", "planned_with_verdict")
            for route in ("close:create", "close:dry_run")
        }
        completion_additions = set()
        # Wave 22u26 (22r95): the guided schema names promotion_trigger for finding evidence.
        trigger_paths = {
            f"$.fixtures.{name}.review:implementation.data.review_actions.caller_input_schema.evidence.finding"
            for name in ("active_typed_approvals", "missing_lane", "planned_with_verdict")
        }
        trigger_additions = set()
        # Change 242k4: the guided schema names the optional execution status for
        # finding evidence, in its own key beside `conditional_fields`.
        status_additions = set()
        def strip(old, new, path="$"):
            if isinstance(old, dict) and isinstance(new, dict):
                for key in set(new) - set(old):
                    if key == "operator_waiver":
                        self.assertTrue(path.endswith(".caller_input_schema.action_required_inputs"), path)
                        self.assertEqual(new[key], ["context_id", "evidence"], path)
                        continue
                    if key == "conditional_fields":
                        self.assertIn(path, trigger_paths)
                        self.assertEqual(new[key], {"promotion_trigger": {
                            "kind": "non-empty string",
                            "required_when": {"rejection_basis": [
                                "disproportionate_repair", "insufficient_evidence", "unsupported_reachability"]},
                            "refused_otherwise": True,
                            "meaning": "what evidence would reopen an accepted finding",
                        },
                            "waiver": {
                            "kind": "object",
                            "fields": ["waiver_id", "waiver_scope", "waiver_reason", "waiver_risk"],
                            "required_when": {
                                "actor": "operator", "run_kind": "reverification", "head_state": "unresolved",
                                "head_any_of": [{"blocking": True}, {"disposition": "security_unsettled"}],
                            },
                            "expected_head_id": "required for ordinary blocking findings",
                            "verify_at_delivery": "optional boolean for ordinary readiness findings",
                            "deferred_to": (
                                "required non-empty wave or spec id when the operator defers "
                                "owed delivery verification; refused otherwise"
                            ),
                            "refused_otherwise": True,
                            "meaning": ("the operator accepts the named finding's scoped risk; "
                                        "record it only on the operator's explicit instruction in the "
                                        "current request"),
                        }}, path)
                        trigger_additions.add(path)
                        continue
                    if key == "optional_fields":
                        self.assertIn(path, trigger_paths)
                        self.assertEqual(sorted(new[key]), ["execution_status"], path)
                        field = new[key]["execution_status"]
                        self.assertEqual(field["allowed_values"], [
                            "executed", "inferred", "unverified", "not_applicable"], path)
                        self.assertEqual(
                            (field["kind"], field["required"], field["default"]),
                            ("enum", False, "executed"), path)
                        self.assertEqual(sorted(field["meanings"]), sorted(field["allowed_values"]), path)
                        status_additions.add(path)
                        continue
                    if key == "scanner_completion":
                        self.assertIn(path, completion_paths)
                        self.assertEqual(new[key], {
                            "complete": True,
                            "completion_scope": "requested scan and recorded outstanding failures",
                            "incomplete": [], "incomplete_files": 0,
                            "incomplete_omitted": 0, "policy_excluded_files": 0,
                        }, path)
                        completion_additions.add(path)
                        continue
                    self.assertEqual(key, "configured_gates", path)
                    self.assertEqual(new[key], [], path)
                    additions.append(path)
                return {key: strip(old[key], new[key], path + "." + key) for key in old}
            if isinstance(old, list) and isinstance(new, list):
                self.assertEqual(len(old), len(new), path)
                return [strip(a, b, path + f"[{i}]") for i, (a, b) in enumerate(zip(old, new))]
            self.assertEqual(old, new, path)
            return new
        self.assertEqual(strip(before, after), before)
        self.assertTrue(additions)
        self.assertEqual(completion_additions, completion_paths)
        self.assertEqual(trigger_additions, trigger_paths)
        self.assertEqual(status_additions, trigger_paths)

    def test_capture_ignores_ambient_clock_and_prior_id_allocation(self):
        ids = self.srv._lifecycle_module()
        for year in (2027, 2031):
            with self.subTest(year=year), tempfile.TemporaryDirectory() as tmp, \
                 patch.object(ids, "current_utc_time", return_value=datetime(year, 1, 1, tzinfo=timezone.utc)), \
                 patch.object(ids, "_last_assigned_prefix", "zzzzz"), \
                 patch.object(ids, "_last_assigned_policy", (datetime(2020, 2, 2, 2, 2, tzinfo=timezone.utc), 0, 0, "v1")):
                fixtures = build_fixtures(Path(tmp), self.srv)
                actual = {name: wave_id for name, (_, wave_id) in fixtures.items()}
                self.assertEqual(actual, {
                    "planned_with_verdict": "0exxk fixture-planned",
                    "active_typed_approvals": "0exxl fixture-active",
                    "missing_lane": "0exxm fixture-missing-lane",
                })
                self.assertEqual(ids._last_assigned_prefix, "zzzzz")

    def test_a_changed_diagnostic_is_detected(self):
        # Known-bad: the golden must redden on any envelope change, which is
        # what makes AC-1 a real oracle rather than a recorded observation.
        base = self.surface()
        mutated = copy.deepcopy(base)
        fixture = mutated["fixtures"]["missing_lane"]["prepare:dry_run"]
        fixture.setdefault("diagnostics", [])
        fixture["diagnostics"] = list(fixture.get("diagnostics") or []) + [
            {"code": "__mutant__", "message": "injected"}
        ]
        temp_golden = self.base / "regen" / "golden.json"
        with patch.dict(os.environ, {UPDATE_ENV: "1"}, clear=False):
            self.assertEqual(check_golden(base, temp_golden), [])
        lines = check_golden(mutated, temp_golden, environ={})
        self.assertTrue(lines, "a changed diagnostic was not detected")
        self.assertTrue(
            any("__mutant__" in line for line in lines),
            f"diff does not name the injected diagnostic: {lines}",
        )


if __name__ == "__main__":
    unittest.main()
