from __future__ import annotations

import copy
import hashlib
import json
import multiprocessing
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_ROOT))

import review_evidence as subject  # noqa: E402
import review_policy  # noqa: E402
from wave_lint_lib.wave_validators import check_wave_docs  # noqa: E402
import record_paths  # noqa: E402
import vocabulary_profile  # noqa: E402
from record_layout_support import default_profile_only, write_waves_readme  # noqa: E402

# The record filename the loaded vocabulary profile writes and reads.
RECORD = vocabulary_profile.RECORD_FILENAME


def waves_dir(root: Path | str) -> Path:
    """The configured live waves root under ``root``."""
    return Path(root).joinpath(*record_paths.WAVES_ROOT.split("/"))


def integrity_checks(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "test_ran_without_unintended_skip": True,
        "public_path_reached": True,
        "boundary_values_realistic": True,
        "assertions_non_vacuous": True,
        "known_bad_detected": True,
        "known_bad_detection_method": "known-bad mutation was detected",
    }
    values.update(overrides)
    return values


def review_run(
    run_id: str = "run-0",
    *,
    kind: str = "initial_delivery",
    cycle: int = 0,
    candidates: list[str] | None = None,
    **extra: object,
) -> dict[str, object]:
    return {
        "record_type": "review_run",
        "review_run_id": run_id,
        "run_kind": kind,
        "cycle": cycle,
        "candidate_finding_ids": ["finding-1"] if candidates is None else candidates,
        "source_record_ids": [f"source-{run_id}"],
        "dedup_evidence_id": f"dedup-{run_id}",
        **extra,
    }


def synthesis(
    record_id: str = "synthesis-0",
    *,
    run_id: str = "run-0",
    finding_id: str = "finding-1",
    cycle: int = 0,
    **overrides: object,
) -> dict[str, object]:
    row: dict[str, object] = {
        "record_type": "finding_synthesis",
        "record_id": record_id,
        "review_run_id": run_id,
        "cycle": cycle,
        "finding_id": finding_id,
        "validation_status": "real",
        "scope_relation": "admitted",
        "introduced_or_worsened_by_wave": False,
        "contract_relevance": "important_ac",
        "supported_reachability": False,
        "attacker_reachability": False,
        "authority_domain": "none",
        "authority_delta": "none",
        "observable_impact": "low",
        "containment": "preventive",
        "fix_risk": "comparable",
        "optional_value": "positive",
        "repair_scope_bounded": True,
        "repair_safety": "safe",
        "benefit_vs_fix_risk": "greater",
        "rejection_basis": "none",
        "disposition": "maybe_later",
        "blocking": False,
        "source_lanes": ["code-reviewer"],
        "blocking_required_lanes": [],
        "approval_recheck_lanes": ["code-reviewer"],
        "contract_or_required_ac_semantics_changed": False,
        "trust_boundary_changed": False,
        "architecture_or_ownership_changed": False,
        "cross_component_protocol_or_state_changed": False,
        "failure_or_readiness_semantics_changed": False,
        "review_depth": "focused",
        "repair_execution_state": "pending",
        "evidence_record_id": f"evidence-{record_id}",
        "decision_authority": "moderator",
        "disposition_rationale": "bounded optional value is worth completing now",
    }
    row.update(overrides)
    return row


def executable_evidence(
    evidence_id: str,
    claim_id: str,
    *,
    claim_kind: str = "finding",
    phase: str = "delivery",
    execution_status: str = "executed",
    actor: str = "qa-reviewer",
    fresh_context: bool = True,
    independent: bool = True,
    **overrides: object,
) -> dict[str, object]:
    row: dict[str, object] = {
        "record_type": "executable_evidence",
        "evidence_record_id": evidence_id,
        "claim_id": claim_id,
        "claim_kind": claim_kind,
        "required_for_approval": False,
        "phase": phase,
        "proposition": f"{claim_id} is reproduced through the named path",
        "counterexample_or_failure_condition": "the public result differs from the contract",
        "execution_status": execution_status,
        "public_path": "test public path",
        "command_or_fixture": "ReviewEvidenceStateMachineTests",
        "expected": "contract result",
        "observed": "contract result observed",
        "artifact_or_test_id": f"test:{evidence_id}",
        "adjacent_controls": ["stable control"],
        "test_ran_without_unintended_skip": True,
        "public_path_reached": True,
        "boundary_values_realistic": True,
        "assertions_non_vacuous": True,
        "known_bad_detected": True,
        "known_bad_detection_method": "focused injected old behavior",
        "limitations": "temporary local fixture only",
        "safety_and_authorization": "local disposable fixture; no external effects",
        "probe_class": "local_safe",
        "authorization_status": "not_required",
        "safe_boundary": False,
        "unexecuted_remainder_prohibited": False,
        "universal_claim": False,
        "verification_context": {
            "actor": actor,
            "context_id": f"context-{evidence_id}",
            "fresh_context": fresh_context,
            "independent": independent,
        },
    }
    row.update(overrides)
    return row


def derive(row: dict[str, object]) -> dict[str, object]:
    row["disposition"] = subject.derive_disposition(row)
    row["blocking"] = subject.derive_blocking(row)
    row["review_depth"] = subject.derive_review_depth(row)
    return row


def closed_census(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "claim": "all registered writers are enumerated",
        "boundary": "temporary repository production paths",
        "inclusion_policy": "production included; tests and generated files excluded",
        "tools_and_queries": ["AST writer census"],
        "enumerated_sites": ["writer_a", "writer_b"],
        "total_count": 2,
        "registration_checks": ["public registration table checked"],
        "exclusions": ["tests: outside production claim"],
        "result_truncated": False,
        "index_freshness": "current",
        "tool_errors": [],
        "residual_uncertainty": "none",
        "residual_uncertainty_status": "none",
        "universe_closed": True,
    }
    row.update(overrides)
    return row


def validate_records(
    records: list[dict[str, object]], *, closure: bool = False
) -> subject.ReviewEvidenceValidation:
    """Validate canonical records directly (the inline wave.md container was
    deleted in wave 1to78; events.jsonl is the only physical container)."""
    errors = subject.validate_review_evidence_records(records, closure=closure)
    return subject.ReviewEvidenceValidation(
        subject.PROTOCOL_VERSION, tuple(records), tuple(errors)
    )


def wave_records(records: list[dict[str, object]]) -> list[dict[str, object]]:
    """Expand shorthand rows with the implied dedup/finding evidence rows."""
    existing_evidence = {
        str(record.get("evidence_record_id"))
        for record in records
        if record.get("record_type") == "executable_evidence"
    }
    expanded: list[dict[str, object]] = []
    for record in records:
        if record.get("record_type") == "review_run":
            evidence_id = str(record.get("dedup_evidence_id"))
            if evidence_id not in existing_evidence:
                expanded.append(executable_evidence(evidence_id, evidence_id, claim_kind="dedup"))
                existing_evidence.add(evidence_id)
        elif record.get("record_type") == "finding_synthesis":
            evidence_id = str(record.get("evidence_record_id"))
            if evidence_id not in existing_evidence:
                expanded.append(executable_evidence(evidence_id, str(record.get("finding_id"))))
                existing_evidence.add(evidence_id)
        expanded.append(record)
    return expanded


def _publication_lock_worker(
    root: str,
    barrier: object,
    outcomes: object,
) -> None:
    # Hold the publication lock briefly; overlapping holders would both be
    # inside the critical section at once, which the shared counter detects.
    barrier.wait()
    marker = Path(root) / "critical-section.marker"
    with subject.project_state_publication_lock(Path(root)):
        if marker.exists():
            outcomes.put("overlap")
            return
        marker.write_text("held", encoding="utf-8")
        time.sleep(0.2)
        marker.unlink()
    outcomes.put("clean")


def _publication_lock_holder(root: str, ready: object, release: object) -> None:
    with subject.project_state_publication_lock(Path(root)):
        ready.set()
        release.wait(10)


class WorkerPublicationRefusalTests(unittest.TestCase):
    def test_worker_refusals_use_publication_error_before_any_lock_or_write(self):
        import test_worker_guard

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            markers = ["malformed", json.dumps([{"root": str(root), "record_dirs": ["records"]}])]
            for marker in markers:
                with self.subTest(marker=marker), \
                        patch.dict(os.environ, {test_worker_guard.MARKER: marker}), \
                        patch.object(subject, "_WRITE_THREAD_LOCK") as lock:
                    with self.assertRaises(subject.ProjectPublicationUnavailable) as raised:
                        with subject.project_state_publication_lock(root):
                            self.fail("refused publication entered its write body")
                    lock.acquire.assert_not_called()
                    self.assertEqual(list(root.iterdir()), [])
                    self.assertIn("test-worker protection refused publication", raised.exception.detail)
                    self.assertNotIn(str(root), raised.exception.detail)
                    self.assertNotIn(str(root), str(raised.exception))
                    self.assertEqual(str(raised.exception), "test-worker protection refused publication")
                    formatted = "".join(traceback.format_exception(raised.exception))
                    self.assertNotIn(str(root), formatted)
                    self.assertNotIn("direct cause", formatted)
                    self.assertTrue(raised.exception.__suppress_context__)


    def test_read_only_preview_refuses_before_lock_or_directory_creation(self):
        import publication_control

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with publication_control.read_only_preview(), patch.object(subject, "_WRITE_THREAD_LOCK") as lock:
                with self.assertRaises(subject.ProjectPublicationUnavailable):
                    with subject.project_state_publication_lock(root):
                        self.fail("preview entered publication body")
                lock.acquire.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])

    def test_site_disabled_child_refuses_protected_publication_but_allows_fixture(self):
        import test_worker_guard

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "protected"
            fixture = Path(tmp) / "fixture"
            root.mkdir()
            fixture.mkdir()
            env = test_worker_guard.worker_environment(
                os.environ, root, (record_paths.WAVES_ROOT, record_paths.PLANS_ROOT))
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env.pop("PYTHONPYCACHEPREFIX", None)
            code = """import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import review_evidence
root, fixture = map(Path, sys.argv[2:])
try:
    with review_evidence.project_state_publication_lock(root):
        (root / 'published').write_text('forbidden')
except review_evidence.ProjectPublicationUnavailable as error:
    assert str(error) == 'test-worker protection refused publication', error
    assert str(root) not in error.detail
else:
    raise AssertionError('protected publication succeeded')
with review_evidence.project_state_publication_lock(fixture):
    (fixture / 'published').write_text('allowed')
"""
            result = subprocess.run(
                [sys.executable, "-B", "-S", "-c", code, str(SCRIPTS_ROOT), str(root), str(fixture)],
                env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(list(root.iterdir()), [], "refusal must precede lock-directory creation")
            self.assertEqual((fixture / "published").read_text(), "allowed")

    def test_unmarked_publication_and_malformed_marker(self):
        import test_worker_guard

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            env.pop("PYTHONPYCACHEPREFIX", None)
            env.pop(test_worker_guard.MARKER, None)
            code = """import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import review_evidence
root = Path(sys.argv[2])
with review_evidence.project_state_publication_lock(root):
    (root / 'published').write_text('allowed')
"""
            command = [sys.executable, "-B", "-S", "-c", code, str(SCRIPTS_ROOT), str(root)]
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((root / "published").read_text(), "allowed")
            (root / "published").unlink()
            env[test_worker_guard.MARKER] = "malformed"
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("test-worker protection refused publication", result.stderr)
            self.assertNotIn("invalid test-worker protection marker", result.stderr)
            self.assertNotIn("direct cause", result.stderr)
            self.assertFalse((root / "published").exists())


class ReviewEvidenceStateMachineTests(unittest.TestCase):
    def validate(self, records: list[dict[str, object]], **kwargs: object) -> subject.ReviewEvidenceValidation:
        if kwargs.get("closure") and not any(
            record.get("record_type") == "executable_evidence"
            and record.get("claim_kind") == "approval"
            and record.get("required_for_approval") is True
            for record in records
        ):
            records = [
                executable_evidence(
                    "approval-test",
                    "approval:operator-signoff",
                    claim_kind="approval",
                    required_for_approval=True,
                ),
                *records,
            ]
        return validate_records(wave_records(records), **kwargs)

    def assert_valid(self, records: list[dict[str, object]], **kwargs: object) -> None:
        result = self.validate(records, **kwargs)
        self.assertTrue(result.ok, "\n".join(result.errors))

    def assert_error(self, records: list[dict[str, object]], fragment: str, **kwargs: object) -> None:
        result = self.validate(records, **kwargs)
        self.assertFalse(result.ok)
        self.assertIn(fragment, "\n".join(result.errors))

    def test_actionable_completion_requires_reverification_during_normal_validation(self) -> None:
        impossible = synthesis(repair_execution_state="completed")
        result = validate_records(wave_records([review_run(), impossible]))
        self.assertIn("may be completed only by reverification", "\n".join(result.errors))

    def test_canonical_seed_states_load_bearing_validator_contract(self) -> None:
        """Contract-presence guard only; behavioral proof lives in the validator fixtures."""

        seed = (SCRIPTS_ROOT.parent / "seeds" / "209-agent-harness-core.prompt.md").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "`residual_uncertainty_status`",
            "`waiver_reason`",
            "`waiver_risk`",
            "`approval:<signoff-key>`",
            "earlier Executable Evidence Record with `claim_kind: finding`",
            "Lane reassessment evidence must name the original finding phase",
            "Mandatory project orientation may disclose status or review history",
            "formed its own current-tree/test assessment before relying on prior findings",
            "One physical batch run may start several findings",
            "ordered same-cycle `reverification` progress",
            "truthfully reclassifies the finding to `not_issue` or `dont_do_later`",
            "continue ordered same-cycle lane reverifications",
            "A later review pass may discover a new finding",
            "final outstanding reverification",
        ):
            self.assertIn(phrase, seed)

    def test_empty_ledger_is_valid_but_closure_requires_run(self) -> None:
        self.assert_valid([])
        self.assert_error([], "at least one Review Run Record", closure=True)

    def test_compact_empty_run_needs_no_dedup_evidence_row(self) -> None:
        rows, errors = subject.build_compact_review_event(
            [],
            {
                "event": "run",
                "actor": "council-chair",
                "context_id": "lightweight-review",
                "run_kind": "initial_delivery",
                "cycle": 0,
            },
        )
        self.assertEqual(errors, ())
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["dedup_evidence_id"])
        self.assertEqual(rows[0]["verification_context"]["actor"], "council-chair")
        self.assertEqual(
            rows[0]["verification_context"]["context_id"], "lightweight-review"
        )
        result = validate_records(list(rows))
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_compact_single_finding_reuses_its_evidence_as_universe_proof(self) -> None:
        event = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "compact-finding",
            "finding_id": "public-path-regression",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "real",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "public_contract",
                "supported_reachability": True,
                "attacker_reachability": False,
                "authority_domain": "integrity",
                "authority_delta": "low",
                "observable_impact": "material",
                "containment": "none",
            },
            "proposition": "the public path must reject the invalid state",
            "failure_condition": "the public path returns success",
            "public_path": "wf_review_event",
            "command_or_fixture": "compact public-path fixture",
            "expected": "error",
            "observed": "success reproduced before repair",
            "artifact_or_test_id": "test:compact-finding",
            "known_bad_detection_method": "injected the pre-fix branch",
            "limitations": "temporary local wave",
            "safety_and_authorization": "local disposable fixture",
            "disposition_rationale": "introduced public-contract regression is actionable now",
            "integrity_checks": integrity_checks(),
            "review_boundaries_changed": [],
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": ["qa-reviewer"],
            "approval_recheck_lanes": ["qa-reviewer"],
        }
        rows, errors = subject.build_compact_review_event([], event)
        self.assertEqual(errors, ())
        self.assertEqual(len(rows), 3)
        evidence, run, synthesis_row = rows
        self.assertEqual(run["dedup_evidence_id"], evidence["evidence_record_id"])
        self.assertEqual(synthesis_row["disposition"], "do_now")
        result = validate_records(list(rows))
        self.assertTrue(result.ok, "\n".join(result.errors))
        table = subject.review_evidence_human_table(rows)
        self.assertIn("| public-path-regression | do_now | yes | pending | qa-reviewer |", table)

    def test_later_review_pass_can_discover_and_repair_new_findings(self) -> None:
        base_event = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "looping-review",
            "finding_id": "finding-a",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "real",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "required_ac",
                "supported_reachability": True,
                "attacker_reachability": False,
                "authority_domain": "integrity",
                "authority_delta": "low",
                "observable_impact": "material",
                "containment": "none",
            },
            "proposition": "the changed behavior satisfies its required contract",
            "failure_condition": "the public path reproduces the defect",
            "public_path": "wf_review_event",
            "command_or_fixture": "looping review public-path fixture",
            "expected": "each later review finding remains recordable and repairable",
            "observed": "the controlled finding was reproduced",
            "artifact_or_test_id": "test:looping-review",
            "known_bad_detection_method": "the pre-fix authoring path rejected the later finding as a cycle decrease",
            "limitations": "local disposable event ledger",
            "safety_and_authorization": "local fixture only",
            "disposition_rationale": "a required-contract regression must be repaired now",
            "integrity_checks": integrity_checks(),
            "fresh_context": True,
            "independent": True,
            "review_boundaries_changed": [],
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": ["qa-reviewer"],
            "approval_recheck_lanes": ["qa-reviewer"],
        }

        records: tuple[dict[str, object], ...] = ()

        def append_event(**updates: object) -> tuple[dict[str, object], ...]:
            nonlocal records
            event = dict(base_event)
            event.update(updates)
            rows, errors = subject.build_compact_review_event(records, event)
            self.assertEqual(errors, ())
            records = (*records, *rows)
            result = validate_records(list(records))
            self.assertTrue(result.ok, "\n".join(result.errors))
            return rows

        append_event()
        # Canonical roles (wave 1tmb2): the implementer records repair_start;
        # the blocking reviewer lane reverifies from its own context.
        append_event(actor="implementer", run_kind="repair_start", cycle=1, context_id="repair-a")

        later = append_event(
            finding_id="finding-b",
            run_kind="initial_delivery",
            cycle=0,
            context_id="later-review-b",
        )
        self.assertNotIn("deviation_ids", later[1])
        append_event(
            finding_id="finding-b",
            actor="implementer",
            run_kind="repair_start",
            cycle=1,
            context_id="repair-b",
        )
        append_event(
            run_kind="reverification",
            cycle=1,
            context_id="verify-a",
            blocking_required_lanes=[],
        )
        completed_b = append_event(
            finding_id="finding-b",
            run_kind="reverification",
            cycle=1,
            context_id="verify-b",
            blocking_required_lanes=[],
        )
        self.assertEqual(
            [
                row["run_kind"]
                for row in completed_b
                if row.get("record_type") == "review_run"
            ],
            ["reverification"],
        )

        after_completed_cycle = append_event(
            finding_id="finding-c",
            run_kind="initial_delivery",
            cycle=0,
            context_id="later-review-c",
        )
        self.assertNotIn("deviation_ids", after_completed_cycle[1])
        repair_c = append_event(
            finding_id="finding-c",
            actor="implementer",
            run_kind="repair_start",
            cycle=2,
            context_id="repair-c",
        )
        self.assertNotIn("deviation_ids", repair_c[1])

    def test_compact_finding_can_report_vacuous_reviewed_evidence(self) -> None:
        """Integrity flags describe this finding's proof, not the defective evidence it reviews."""

        event = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "vacuous-reviewed-evidence",
            "finding_id": "reviewed-assertion-is-vacuous",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "real",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "required_ac",
                "supported_reachability": True,
                "attacker_reachability": False,
                "authority_domain": "integrity",
                "authority_delta": "low",
                "observable_impact": "material",
                "containment": "none",
            },
            "proposition": "the reviewed approval evidence must contain a non-vacuous assertion",
            "failure_condition": "the reviewed fixture passes without checking the claimed behavior",
            "public_path": "review evidence inspection through the compact finding tool",
            "command_or_fixture": "execute the reviewed fixture and mutate the claimed result",
            "expected": "the mutation makes the reviewed fixture fail",
            "observed": "the reviewed fixture still passed because it asserted only that a response existed",
            "artifact_or_test_id": "qa:vacuous-reviewed-evidence",
            "known_bad_detection_method": "the controlled wrong result remained green in the reviewed fixture",
            "limitations": "the finding is scoped to the named reviewed fixture",
            "safety_and_authorization": "local disposable fixture only",
            "disposition_rationale": "vacuous required-AC evidence cannot carry approval",
            "integrity_checks": integrity_checks(),
            "review_boundaries_changed": [],
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": ["qa-reviewer"],
            "approval_recheck_lanes": ["qa-reviewer"],
        }
        rows, errors = subject.build_compact_review_event([], event)
        self.assertEqual(errors, ())
        evidence, _run, synthesis_row = rows
        self.assertTrue(evidence["assertions_non_vacuous"])
        self.assertIn("asserted only", evidence["observed"])
        self.assertEqual(synthesis_row["disposition"], "do_now")

    def test_compact_finding_never_defaults_load_bearing_judgment(self) -> None:
        rows, errors = subject.build_compact_review_event(
            [],
            {
                "event": "finding",
                "actor": "qa-reviewer",
                "context_id": "missing-judgment",
                "finding_id": "missing-facts",
                "run_kind": "initial_delivery",
                "cycle": 0,
                "judgment": {"validation_status": "real"},
            },
        )
        self.assertEqual(rows, ())
        self.assertIn("missing load-bearing fields", "\n".join(errors))

    def test_credible_threat_gate_missing_model_external_path_stays_security_affecting(self) -> None:
        """Control (a): a directly evidenced external actor stays severity-affecting.

        Even when a project documents no threat model, a grounded external-actor
        finding (untrusted input reaching a supported path, real authority delta)
        must still derive `do_now` and blocking — the gate reduces false positives,
        not real findings. There is NO character-count gate on the rationale, so a
        concise capability basis ("read API keys") is accepted, not rejected.
        """

        def external_finding(rationale: str) -> dict[str, object]:
            return {
                "event": "finding",
                "actor": "security-reviewer",
                "context_id": "credible-external-threat",
                "finding_id": "untrusted-archive-path-escape",
                "run_kind": "initial_delivery",
                "cycle": 0,
                "judgment": {
                    "validation_status": "real",
                    "scope_relation": "admitted",
                    "introduced_or_worsened_by_wave": True,
                    "contract_relevance": "important_ac",
                    "supported_reachability": True,
                    "attacker_reachability": True,
                    "authority_domain": "integrity",
                    "authority_delta": "material",
                    "observable_impact": "material",
                    "containment": "none",
                },
                "proposition": "an unpacked untrusted archive must not write outside the target root",
                "failure_condition": "a crafted archive entry writes outside the allowed root",
                "public_path": "wf_upgrade archive extraction",
                "command_or_fixture": "extract a fixture archive with a ../ entry",
                "expected": "extraction refuses the escaping entry",
                "observed": "the escaping entry wrote outside the root before repair",
                "artifact_or_test_id": "security:untrusted-archive-path-escape",
                "known_bad_detection_method": "injected the pre-fix extraction branch",
                "limitations": "temporary local wave",
                "safety_and_authorization": "local disposable fixture",
                "disposition_rationale": rationale,
                "integrity_checks": integrity_checks(),
                "review_boundaries_changed": [],
                "source_lanes": ["security-reviewer"],
                "blocking_required_lanes": ["security-reviewer"],
                "approval_recheck_lanes": ["security-reviewer"],
            }

        # A grounded external finding derives do_now + blocking. The rationale here is
        # a valid CONCISE capability basis — proving the removed char-count heuristic
        # no longer rejects short, specific bases.
        rows, errors = subject.build_compact_review_event([], external_finding("read API keys"))
        self.assertEqual(errors, ())
        _evidence, _run, synthesis_row = rows
        self.assertEqual(synthesis_row["disposition"], "do_now")
        self.assertTrue(synthesis_row["blocking"])
        self.assertTrue(synthesis_row["attacker_reachability"])

        # And generic filler that names no actor/capability is NOT rejected by any
        # machine check either — the capability-naming requirement is reviewer-owned
        # (semantic), stated in the seeds, not enforced by rationale length here.
        rows, errors = subject.build_compact_review_event(
            [], external_finding("this material impact is important and must be addressed now")
        )
        self.assertEqual(errors, ())

    def test_credible_threat_gate_trusted_operator_owned_state_stays_correctness_only(self) -> None:
        """Control (b): trusted operator-owned local state is correctness-only.

        A defect whose only controlling actor is trusted (operator/same-user) has
        `attacker_reachability=false` and `authority_delta=none`; it stays `do_now`
        purely on required-AC/correctness grounds, NOT via the security-severity
        path. This is the reclassification shape for the three `1slep` findings.
        """

        event = {
            "event": "finding",
            "actor": "security-reviewer",
            "context_id": "trusted-operator-owned-finding",
            "finding_id": "wave-directory-symlink-escape",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "real",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "required_ac",
                "supported_reachability": True,
                "attacker_reachability": False,
                "authority_domain": "integrity",
                "authority_delta": "none",
                "observable_impact": "low",
                "containment": "none",
            },
            "proposition": "wave directory resolution must stay inside docs/waves",
            "failure_condition": "a wave path escapes docs/waves",
            "public_path": "wave directory resolution",
            "command_or_fixture": "resolve a wave path with a traversal segment",
            "expected": "resolution is contained",
            "observed": "the traversal escaped before repair",
            "artifact_or_test_id": "security:wave-directory-symlink-escape",
            "known_bad_detection_method": "injected the pre-fix resolution branch",
            "limitations": "temporary local wave",
            "safety_and_authorization": "local disposable fixture",
            "disposition_rationale": "root containment required-AC",
            "integrity_checks": integrity_checks(),
            "review_boundaries_changed": [],
            "source_lanes": ["security-reviewer"],
            "blocking_required_lanes": ["security-reviewer"],
            "approval_recheck_lanes": ["security-reviewer"],
        }
        rows, errors = subject.build_compact_review_event([], event)
        self.assertEqual(errors, ())
        _evidence, _run, synthesis_row = rows
        # do_now on required-AC/correctness grounds, with the security fields cleared.
        self.assertEqual(synthesis_row["disposition"], "do_now")
        self.assertFalse(synthesis_row["attacker_reachability"])
        self.assertEqual(synthesis_row["authority_delta"], "none")
        self.assertEqual(synthesis_row["contract_relevance"], "required_ac")

    def test_compact_finding_requires_an_originating_lane(self) -> None:
        event = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "missing-source-lane",
            "finding_id": "missing-source-lane",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "invalid",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": False,
                "contract_relevance": "none",
                "supported_reachability": False,
                "attacker_reachability": False,
                "authority_domain": "none",
                "authority_delta": "none",
                "observable_impact": "none",
                "containment": "preventive",
            },
            "source_lanes": [],
            "blocking_required_lanes": [],
            "approval_recheck_lanes": [],
            "review_boundaries_changed": [],
        }
        rows, errors = subject.build_compact_review_event([], event)
        self.assertEqual(rows, ())
        self.assertIn("source_lanes", "\n".join(errors))

    def test_compact_approval_refuses_wrong_or_non_independent_actor(self) -> None:
        base = {
            "event": "approval",
            "actor": "code-reviewer",
            "context_id": "approval-context",
            "signoff_key": "qa-reviewer",
            "approval_phase": "delivery",
            "observed": "passed",
            "artifact_or_test_id": "qa:approval",
            "integrity_checks": integrity_checks(),
            "fresh_context": True,
            "independent": True,
        }
        rows, errors = subject.build_compact_review_event([], base)
        self.assertEqual(rows, ())
        self.assertIn("approval actor", "\n".join(errors))

        base.update(actor="qa-reviewer", fresh_context=False)
        rows, errors = subject.build_compact_review_event([], base)
        self.assertEqual(rows, ())
        self.assertIn("fresh_context=true", "\n".join(errors))

    def test_human_table_reports_resolved_actionable_head_as_not_open(self) -> None:
        row = synthesis(
            finding_id="resolved-finding",
            disposition="do_now",
            blocking=True,
            repair_execution_state="completed",
            blocking_required_lanes=[],
        )
        table = subject.review_evidence_human_table([row])
        self.assertIn("| resolved-finding | do_now | no | completed |", table)

    def test_unknown_record_type_is_rejected(self) -> None:
        result = validate_records([{"record_type": "mystery"}])
        self.assertIn("unknown record_type", "\n".join(result.errors))

    def test_executable_evidence_is_linked_and_required_approval_must_execute(self) -> None:
        run = review_run()
        row = synthesis()
        missing = validate_records([run, row])
        self.assertIn("missing executable evidence", "\n".join(missing.errors))
        approval = executable_evidence(
            "approval-1",
            "delivery-approval",
            claim_kind="approval",
            required_for_approval=True,
            execution_status="inferred",
        )
        result = validate_records([approval])
        self.assertIn("must be executed in delivery", "\n".join(result.errors))
        self.assertIn("approval:<signoff-key>", "\n".join(result.errors))

    def test_synthesis_requires_prior_finding_evidence(self) -> None:
        run = review_run()
        row = synthesis()
        dedup = executable_evidence("dedup-run-0", "dedup-run-0", claim_kind="dedup")
        wrong_kind = executable_evidence(
            "evidence-synthesis-0", "finding-1", claim_kind="dedup"
        )
        result = validate_records(
            [dedup, run, wrong_kind, row]
        )
        self.assertIn("claim_kind `finding`", "\n".join(result.errors))

        finding = executable_evidence("evidence-synthesis-0", "finding-1")
        result = validate_records(
            [dedup, run, row, finding]
        )
        self.assertIn("cannot precede its executable finding evidence", "\n".join(result.errors))

    def test_universal_census_and_unsafe_probe_fail_closed(self) -> None:
        universal = executable_evidence(
            "census-1",
            "all-writers",
            claim_kind="census",
            universal_claim=True,
        )
        result = validate_records([universal])
        self.assertIn("requires a census object", "\n".join(result.errors))

        unsafe = executable_evidence(
            "unsafe-1",
            "remote-release",
            probe_class="external_or_destructive",
            authorization_status="not_authorized",
            execution_status="executed",
        )
        result = validate_records([unsafe])
        joined = "\n".join(result.errors)
        self.assertIn("requires explicit authorization", joined)
        self.assertIn("must remain inferred or unverified", joined)

    def test_executed_universal_census_requires_current_closed_exact_universe(self) -> None:
        for census, fragment in (
            (closed_census(index_freshness="stale"), "stale"),
            (closed_census(residual_uncertainty_status="unresolved"), "uncertain"),
            (closed_census(total_count=999), "enumerated_sites count"),
        ):
            evidence = executable_evidence(
                "census-closed",
                "all-writers",
                claim_kind="census",
                universal_claim=True,
                census=census,
            )
            result = validate_records([evidence])
            self.assertIn(fragment, "\n".join(result.errors))

        valid = executable_evidence(
            "census-valid",
            "all-writers",
            claim_kind="census",
            universal_claim=True,
            census=closed_census(),
        )
        self.assertTrue(validate_records([valid]).ok)

    def test_same_context_lane_reassessment_is_rejected(self) -> None:
        evidence = executable_evidence(
            "lane-1",
            "finding-1",
            claim_kind="lane_reassessment",
            fresh_context=False,
            independent=False,
        )
        result = validate_records([evidence])
        self.assertIn("must be fresh and independent", "\n".join(result.errors))

    def test_implementer_reference_probe_cannot_restore_withdrawn_lane_approval(self) -> None:
        # AC-3 machine-checkable ceiling: reference independence improves correctness evidence,
        # but an implementer's differential probe is still not independent approval.
        evidence = executable_evidence(
            "implementer-reference-1",
            "java-owner-parity",
            claim_kind="lane_reassessment",
            actor="implementer",
            fresh_context=True,
            independent=False,
            proposition="fallback and grammar-backed parser agree on exact owner identity",
            command_or_fixture="bounded differential Java owner fixture",
        )
        result = validate_records([evidence])
        self.assertIn("must be fresh and independent", "\n".join(result.errors))

    def test_required_approval_is_mandatory_at_closure(self) -> None:
        rows = [
            executable_evidence("dedup-empty", "dedup-empty", claim_kind="dedup"),
            review_run("initial-empty", candidates=[]),
        ]
        rows[-1]["dedup_evidence_id"] = "dedup-empty"
        result = validate_records(rows, closure=True)
        self.assertIn("required approval", "\n".join(result.errors))

    def test_skipped_vacuous_impossible_or_wrong_reason_evidence_is_not_executed(self) -> None:
        integrity_fields = (
            "test_ran_without_unintended_skip",
            "public_path_reached",
            "boundary_values_realistic",
            "assertions_non_vacuous",
            "known_bad_detected",
        )
        for field in integrity_fields:
            evidence = executable_evidence("integrity-1", field, **{field: False})
            result = validate_records([evidence])
            self.assertIn(
                "executed evidence cannot carry a false evidence-integrity check",
                "\n".join(result.errors),
                field,
            )

    def _compact_integrity_finding_event(self, **overrides: object) -> dict[str, object]:
        event: dict[str, object] = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "integrity-finding-context",
            "finding_id": "integrity-attestation-finding",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "real",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "public_contract",
                "supported_reachability": True,
                "attacker_reachability": False,
                "authority_domain": "integrity",
                "authority_delta": "low",
                "observable_impact": "material",
                "containment": "none",
            },
            "proposition": "the public path rejects the invalid state",
            "failure_condition": "the public path returns success",
            "public_path": "wf_review_event",
            "command_or_fixture": "integrity attestation fixture",
            "expected": "error",
            "observed": "success reproduced before repair",
            "artifact_or_test_id": "test:integrity-attestation",
            "known_bad_detection_method": "injected the pre-fix branch",
            "limitations": "temporary local wave",
            "safety_and_authorization": "local disposable fixture",
            "disposition_rationale": "introduced public-contract regression is actionable now",
            "integrity_checks": integrity_checks(),
            "review_boundaries_changed": [],
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": ["qa-reviewer"],
            "approval_recheck_lanes": ["qa-reviewer"],
        }
        event.update(overrides)
        return event

    def test_executed_approval_cannot_carry_false_integrity_check(self) -> None:
        """1uf64: the per-field message reads as the attestation contract on
        the approval label; an honest false still fails an executed approval."""
        rows, errors = subject.build_compact_review_event(
            [],
            {
                "event": "approval",
                "actor": "qa-reviewer",
                "context_id": "integrity-approval-context",
                "signoff_key": "qa-reviewer",
                "approval_phase": "delivery",
                "observed": "independent recheck passed",
                "artifact_or_test_id": "qa:integrity-approval",
                "fresh_context": True,
                "independent": True,
                "integrity_checks": integrity_checks(assertions_non_vacuous=False),
            },
        )
        self.assertEqual(rows, ())
        self.assertIn(
            "executed approval event cannot carry "
            "integrity_checks.assertions_non_vacuous=false: affirm only checks actually "
            "demonstrated; otherwise do not record the claim as executed.",
            "\n".join(errors),
        )

    def test_executed_finding_cannot_carry_false_integrity_check(self) -> None:
        """1uf64: the same label-parameterized message fires for an executed
        finding, so the wording must read correctly beyond approvals."""
        event = self._compact_integrity_finding_event(
            integrity_checks=integrity_checks(known_bad_detected=False),
        )
        rows, errors = subject.build_compact_review_event([], event)
        self.assertEqual(rows, ())
        self.assertIn(
            "executed finding event cannot carry "
            "integrity_checks.known_bad_detected=false: affirm only checks actually "
            "demonstrated; otherwise do not record the claim as executed.",
            "\n".join(errors),
        )

    def test_non_executed_finding_may_honestly_carry_false_integrity_check(self) -> None:
        """1uf64: the honest-false path stays open for non-executed findings;
        the attestation gate applies only to executed claims.

        Change 242k4: the built rows are validated as a ledger. The earlier form
        of this test stopped at the builder, so it passed while the validator
        refused every non-executed finding on the public path."""
        event = self._compact_integrity_finding_event(
            execution_status="inferred",
            integrity_checks=integrity_checks(known_bad_detected=False),
        )
        rows, errors = subject.build_compact_review_event([], event)
        self.assertEqual(errors, ())
        evidence_row = rows[0]
        self.assertEqual(evidence_row["execution_status"], "inferred")
        self.assertIs(evidence_row["known_bad_detected"], False)
        self.assertEqual(subject.validate_review_evidence_records(rows), ())

    def test_publication_lock_is_cross_process_exclusive(self) -> None:
        # Wave 1tomw: two spawned OS processes contend on the real physical
        # lock carrier; a shared marker file detects any overlap inside the
        # critical section.
        with tempfile.TemporaryDirectory() as temp_dir:
            ctx = multiprocessing.get_context("spawn")
            barrier = ctx.Barrier(2)
            outcomes = ctx.Queue()
            processes = [
                ctx.Process(
                    target=_publication_lock_worker,
                    args=(temp_dir, barrier, outcomes),
                )
                for _ in range(2)
            ]
            for process in processes:
                process.start()
            for process in processes:
                process.join(20)
                self.assertEqual(process.exitcode, 0)
            results = [outcomes.get(timeout=5) for _ in range(2)]
            self.assertEqual(results, ["clean", "clean"])

    def test_sealed_candidate_universe_requires_exactly_one_row(self) -> None:
        self.assert_error([review_run(candidates=["a", "b"]), synthesis(finding_id="a")], "missing synthesis rows")
        self.assert_error(
            [review_run(candidates=["a"]), synthesis(finding_id="a"), synthesis("s2", finding_id="b")],
            "outside sealed candidates",
        )
        self.assert_error(
            [review_run(candidates=["a"]), synthesis(finding_id="a"), synthesis("s2", finding_id="a")],
            "duplicate synthesis rows",
        )

    def test_unknown_enum_and_unknown_trigger_are_rejected(self) -> None:
        bad_enum = synthesis(validation_status="plausible")
        self.assert_error([review_run(), bad_enum], "unknown value")
        bad_trigger = synthesis(new_full_council_trigger=True)
        self.assert_error([review_run(), bad_trigger], "unknown fields")

    def test_non_boolean_fact_is_rejected(self) -> None:
        row = synthesis(supported_reachability=0)
        self.assert_error([review_run(), row], "supported_reachability")

    def test_malformed_lists_report_errors_without_crashing(self) -> None:
        run = review_run(candidates=[{"not": "an id"}])  # type: ignore[list-item]
        row = synthesis(source_lanes=[{"not": "a lane"}])
        result = self.validate([run, row])
        self.assertFalse(result.ok)
        self.assertIn("string list", "\n".join(result.errors))

    def test_invalid_and_conforming_precede_all_actionable_facts(self) -> None:
        for status in ("invalid", "conforming"):
            row = synthesis(
                validation_status=status,
                contract_relevance="public_contract",
                supported_reachability=True,
                observable_impact="critical",
                containment="none",
                repair_execution_state="not_required",
            )
            derive(row)
            self.assertEqual(row["disposition"], "not_issue")
            self.assert_valid([review_run(), row])

    def test_supported_capability_absence_is_conforming_not_a_provider_failure(self) -> None:
        row = synthesis(
            validation_status="conforming",
            supported_reachability=False,
            attacker_reachability=False,
            observable_impact="none",
            optional_value="none",
            repair_execution_state="not_required",
        )
        derive(row)
        self.assertEqual((row["disposition"], row["blocking"]), ("not_issue", False))
        self.assert_valid([review_run(), row])

    def test_unsupported_payload_through_supported_entry_keeps_attacker_reachability(self) -> None:
        row = synthesis(
            validation_status="real",
            supported_reachability=True,
            attacker_reachability=True,
            authority_domain="integrity",
            authority_delta="material",
            observable_impact="material",
            containment="detect_only",
            optional_value="none",
        )
        derive(row)
        self.assertEqual((row["disposition"], row["blocking"]), ("do_now", True))
        self.assert_valid([review_run(), row])

    def test_required_contract_harmful_fix_stays_do_now_and_blocking(self) -> None:
        row = synthesis(
            contract_relevance="required_ac",
            fix_risk="higher",
            repair_safety="unsafe",
            optional_value="none",
        )
        derive(row)
        self.assertEqual(row["disposition"], "do_now")
        self.assertTrue(row["blocking"])
        self.assert_valid([review_run(), row])

    def test_supported_immaterial_regression_is_nonblocking_do_now(self) -> None:
        row = synthesis(
            introduced_or_worsened_by_wave=True,
            supported_reachability=True,
            observable_impact="low",
            optional_value="none",
        )
        derive(row)
        self.assertEqual((row["disposition"], row["blocking"]), ("do_now", False))
        self.assert_valid([review_run(), row])

    def test_material_detect_only_path_and_authority_gain_are_blocking(self) -> None:
        impact = synthesis(
            supported_reachability=True,
            observable_impact="material",
            containment="detect_only",
            authority_domain="integrity",
            optional_value="none",
        )
        derive(impact)
        self.assertTrue(impact["blocking"])
        authority = synthesis(
            supported_reachability=True,
            attacker_reachability=True,
            authority_domain="privilege",
            authority_delta="material",
            containment="impact_bounding",
            optional_value="none",
        )
        derive(authority)
        self.assertTrue(authority["blocking"])
        self.assert_valid([review_run(), impact])
        self.assert_valid([review_run(), authority])

    def test_low_authority_without_other_action_predicate_is_not_action_required(self) -> None:
        row = synthesis(
            supported_reachability=True,
            attacker_reachability=True,
            authority_domain="integrity",
            authority_delta="low",
            optional_value="none",
            rejection_basis="categorical",
            repair_execution_state="not_required",
        )
        derive(row)
        self.assertEqual((row["disposition"], row["blocking"]), ("dont_do_later", False))
        self.assert_valid([review_run(), row])

    def test_maybe_later_requires_every_typed_precondition(self) -> None:
        mutations = {
            "optional_value": "none",
            "repair_scope_bounded": False,
            "repair_safety": "unsafe",
            "scope_relation": "adjacent",
            "benefit_vs_fix_risk": "equal",
        }
        for field, value in mutations.items():
            with self.subTest(field=field):
                row = synthesis(**{field: value, "rejection_basis": "categorical", "repair_execution_state": "not_required"})
                derive(row)
                self.assertEqual(row["disposition"], "dont_do_later")
                self.assert_valid([review_run(), row])

    def test_recorded_disposition_blocking_and_depth_must_equal_derivation(self) -> None:
        self.assert_error([review_run(), synthesis(disposition="do_now")], "disposition must be derived")
        self.assert_error([review_run(), synthesis(blocking=True)], "blocking must be derived")
        self.assert_error([review_run(), synthesis(review_depth="full")], "review_depth must be derived")

    def test_rejection_basis_and_promotion_trigger_rules(self) -> None:
        categorical = synthesis(
            optional_value="none",
            repair_execution_state="not_required",
            rejection_basis="categorical",
            disposition="dont_do_later",
            review_depth="none",
        )
        self.assert_valid([review_run(), categorical])
        for basis in ("insufficient_evidence", "unsupported_reachability", "disproportionate_repair"):
            row = copy.deepcopy(categorical)
            row["rejection_basis"] = basis
            self.assert_error([review_run(), row], "requires promotion_trigger")
            row["promotion_trigger"] = "new field evidence"
            self.assert_valid([review_run(), row])
        categorical["promotion_trigger"] = "should not exist"
        self.assert_error([review_run(), categorical], "promotion_trigger is not valid")

    def test_rejected_and_not_issue_rows_cannot_create_follow_on_debt(self) -> None:
        rejected = synthesis(
            optional_value="none",
            repair_execution_state="not_required",
            rejection_basis="categorical",
            disposition="dont_do_later",
            review_depth="none",
            follow_on_id="future-wave",
        )
        self.assert_error([review_run(), rejected], "must not create follow-on debt")

    def test_actionable_closure_requires_current_completion_not_historical_completion(self) -> None:
        pending = synthesis()
        self.assert_error([review_run(), pending], "before closure", closure=True)
        completed = synthesis(repair_execution_state="completed")
        self.assert_error([review_run(), completed], "only by reverification", closure=True)

        run1 = review_run("run-1", kind="repair_start", cycle=1)
        started = synthesis(
            "synthesis-1",
            run_id="run-1",
            cycle=1,
            supersedes_record_id="synthesis-0",
        )
        verify = review_run("verify-1", kind="reverification", cycle=1)
        repaired = synthesis(
            "synthesis-2",
            run_id="verify-1",
            cycle=1,
            supersedes_record_id="synthesis-1",
            repair_execution_state="completed",
        )
        self.assert_valid([review_run(), pending, run1, started, verify, repaired], closure=True)

    def test_operator_waiver_is_not_completion_and_keeps_derived_blocker(self) -> None:
        row = synthesis(
            contract_relevance="public_contract",
            optional_value="none",
            repair_execution_state="operator_waived",
            decision_authority="operator",
            waiver_id="waiver-1",
            waiver_scope="accept one scoped residual risk",
            waiver_reason="operator accepts the bounded compatibility tradeoff",
            waiver_risk="one named residual behavior remains",
        )
        derive(row)
        self.assertTrue(row["blocking"])
        self.assert_valid([review_run(), row], closure=True)
        row.pop("waiver_scope")
        self.assert_error([review_run(), row], "requires `waiver_scope`")

    def test_each_full_council_trigger_independently_derives_full(self) -> None:
        for trigger in subject.FULL_COUNCIL_TRIGGERS:
            with self.subTest(trigger=trigger):
                row = synthesis(**{trigger: True})
                derive(row)
                self.assertEqual(row["review_depth"], "full")
                self.assert_valid([review_run(), row])

    def test_supersession_must_follow_one_current_same_finding_head(self) -> None:
        run1 = review_run("run-1", kind="repair_start", cycle=1)
        disconnected = synthesis("s1", run_id="run-1", cycle=1)
        self.assert_error([review_run(), synthesis(), run1, disconnected], "must supersede current head")
        cross = synthesis(
            "s1", run_id="run-1", finding_id="finding-1", cycle=1, supersedes_record_id="other"
        )
        self.assert_error([review_run(), synthesis("other", finding_id="finding-2"), run1, cross], "outside sealed candidates")

    def test_required_lane_cannot_be_cleared_by_moderator_without_evidence(self) -> None:
        initial = synthesis(
            contract_relevance="required_ac",
            blocking_required_lanes=["qa-reviewer"],
            source_lanes=["qa-reviewer"],
            optional_value="none",
        )
        derive(initial)
        run1 = review_run("run-1", kind="repair_start", cycle=1)
        repaired = synthesis(
            "s1",
            run_id="run-1",
            cycle=1,
            supersedes_record_id="synthesis-0",
            contract_relevance="required_ac",
            source_lanes=["qa-reviewer"],
            blocking_required_lanes=[],
            optional_value="none",
        )
        derive(repaired)
        self.assert_error([review_run(), initial, run1, repaired], "lane reassessment evidence")
        repaired["lane_reassessment_evidence_id"] = "qa-reviewer-replay-1"
        replay = executable_evidence(
            "qa-reviewer-replay-1",
            "finding-1",
            claim_kind="lane_reassessment",
            actor="qa-reviewer",
        )
        self.assert_valid([review_run(), initial, run1, replay, repaired])

    def test_lane_reassessment_is_exactly_linked_and_single_use(self) -> None:
        initial = synthesis(
            contract_relevance="required_ac",
            blocking_required_lanes=["qa-reviewer"],
            source_lanes=["qa-reviewer"],
            optional_value="none",
        )
        derive(initial)
        start = review_run("start-1", kind="repair_start", cycle=1)
        repaired = synthesis(
            "repaired-1",
            run_id="start-1",
            cycle=1,
            supersedes_record_id="synthesis-0",
            contract_relevance="required_ac",
            source_lanes=["qa-reviewer"],
            blocking_required_lanes=[],
            optional_value="none",
            lane_reassessment_evidence_id="replay-wrong",
        )
        derive(repaired)
        wrong = executable_evidence(
            "replay-wrong",
            "different-finding",
            claim_kind="lane_reassessment",
            actor="qa-reviewer",
        )
        self.assert_error(
            [review_run(), initial, start, wrong, repaired],
            "lane reassessment evidence",
        )

        two_lanes = copy.deepcopy(initial)
        two_lanes["source_lanes"] = ["qa-reviewer", "security-reviewer"]
        two_lanes["blocking_required_lanes"] = ["qa-reviewer", "security-reviewer"]
        repaired_two = copy.deepcopy(repaired)
        repaired_two["supersedes_record_id"] = "synthesis-0"
        right = executable_evidence(
            "replay-wrong",
            "finding-1",
            claim_kind="lane_reassessment",
            actor="qa-reviewer",
        )
        self.assert_error(
            [review_run(), two_lanes, start, right, repaired_two],
            "lane reassessment evidence",
        )

    def test_synthesis_cannot_precede_its_sealing_run(self) -> None:
        row = synthesis()
        result = validate_records(wave_records([row, review_run()]))
        self.assertIn("cannot precede its sealing review run", "\n".join(result.errors))


class ReviewEvidenceConvergenceTests(unittest.TestCase):
    def _cycle_records(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = [
            executable_evidence(
                "approval-cycle",
                "approval:operator-signoff",
                claim_kind="approval",
                required_for_approval=True,
            ),
            review_run(),
            synthesis(),
        ]
        head = "synthesis-0"
        for cycle in (1, 2):
            start_id = f"start-{cycle}"
            start_row_id = f"start-s-{cycle}"
            start = review_run(start_id, kind="repair_start", cycle=cycle)
            start_row = synthesis(
                start_row_id,
                run_id=start_id,
                cycle=cycle,
                supersedes_record_id=head,
            )
            verify_id = f"verify-{cycle}"
            verify_row_id = f"verify-s-{cycle}"
            verify = review_run(verify_id, kind="reverification", cycle=cycle)
            verify_row = synthesis(
                verify_row_id,
                run_id=verify_id,
                cycle=cycle,
                supersedes_record_id=start_row_id,
                repair_execution_state="completed",
            )
            rows.extend([start, start_row, verify, verify_row])
            head = verify_row_id
        checkpoint = review_run(
            "checkpoint-2",
            kind="convergence_checkpoint",
            cycle=2,
            frozen_boundary=["finding-1"],
        )
        checkpoint_row = synthesis(
            "checkpoint-s-2",
            run_id="checkpoint-2",
            cycle=2,
            supersedes_record_id=head,
            repair_execution_state="completed",
        )
        rows.extend([checkpoint, checkpoint_row])
        return rows

    def test_reverification_requires_repair_start_and_monotonic_cycle(self) -> None:
        rows = [review_run(), synthesis(), review_run("verify", kind="reverification", cycle=1)]
        rows.append(synthesis("verify-s", run_id="verify", cycle=1, supersedes_record_id="synthesis-0"))
        result = validate_records(wave_records(rows))
        self.assertIn("no preceding repair_start", "\n".join(result.errors))

    def test_missing_repair_start_error_names_the_corrective_call(self) -> None:
        """Wave 1tis9: the error must lead the caller to the fix, semantically.

        Asserts the corrective CONCEPTS are present (record a repair_start, as
        a finding event, with a cycle) rather than a brittle exact string.
        """
        rows = [review_run(), synthesis(), review_run("verify", kind="reverification", cycle=1)]
        rows.append(synthesis("verify-s", run_id="verify", cycle=1, supersedes_record_id="synthesis-0"))
        text = "\n".join(validate_records(wave_records(rows)).errors)
        self.assertIn("repair_start", text)
        self.assertIn('event="finding"', text)
        self.assertIn("cycle", text)

    def test_run_event_with_finding_run_kind_points_at_the_finding_form(self) -> None:
        """Wave 1tis9: event="run" with a repair run_kind self-corrects."""
        for run_kind in ("repair_start", "reverification"):
            _records, errors = subject.build_compact_review_event(
                (),
                {
                    "event": "run",
                    "actor": "implementer",
                    "context_id": f"ctx-{run_kind}",
                    "run_kind": run_kind,
                    "cycle": 1,
                },
            )
            text = "\n".join(errors)
            self.assertIn("finding event", text, run_kind)
            self.assertIn(run_kind, text)
            self.assertIn('event="finding"', text)

    def test_terminal_reverification_requires_fresh_independent_evidence(self) -> None:
        evidence = executable_evidence(
            "terminal-self-check",
            "finding-1",
            fresh_context=False,
            independent=False,
        )
        rows = [
            review_run(),
            synthesis(),
            review_run("start", kind="repair_start", cycle=1),
            synthesis(
                "start-row",
                run_id="start",
                cycle=1,
                supersedes_record_id="synthesis-0",
            ),
            evidence,
            review_run(
                "verify",
                kind="reverification",
                cycle=1,
                candidates=["finding-1"],
                source_record_ids=["terminal-self-check"],
                dedup_evidence_id="terminal-self-check",
            ),
            synthesis(
                "verify-row",
                run_id="verify",
                cycle=1,
                supersedes_record_id="start-row",
                blocking_required_lanes=[],
                repair_execution_state="completed",
                evidence_record_id="terminal-self-check",
            ),
        ]
        result = validate_records(wave_records(rows))
        self.assertIn(
            "requires fresh independent evidence", "\n".join(result.errors)
        )

    def test_repair_start_requires_initial_delivery_and_actionable_row(self) -> None:
        start = review_run("start", kind="repair_start", cycle=1)
        rejected = synthesis(
            "start-s",
            run_id="start",
            cycle=1,
            optional_value="none",
            rejection_basis="categorical",
            repair_execution_state="not_required",
            disposition="dont_do_later",
            review_depth="none",
        )
        result = validate_records(wave_records([start, rejected]))
        joined = "\n".join(result.errors)
        self.assertIn("preceding initial_delivery", joined)
        self.assertIn("requires an actionable synthesis", joined)

    def test_readiness_finding_may_start_repair_without_initial_delivery(self) -> None:
        initial = synthesis(
            contract_relevance="required_ac",
            supported_reachability=True,
            blocking_required_lanes=["code-reviewer"],
            approval_recheck_lanes=["wave-council-readiness"],
            optional_value="none",
        )
        derive(initial)
        start = review_run("readiness-start", kind="repair_start", cycle=1)
        start_row = synthesis(
            "readiness-start-row",
            run_id="readiness-start",
            cycle=1,
            supersedes_record_id="synthesis-0",
            contract_relevance="required_ac",
            supported_reachability=True,
            blocking_required_lanes=["code-reviewer"],
            approval_recheck_lanes=["wave-council-readiness"],
            optional_value="none",
        )
        derive(start_row)
        result = validate_records(
            wave_records([review_run(kind="readiness"), initial, start, start_row])
        )
        self.assertTrue(result.ok, "\n".join(result.errors))

    def _readiness_repair_records(
        self, *, origin_run_kind: str = "readiness"
    ) -> tuple[dict[str, object], ...]:
        approval_lane = (
            "wave-council-readiness"
            if origin_run_kind == "readiness"
            else "wave-council-delivery"
        )
        base_event: dict[str, object] = {
            "event": "finding",
            "actor": "code-reviewer",
            "context_id": "readiness-origin",
            "finding_id": "readiness-finding",
            "run_kind": origin_run_kind,
            "cycle": 0,
            "judgment": {
                "validation_status": "real",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "required_ac",
                "supported_reachability": True,
                "attacker_reachability": False,
                "authority_domain": "integrity",
                "authority_delta": "low",
                "observable_impact": "material",
                "containment": "none",
            },
            "proposition": "readiness findings clear in their origin phase",
            "failure_condition": "the terminal reassessment is forced into delivery",
            "public_path": "wf_review_event",
            "command_or_fixture": "readiness repair compact-event sequence",
            "expected": "the readiness lane clears after independent reverification",
            "observed": "the controlled readiness finding is repairable",
            "artifact_or_test_id": "test:readiness-origin-repair",
            "known_bad_detection_method": "the pre-repair validator rejects the readiness reassessment phase",
            "limitations": "local deterministic event sequence",
            "safety_and_authorization": "local fixture only",
            "disposition_rationale": "a required readiness-contract defect must be repaired now",
            "integrity_checks": integrity_checks(),
            "fresh_context": True,
            "independent": True,
            "review_boundaries_changed": [],
            "source_lanes": ["code-reviewer"],
            "blocking_required_lanes": ["code-reviewer"],
            "approval_recheck_lanes": [approval_lane],
        }
        records: tuple[dict[str, object], ...] = ()

        def append(**updates: object) -> None:
            nonlocal records
            event = copy.deepcopy(base_event)
            event.update(updates)
            rows, errors = subject.build_compact_review_event(records, event)
            self.assertEqual(errors, ())
            records = (*records, *rows)

        append()
        append(
            actor="implementer",
            context_id="readiness-repair",
            run_kind="repair_start",
            cycle=1,
            fresh_context=False,
            independent=False,
        )
        append(
            actor="code-reviewer",
            context_id="readiness-reverification",
            run_kind="reverification",
            cycle=1,
            blocking_required_lanes=[],
        )
        return records

    def test_readiness_finding_clears_lane_through_same_phase_reverification(self) -> None:
        """1tmb0 AC-2: execute the full readiness repair sequence."""
        records = self._readiness_repair_records()
        reassessments = [
            row
            for row in records
            if row.get("record_type") == "executable_evidence"
            and row.get("claim_kind") == "lane_reassessment"
        ]
        self.assertEqual(len(reassessments), 1)
        self.assertEqual(reassessments[0]["phase"], "readiness")
        result = validate_records(wave_records(list(records)))
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_readiness_finding_accepts_legacy_delivery_reassessment(self) -> None:
        """Closed historical waves may promote readiness repairs at delivery."""
        records = [copy.deepcopy(row) for row in self._readiness_repair_records()]
        for row in records:
            if (
                row.get("record_type") == "executable_evidence"
                and row.get("claim_kind") == "lane_reassessment"
            ):
                row["phase"] = "delivery"
        result = validate_records(wave_records(records))
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_delivery_finding_rejects_readiness_reassessment(self) -> None:
        """Negative control: a delivery finding cannot clear in an earlier phase."""
        records = [
            copy.deepcopy(row)
            for row in self._readiness_repair_records(origin_run_kind="initial_delivery")
        ]
        for row in records:
            if (
                row.get("record_type") == "executable_evidence"
                and row.get("claim_kind") == "lane_reassessment"
            ):
                row["phase"] = "readiness"
        result = validate_records(wave_records(records))
        self.assertFalse(result.ok)
        self.assertIn(
            "cannot clear a required-lane block without lane reassessment evidence",
            "\n".join(result.errors),
        )

    def test_orphan_evidence_cannot_spoof_finding_origin_phase(self) -> None:
        """An unlinked row cannot relabel a delivery finding as readiness-origin."""
        records = [
            copy.deepcopy(row)
            for row in self._readiness_repair_records(origin_run_kind="initial_delivery")
        ]
        finding_evidence = next(
            row
            for row in records
            if row.get("record_type") == "executable_evidence"
            and row.get("claim_kind") == "finding"
        )
        orphan = copy.deepcopy(finding_evidence)
        orphan["evidence_record_id"] = "ev-orphan-readiness-phase-spoof"
        orphan["phase"] = "readiness"
        for row in records:
            if (
                row.get("record_type") == "executable_evidence"
                and row.get("claim_kind") == "lane_reassessment"
            ):
                row["phase"] = "readiness"
        result = validate_records(wave_records([orphan, *records]))
        self.assertFalse(result.ok)
        self.assertIn(
            "cannot clear a required-lane block without lane reassessment evidence",
            "\n".join(result.errors),
        )

    def test_reordered_repair_synthesis_cannot_spoof_origin_phase(self) -> None:
        """Physical synthesis order cannot override the linked chain root."""
        records = [
            copy.deepcopy(row)
            for row in self._readiness_repair_records(origin_run_kind="initial_delivery")
        ]
        syntheses = [row for row in records if row.get("record_type") == "finding_synthesis"]
        root = next(row for row in syntheses if row.get("supersedes_record_id") is None)
        repair = next(row for row in syntheses if row.get("supersedes_record_id") == root["record_id"])
        repair_evidence_id = repair["evidence_record_id"]
        for row in records:
            if row.get("evidence_record_id") == repair_evidence_id:
                row["phase"] = "readiness"
            if (
                row.get("record_type") == "executable_evidence"
                and row.get("claim_kind") == "lane_reassessment"
            ):
                row["phase"] = "readiness"
        records.remove(root)
        records.insert(records.index(repair) + 1, root)
        result = validate_records(wave_records(records))
        self.assertFalse(result.ok)
        self.assertIn(
            "cannot clear a required-lane block without lane reassessment evidence",
            "\n".join(result.errors),
        )

    def test_root_evidence_phase_cannot_override_sealing_run(self) -> None:
        """The root run, not a mutable evidence field, owns finding phase."""
        records = [
            copy.deepcopy(row)
            for row in self._readiness_repair_records(origin_run_kind="initial_delivery")
        ]
        root = next(
            row
            for row in records
            if row.get("record_type") == "finding_synthesis"
            and row.get("supersedes_record_id") is None
        )
        root_evidence_id = root["evidence_record_id"]
        for row in records:
            if row.get("evidence_record_id") == root_evidence_id:
                row["phase"] = "readiness"
            if (
                row.get("record_type") == "executable_evidence"
                and row.get("claim_kind") == "lane_reassessment"
            ):
                row["phase"] = "readiness"
        result = validate_records(wave_records(records))
        self.assertFalse(result.ok)
        self.assertIn(
            "cannot clear a required-lane block without lane reassessment evidence",
            "\n".join(result.errors),
        )

    def test_convergence_checkpoint_requires_two_completed_cycles(self) -> None:
        rows = [
            review_run(),
            synthesis(),
            review_run("checkpoint", kind="convergence_checkpoint", cycle=2, frozen_boundary=["finding-1"]),
            synthesis("checkpoint-s", run_id="checkpoint", cycle=2, supersedes_record_id="synthesis-0"),
        ]
        result = validate_records(wave_records(rows))
        self.assertIn("two completed repair cycles", "\n".join(result.errors))

    def test_pending_reverification_does_not_complete_a_cycle(self) -> None:
        rows = self._cycle_records()
        for row in rows:
            if row.get("record_type") == "finding_synthesis" and row.get("review_run_id") in {
                "verify-1",
                "verify-2",
                "checkpoint-2",
            }:
                row["repair_execution_state"] = "pending"
        result = validate_records(wave_records(rows))
        joined = "\n".join(result.errors)
        self.assertIn("repair cycle 2 starts before cycle 1 completes", joined)
        self.assertIn("two completed repair cycles", joined)

    def test_multiple_findings_share_cycle_and_complete_aggregate(self) -> None:
        initial_run = review_run(
            "initial-batch", candidates=["finding-a", "finding-b"]
        )
        initial_a = synthesis(
            "initial-a", run_id="initial-batch", finding_id="finding-a"
        )
        initial_b = synthesis(
            "initial-b", run_id="initial-batch", finding_id="finding-b"
        )
        start_a = review_run(
            "start-a", kind="repair_start", cycle=1, candidates=["finding-a"]
        )
        start_a_row = synthesis(
            "start-a-row",
            run_id="start-a",
            finding_id="finding-a",
            cycle=1,
            supersedes_record_id="initial-a",
        )
        start_b = review_run(
            "start-b", kind="repair_start", cycle=1, candidates=["finding-b"]
        )
        start_b_row = synthesis(
            "start-b-row",
            run_id="start-b",
            finding_id="finding-b",
            cycle=1,
            supersedes_record_id="initial-b",
        )
        verify_a = review_run(
            "verify-a", kind="reverification", cycle=1, candidates=["finding-a"]
        )
        verify_a_row = synthesis(
            "verify-a-row",
            run_id="verify-a",
            finding_id="finding-a",
            cycle=1,
            supersedes_record_id="start-a-row",
            repair_execution_state="completed",
        )
        premature_cycle_2 = review_run(
            "start-cycle-2",
            kind="repair_start",
            cycle=2,
            candidates=["finding-a"],
        )
        premature_cycle_2_row = synthesis(
            "start-cycle-2-row",
            run_id="start-cycle-2",
            finding_id="finding-a",
            cycle=2,
            supersedes_record_id="verify-a-row",
        )
        partial = [
            initial_run,
            initial_a,
            initial_b,
            start_a,
            start_a_row,
            start_b,
            start_b_row,
            verify_a,
            verify_a_row,
            premature_cycle_2,
            premature_cycle_2_row,
        ]
        result = validate_records(wave_records(partial))
        self.assertIn(
            "repair cycle 2 starts before cycle 1 completes",
            "\n".join(result.errors),
        )

        verify_b = review_run(
            "verify-b", kind="reverification", cycle=1, candidates=["finding-b"]
        )
        verify_b_row = synthesis(
            "verify-b-row",
            run_id="verify-b",
            finding_id="finding-b",
            cycle=1,
            supersedes_record_id="start-b-row",
            repair_execution_state="completed",
        )
        complete = partial[:-2] + [verify_b, verify_b_row]
        result = validate_records(wave_records(complete))
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_reverification_can_terminally_reclassify_started_finding(self) -> None:
        rows = [
            review_run(),
            synthesis(),
            review_run("start", kind="repair_start", cycle=1),
            synthesis(
                "start-row",
                run_id="start",
                cycle=1,
                supersedes_record_id="synthesis-0",
            ),
            review_run("verify", kind="reverification", cycle=1),
            synthesis(
                "verify-row",
                run_id="verify",
                cycle=1,
                supersedes_record_id="start-row",
                validation_status="conforming",
                optional_value="none",
                rejection_basis="none",
                repair_execution_state="not_required",
                disposition="not_issue",
                review_depth="none",
                approval_recheck_lanes=[],
                disposition_rationale="reverification disproved the reported behavior",
            ),
            review_run("cycle-2", kind="repair_start", cycle=2),
            synthesis(
                "cycle-2-row",
                run_id="cycle-2",
                cycle=2,
                supersedes_record_id="verify-row",
            ),
        ]
        result = validate_records(wave_records(rows))
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_duplicate_start_for_same_finding_in_cycle_fails(self) -> None:
        rows = [
            review_run(),
            synthesis(),
            review_run("start-a", kind="repair_start", cycle=1),
            synthesis(
                "start-a-row",
                run_id="start-a",
                cycle=1,
                supersedes_record_id="synthesis-0",
            ),
            review_run("start-b", kind="repair_start", cycle=1),
            synthesis(
                "start-b-row",
                run_id="start-b",
                cycle=1,
                supersedes_record_id="start-a-row",
            ),
        ]
        result = validate_records(wave_records(rows))
        self.assertIn(
            "more than one repair_start for `finding-1`",
            "\n".join(result.errors),
        )

    def test_completed_cycle_rejects_late_start_and_terminal_reverification(self) -> None:
        initial = review_run(
            "initial-batch", candidates=["finding-a", "finding-b"]
        )
        initial_a = synthesis(
            "initial-a", run_id="initial-batch", finding_id="finding-a"
        )
        initial_b = synthesis(
            "initial-b", run_id="initial-batch", finding_id="finding-b"
        )
        start = review_run(
            "start-a", kind="repair_start", cycle=1, candidates=["finding-a"]
        )
        start_row = synthesis(
            "start-a-row",
            run_id="start-a",
            finding_id="finding-a",
            cycle=1,
            supersedes_record_id="initial-a",
        )
        verify = review_run(
            "verify-a", kind="reverification", cycle=1, candidates=["finding-a"]
        )
        verify_row = synthesis(
            "verify-a-row",
            run_id="verify-a",
            finding_id="finding-a",
            cycle=1,
            supersedes_record_id="start-a-row",
            repair_execution_state="completed",
        )
        late_start = review_run(
            "late-start-b",
            kind="repair_start",
            cycle=1,
            candidates=["finding-b"],
        )
        late_start_row = synthesis(
            "late-start-b-row",
            run_id="late-start-b",
            finding_id="finding-b",
            cycle=1,
            supersedes_record_id="initial-b",
        )
        result = validate_records(
            wave_records(
                [
                    initial,
                    initial_a,
                    initial_b,
                    start,
                    start_row,
                    verify,
                    verify_row,
                    late_start,
                    late_start_row,
                ]
            )
        )
        self.assertIn(
            "cannot add a repair_start after aggregate completion",
            "\n".join(result.errors),
        )

        repeat = review_run(
            "verify-a-again",
            kind="reverification",
            cycle=1,
            candidates=["finding-a"],
        )
        repeat_row = synthesis(
            "verify-a-again-row",
            run_id="verify-a-again",
            finding_id="finding-a",
            cycle=1,
            supersedes_record_id="verify-a-row",
            repair_execution_state="completed",
        )
        result = validate_records(
            wave_records(
                [
                    initial,
                    initial_a,
                    initial_b,
                    start,
                    start_row,
                    verify,
                    verify_row,
                    repeat,
                    repeat_row,
                ]
            )
        )
        self.assertIn(
            "cannot reverify terminal finding `finding-a` again",
            "\n".join(result.errors),
        )

    def test_operator_waiver_is_distinct_cycle_terminal_state(self) -> None:
        waived = synthesis(
            "waived-row",
            run_id="waive-1",
            cycle=1,
            supersedes_record_id="start-row",
            contract_relevance="public_contract",
            optional_value="none",
            repair_execution_state="operator_waived",
            decision_authority="operator",
            waiver_id="waiver-cycle-1",
            waiver_scope="accept one scoped residual risk",
            waiver_reason="operator accepts the bounded compatibility tradeoff",
            waiver_risk="one named residual behavior remains",
        )
        derive(waived)
        rows = [
            executable_evidence(
                "approval-waiver-cycle",
                "approval:operator-signoff",
                claim_kind="approval",
                required_for_approval=True,
            ),
            review_run(),
            synthesis(),
            review_run("start-1", kind="repair_start", cycle=1),
            synthesis(
                "start-row",
                run_id="start-1",
                cycle=1,
                supersedes_record_id="synthesis-0",
            ),
            review_run("waive-1", kind="reverification", cycle=1),
            waived,
        ]
        result = validate_records(wave_records(rows), closure=True)
        self.assertTrue(result.ok, "\n".join(result.errors))
        self.assertEqual(waived["repair_execution_state"], "operator_waived")
        self.assertTrue(waived["blocking"])

    def test_legacy_batch_repair_runs_remain_valid(self) -> None:
        findings = ["finding-a", "finding-b", "finding-deferred"]
        initial = review_run("initial-batch", candidates=findings)
        initial_rows = [
            synthesis(
                f"initial-{finding}",
                run_id="initial-batch",
                finding_id=finding,
            )
            for finding in findings
        ]
        start = review_run(
            "start-batch", kind="repair_start", cycle=1, candidates=findings
        )
        start_rows = [
            synthesis(
                f"start-{finding}",
                run_id="start-batch",
                finding_id=finding,
                cycle=1,
                supersedes_record_id=f"initial-{finding}",
            )
            for finding in findings[:2]
        ]
        deferred = synthesis(
            "start-finding-deferred",
            run_id="start-batch",
            finding_id="finding-deferred",
            cycle=1,
            supersedes_record_id="initial-finding-deferred",
            optional_value="none",
            rejection_basis="categorical",
            disposition="dont_do_later",
            review_depth="none",
            repair_execution_state="not_required",
        )
        verify = review_run(
            "verify-batch",
            kind="reverification",
            cycle=1,
            candidates=findings[:2],
        )
        verify_rows = [
            synthesis(
                f"verify-{finding}",
                run_id="verify-batch",
                finding_id=finding,
                cycle=1,
                supersedes_record_id=f"start-{finding}",
                repair_execution_state="completed",
            )
            for finding in findings[:2]
        ]
        result = validate_records(
            wave_records(
                [
                    initial,
                    *initial_rows,
                    start,
                    *start_rows,
                    deferred,
                    verify,
                    *verify_rows,
                ]
            )
        )
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_two_cycles_and_checkpoint_are_valid(self) -> None:
        result = validate_records(wave_records(self._cycle_records()), closure=True)
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_legacy_checkpoint_synthesis_can_terminalize_cycle_two(self) -> None:
        rows = self._cycle_records()
        rows = [
            row
            for row in rows
            if row.get("review_run_id") not in {"verify-2", "checkpoint-2"}
            and row.get("review_run_id") != "checkpoint-2"
        ]
        start_two_index = next(
            index
            for index, row in enumerate(rows)
            if row.get("review_run_id") == "start-2"
            and row.get("record_type") == "finding_synthesis"
        )
        legacy_checkpoint = review_run(
            "legacy-checkpoint-2",
            kind="convergence_checkpoint",
            cycle=2,
            frozen_boundary=["finding-1"],
        )
        legacy_row = synthesis(
            "legacy-checkpoint-row-2",
            run_id="legacy-checkpoint-2",
            cycle=2,
            supersedes_record_id="start-s-2",
            repair_execution_state="completed",
        )
        rows[start_two_index + 1 :] = [legacy_checkpoint, legacy_row]
        result = validate_records(wave_records(rows))
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_two_completed_cycles_require_convergence_checkpoint(self) -> None:
        rows = self._cycle_records()[:-2]
        result = validate_records(wave_records(rows), closure=True)
        self.assertIn("require a convergence_checkpoint", "\n".join(result.errors))

    def test_frozen_boundary_requires_deviation_for_non_material_adjacency(self) -> None:
        rows = self._cycle_records()
        run3 = review_run("start-3", kind="repair_start", cycle=3, candidates=["finding-2"])
        new = synthesis("new-2", run_id="start-3", finding_id="finding-2", cycle=3)
        result = validate_records(wave_records([*rows, run3, new]))
        self.assertIn("exceeds frozen boundary", "\n".join(result.errors))
        run3["deviation_ids"] = ["finding-2"]
        result = validate_records(wave_records([*rows, run3, new]))
        self.assertTrue(result.ok, "\n".join(result.errors))

    def test_frozen_boundary_admits_safely_evidenced_material_blocker(self) -> None:
        rows = self._cycle_records()
        run3 = review_run("start-3", kind="repair_start", cycle=3, candidates=["finding-2"])
        new = synthesis(
            "new-2",
            run_id="start-3",
            finding_id="finding-2",
            cycle=3,
            supported_reachability=True,
            observable_impact="critical",
            containment="none",
            optional_value="none",
        )
        derive(new)
        result = validate_records(wave_records([*rows, run3, new]))
        self.assertTrue(result.ok, "\n".join(result.errors))


class ExternalReviewEventLedgerTests(unittest.TestCase):
    def make_external_wave(
        self, root: Path, records: tuple[dict[str, object], ...] = ()
    ) -> Path:
        wave_dir = waves_dir(root) / "1test sample"
        wave_dir.mkdir(parents=True, exist_ok=True)
        wave = wave_dir / RECORD
        wave.write_text(
            # component-fixture: make_external_wave exercises this input representation directly
            "# Wave\nreview-evidence-source: events.jsonl\n\n"
            + subject.empty_external_finding_synthesis_section(),
            encoding="utf-8",
        )
        (wave_dir / "events.jsonl").write_bytes(
            subject.canonical_review_events_bytes(records)
        )
        return wave

    def test_canonical_utf8_jsonl_round_trip_and_rejection_matrix(self) -> None:
        row = {"z": "café", "a": 1}
        canonical = b'{"a":1,"z":"caf\xc3\xa9"}\n'
        self.assertEqual(subject.canonical_review_event_bytes(row), canonical)
        records, errors = subject.parse_review_event_bytes(canonical)
        self.assertEqual(errors, ())
        self.assertEqual(records, (row,))

        rejected = {
            "BOM": b"\xef\xbb\xbf" + canonical,
            "CRLF": canonical[:-1] + b"\r\n",
            "blank": canonical + b"\n",
            "final LF": canonical[:-1],
            "canonical JSON": b'{"z":"caf\xc3\xa9", "a":1}\n',
            "duplicate object key": b'{"a":1,"a":2}\n',
            "non-finite": b'{"a":NaN}\n',
            "record must be an object": b'[]\n',
        }
        for fragment, payload in rejected.items():
            with self.subTest(fragment=fragment):
                parsed, parse_errors = subject.parse_review_event_bytes(payload)
                self.assertEqual(parsed, ())
                self.assertIn(fragment, "\n".join(parse_errors))

        with self.assertRaises(ValueError):
            subject.canonical_review_event_bytes({"not_finite": float("nan")})

    def test_no_prefix_proof_or_hash_authority_surface_remains(self) -> None:
        # Wave 1tomw (AC-4/AC-7): the events-only contract deliberately ships
        # no receipt, checkpoint, prefix hash, or hash-chain surface. Keep the
        # module's public API free of any resurrected proof helper.
        for name in (
            "review_event_prefix_proof",
            "adopted_protocol_state",
            "record_protocol_state",
            "record_protocol_state_locked",
            "validate_adopted_protocol_state",
            "externalize_adopted_inline_wave_locked",
            "adopted_legacy_inline_protocol_state_for_migration",
            "record_legacy_inline_protocol_state_for_migration",
            "ADOPTION_LEDGER_REL",
            "REVIEW_EVENT_HASH_DOMAIN",
        ):
            self.assertFalse(hasattr(subject, name), name)
            self.assertNotIn(name, subject.__all__)

    def test_source_declaration_and_fixed_sibling_path_are_exact(self) -> None:
        # component-fixture: test_source_declaration_and_fixed_sibling_path_are_exact exercises this input representation directly
        text = "# Wave\nreview-evidence-source: events.jsonl\n\n## Objective\n"
        self.assertEqual(subject.parse_review_evidence_source(text), ("events.jsonl", ()))
        for malformed in (
            "review-evidence-source: `events.jsonl`",
            "review-evidence-source: other.jsonl",
            "review-evidence-source:  events.jsonl",
        ):
            _, errors = subject.parse_review_evidence_source(f"# Wave\n{malformed}\n\n## Objective\n")
            self.assertTrue(errors, malformed)
        wave = waves_dir("") / "1test sample" / RECORD
        self.assertEqual(
            subject.review_event_path(wave),
            waves_dir("") / "1test sample" / "events.jsonl",
        )
        with self.assertRaises(ValueError):
            subject.review_event_path(wave.parent / "chosen.jsonl")

    def test_external_validation_reads_events_not_projection(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            wave_dir = waves_dir(temp_dir) / "1test sample"
            wave_dir.mkdir(parents=True)
            projection = subject.empty_external_finding_synthesis_section()
            wave = wave_dir / RECORD
            wave.write_text(
                # component-fixture: test_external_validation_reads_events_not_projection exercises this input representation directly
                "# Wave\nreview-evidence-source: events.jsonl\n\n" + projection,
                encoding="utf-8",
            )
            (wave_dir / "events.jsonl").write_bytes(b"")
            result = subject.validate_external_review_evidence(wave)
            self.assertTrue(result.ok, result.errors)
            self.assertEqual(result.records, ())
            wave.write_text(
                # negative-fixture: test_external_validation_reads_events_not_projection deliberately supplies invalid or unreadable authority
                "# Wave\nreview-evidence-source: events.jsonl\n",
                encoding="utf-8",
            )
            missing = subject.validate_external_review_evidence(wave)
            self.assertFalse(missing.ok)
            self.assertEqual(missing.authority_errors, ())
            self.assertIn("Finding Synthesis", "\n".join(missing.projection_errors))
            wave.write_text(
                # component-fixture: test_external_validation_reads_events_not_projection exercises this input representation directly
                "# Wave\nreview-evidence-source: events.jsonl\n\n" + projection,
                encoding="utf-8",
            )
            stale = wave.read_text(encoding="utf-8").replace("0 records", "99 records")
            wave.write_text(stale, encoding="utf-8")
            self.assertTrue(subject.validate_external_review_evidence(wave).ok)
            (wave_dir / "events.jsonl").write_bytes(b"{}")
            self.assertIn(
                "final LF", "\n".join(subject.validate_external_review_evidence(wave).errors)
            )

    def test_declared_wave_must_not_retain_inline_marker_or_fence(self) -> None:
        """Negative guards (wave 1to78 census keeps): the retained-marker and
        retained-fence rejections are the live consumers of the module's
        marker and jsonl-fence patterns after the inline reader's deletion."""
        with tempfile.TemporaryDirectory() as temp_dir:
            wave_dir = waves_dir(temp_dir) / "1test sample"
            wave_dir.mkdir(parents=True)
            (wave_dir / "events.jsonl").write_bytes(b"")
            wave = wave_dir / RECORD
            projection = subject.empty_external_finding_synthesis_section()
            wave.write_text(
                # negative-fixture: test_declared_wave_must_not_retain_inline_marker_or_fence deliberately supplies invalid or unreadable authority
                "# Wave\nreview-evidence-source: events.jsonl\n"
                "review-evidence-protocol: 1\n\n" + projection,
                encoding="utf-8",
            )
            retained = subject.validate_external_review_evidence(wave)
            self.assertIn(
                "must not retain review-evidence-protocol",
                "\n".join(retained.errors),
            )
            # Header-only: a prose mention in a body section is not a marker.
            wave.write_text(
                # component-fixture: test_declared_wave_must_not_retain_inline_marker_or_fence exercises this input representation directly
                "# Wave\nreview-evidence-source: events.jsonl\n\n"
                + projection
                + "\n## Notes\n\nreview-evidence-protocol: 1\n",
                encoding="utf-8",
            )
            prose = subject.validate_external_review_evidence(wave)
            self.assertTrue(prose.ok, prose.errors)
            # Retained-fence rejection: an embedded jsonl fence inside the
            # projection is inline authority and fails closed.
            fenced = projection.replace(
                subject.FINDING_SYNTHESIS_MARKER_END,
                "```jsonl\n```\n" + subject.FINDING_SYNTHESIS_MARKER_END,
            )
            wave.write_text(
                # negative-fixture: test_declared_wave_must_not_retain_inline_marker_or_fence deliberately supplies invalid or unreadable authority
                "# Wave\nreview-evidence-source: events.jsonl\n\n" + fenced,
                encoding="utf-8",
            )
            embedded = subject.validate_external_review_evidence(wave)
            self.assertIn(
                "must not embed a jsonl authority",
                "\n".join(embedded.errors),
            )

    def test_undeclared_inline_marker_wave_fails_with_migration_path(self) -> None:
        """A 1.13-shaped wave (inline marker, inline fence, no declaration,
        no sibling ledger) fails closed with the actionable manual migration
        message and never silently reclassifies as legacy prose."""
        with tempfile.TemporaryDirectory() as temp_dir:
            wave_dir = waves_dir(temp_dir) / "1test sample"
            wave_dir.mkdir(parents=True)
            wave = wave_dir / RECORD
            wave.write_text(
                "# Wave\nreview-evidence-protocol: 1\n\n"
                "## Finding Synthesis\n\n"
                f"{subject.FINDING_SYNTHESIS_MARKER_BEGIN}\n"
                "```jsonl\n```\n"
                f"{subject.FINDING_SYNTHESIS_MARKER_END}\n",
                encoding="utf-8",
            )
            result = subject.validate_external_review_evidence(wave)
            self.assertFalse(result.ok)
            joined = "\n".join(result.errors)
            self.assertIn(
                # declaration-check: asserts the declaration contract; creates no lifecycle state
                "must declare `review-evidence-source: events.jsonl`", joined
            )
            self.assertIn("migrate manually", joined)
            self.assertIn("`events.jsonl` ledger", joined)

    def test_commented_projection_headings_preserve_the_visible_owned_region(self):
        hidden = "<!--\n## Finding Synthesis\n## Review Evidence\n-->\n"
        base = hidden + subject.empty_external_finding_synthesis_section().replace(
            subject.FINDING_SYNTHESIS_MARKER_BEGIN, hidden + subject.FINDING_SYNTHESIS_MARKER_BEGIN)
        projected = subject.render_review_evidence_projection(base, [synthesis()])
        self.assertEqual(projected.count(hidden), 2)
        self.assertIn("Machine review state — 1 findings", projected)
        status = subject.render_review_status_projection(projected + "\n## Review Evidence\n", [], [])
        self.assertEqual(status.count(hidden), 2)
        self.assertIn(subject.REVIEW_STATUS_MARKER_BEGIN, status)

    def test_external_projection_contains_no_inline_jsonl_authority(self) -> None:
        base = (
            # component-fixture: test_external_projection_contains_no_inline_jsonl_authority exercises this input representation directly
            "# Wave\nreview-evidence-source: events.jsonl\n\n"
            + subject.empty_external_finding_synthesis_section()
            + "\n## Notes\nkeep me\n"
        )
        rendered = subject.render_review_evidence_projection(base, [synthesis()])
        self.assertNotIn("```jsonl", rendered)
        self.assertIn("Machine review state — 1 findings", rendered)
        self.assertIn("## Notes\nkeep me", rendered)

    def test_external_projection_migrates_legacy_owned_markers(self) -> None:
        legacy = (
            # component-fixture: test_external_projection_migrates_legacy_owned_markers preserves historical representation as the compatibility subject
            "# Wave\nreview-evidence-source: events.jsonl\n\n"
            + subject.empty_external_finding_synthesis_section()
            .replace(
                "<!-- wave:finding-synthesis begin -->",
                "<!-- waveframework:finding-synthesis begin -->",
            )
            .replace(
                "<!-- wave:finding-synthesis end -->",
                "<!-- waveframework:finding-synthesis end -->",
            )
        )
        rendered = subject.render_review_evidence_projection(
            legacy, [synthesis()]
        )
        self.assertIn("<!-- wave:finding-synthesis begin -->", rendered)
        self.assertNotIn("waveframework:finding-synthesis", rendered)

    def test_external_projection_uses_plain_summary_without_html(self) -> None:
        """Wave 1tb4z: the external-ledger projection is plain markdown — the
        details wrapper collapsed nothing once records moved to events.jsonl."""
        base = (
            # component-fixture: test_external_projection_uses_plain_summary_without_html exercises this input representation directly
            "# Wave\nreview-evidence-source: events.jsonl\n\n"
            + subject.empty_external_finding_synthesis_section()
            + "\n## Notes\nkeep me\n"
        )
        rendered = subject.render_review_evidence_projection(base, [synthesis()])
        self.assertIn("*Machine review state — 1 findings", rendered)
        self.assertNotIn("<details", rendered)
        self.assertNotIn("<summary>", rendered)
        self.assertNotIn("wavefoundry-review-evidence", rendered)

    def test_legacy_bodyless_details_form_validates_without_rewrite(self) -> None:
        """Wave 1tb4z: an archived external projection in the retired
        details-wrapped form canonicalizes to the plain line, so the
        stale-projection equality holds without touching the file."""
        summary = subject.review_evidence_summary_line(())
        legacy = (
            # component-fixture: test_legacy_bodyless_details_form_validates_without_rewrite preserves historical representation as the compatibility subject
            "# Wave\nreview-evidence-source: events.jsonl\n\n"
            "## Finding Synthesis\n\n"
            "<!-- wave:finding-synthesis begin -->\n"
            f"{subject.review_evidence_human_table(())}\n\n"
            '<details class="wavefoundry-review-evidence">\n'
            f"<summary>{summary}</summary>\n"
            "</details>\n"
            "<!-- wave:finding-synthesis end -->\n"
        )
        canonical = subject.canonicalize_finding_synthesis_markers(legacy)
        self.assertNotIn("<details", canonical)
        self.assertIn(f"*{summary}*", canonical)
        expected = subject.render_review_evidence_projection(legacy, [])
        self.assertEqual(expected, canonical)

    def test_canonicalizer_never_collapses_bodied_inline_details(self) -> None:
        """An ARCHIVED inline-authority form keeps its details wrapper (it
        collapses a real JSONL body); only the class spelling normalizes.
        The literal fixture mirrors the 1.13-era on-disk shape — nothing in
        shipped code renders this form anymore (wave 1to78)."""
        inline = (
            "## Finding Synthesis\n\n"
            f"{subject.FINDING_SYNTHESIS_MARKER_BEGIN}\n"
            f"{subject.review_evidence_human_table(())}\n\n"
            '<details class="wavefoundry-review-evidence">\n'
            f"<summary>{subject.review_evidence_summary_line(())}</summary>\n\n"
            "```jsonl\n```\n"
            "</details>\n"
            f"{subject.FINDING_SYNTHESIS_MARKER_END}\n"
        )
        canonical = subject.canonicalize_finding_synthesis_markers(inline)
        self.assertIn('<details class="wave-review-evidence">', canonical)
        self.assertNotIn("wavefoundry-review-evidence", canonical)
        self.assertIn("```jsonl", canonical)
        self.assertIn("<summary>", canonical)

    def test_structured_identity_distinguishes_finding_and_lifecycle_variants(self) -> None:
        common = {
            "event": "finding",
            "actor": "qa|reviewer",
            "context_id": "context:one",
            "run_kind": "initial_delivery",
            "cycle": 0,
        }
        first = subject.derive_review_event_identity(
            "1test sample", {**common, "finding_id": "one|two"}
        )
        second = subject.derive_review_event_identity(
            "1test sample", {**common, "finding_id": "one", "context_id": "two|context:one"}
        )
        six = subject.derive_review_event_identity(
            "1testx sample", {**common, "finding_id": "one|two"}
        )
        self.assertNotEqual(first, second)
        self.assertEqual(first["wave_id"], "1test")
        self.assertEqual(six["wave_id"], "1testx")
        self.assertNotEqual(first, {**first, "finding_id": "other"})
        with self.assertRaises(ValueError):
            subject.derive_review_event_identity("1bad sample", {**common, "finding_id": "x"})

    def test_request_digest_normalizes_defaults_and_set_like_fields_only(self) -> None:
        base = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "ctx",
            "finding_id": "finding",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "source_lanes": ["security-reviewer", "qa-reviewer"],
            "review_boundaries_changed": ["trust_boundary_changed"],
            "adjacent_controls": ["first", "second"],
        }
        equivalent = {
            **base,
            "mode": "append",
            "fresh_context": False,
            "independent": False,
            "source_lanes": ["qa-reviewer", "security-reviewer", "qa-reviewer"],
            "execution_status": "executed",
            "probe_class": "local_safe",
            "authorization_status": "not_required",
            "safe_boundary": False,
            "unexecuted_remainder_prohibited": False,
            "universal_claim": False,
        }
        self.assertEqual(
            subject.review_event_request_digest(base),
            subject.review_event_request_digest(equivalent),
        )
        reordered_evidence = {**equivalent, "adjacent_controls": ["second", "first"]}
        self.assertNotEqual(
            subject.review_event_request_digest(base),
            subject.review_event_request_digest(reordered_evidence),
        )

    def test_new_bundles_have_leading_identity_but_migrated_rows_need_none(self) -> None:
        event = {
            "event": "run",
            "actor": "council-chair",
            "context_id": "retry-context",
            "run_kind": "initial_delivery",
            "cycle": 0,
        }
        rows, errors = subject.build_identified_review_event([], "1test sample", event)
        self.assertEqual(errors, ())
        self.assertIn("event_identity", rows[0])
        self.assertIn("request_digest", rows[0])
        self.assertEqual(subject.validate_review_evidence_records(rows), ())

        migrated, old_errors = subject.build_compact_review_event([], event)
        self.assertEqual(old_errors, ())
        self.assertNotIn("event_identity", migrated[0])
        self.assertEqual(subject.validate_review_evidence_records(migrated), ())
        broken = dict(rows[0])
        broken.pop("request_digest")
        self.assertIn(
            "must appear together",
            "\n".join(subject.validate_review_evidence_records([broken])),
        )

    def test_declared_wave_fails_closed_on_missing_or_damaged_authority(self) -> None:
        # Wave 1tomw (AC-2): the declared fixed sibling ledger is the sole
        # authority; missing, noncanonical, and declaration-tampered states
        # reject without consulting any receipt state or Git.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            wave = self.make_external_wave(root)
            original = wave.read_text(encoding="utf-8")
            self.assertTrue(subject.validate_external_review_evidence(wave).ok)

            (wave.parent / "events.jsonl").unlink()
            self.assertIn(
                "missing",
                "\n".join(subject.validate_external_review_evidence(wave).errors),
            )
            (wave.parent / "events.jsonl").write_bytes(b'{"a":1}\r\n')
            self.assertFalse(subject.validate_external_review_evidence(wave).ok)

            (wave.parent / "events.jsonl").write_bytes(b"")
            wave.write_text(
                original.replace("events.jsonl", "wrong.jsonl", 1), encoding="utf-8"
            )
            self.assertIn(
                "must be exactly",
                "\n".join(subject.validate_external_review_evidence(wave).errors),
            )

    def test_valid_older_ledger_rollback_is_not_locally_detectable(self) -> None:
        # Wave 1tomw (AC-9) negative control: restoring a complete OLDER but
        # internally valid ledger passes local structural validation — that is
        # the documented boundary (Git/backups are the optional history
        # authority), and this control prevents future overclaiming. The
        # damaged states in the companion test above remain rejected.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            event = {
                "event": "run",
                "actor": "council-chair",
                "context_id": "ctx",
                "run_kind": "initial_delivery",
                "cycle": 0,
            }
            rows, errors = subject.build_identified_review_event([], "1test sample", event)
            self.assertEqual(errors, ())
            wave = self.make_external_wave(root)
            older_ledger = (wave.parent / "events.jsonl").read_bytes()

            newer = subject.canonical_review_events_bytes(rows)
            (wave.parent / "events.jsonl").write_bytes(newer)
            self.assertTrue(subject.validate_external_review_evidence(wave).ok)

            # Roll the whole ledger back to the older valid state: local
            # validation accepts it — deliberately, with no receipt to notice.
            (wave.parent / "events.jsonl").write_bytes(older_ledger)
            result = subject.validate_external_review_evidence(wave)
            self.assertTrue(result.ok, "\n".join(result.errors))
            self.assertEqual(result.records, ())

    def test_publication_lock_is_reentrant_and_cross_process_exclusive(self) -> None:
        # Wave 1tomw (AC-3): same-thread nesting must not deadlock, and the
        # physical carrier keeps the stable 1.14+ pathname while another
        # process is blocked out for the duration of the hold.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with subject.project_state_publication_lock(root):
                with subject.project_state_publication_lock(root):
                    carrier = root / subject.PROJECT_STATE_PUBLICATION_LOCK_REL
                    self.assertTrue(carrier.exists())
                    self.assertEqual(
                        carrier.name, "review-evidence-adoptions.lock"
                    )
                    from runtime_lock import probe_runtime_lock

                    probe = probe_runtime_lock(carrier)
                    self.assertTrue(probe.held)
            probe = probe_runtime_lock(root / subject.PROJECT_STATE_PUBLICATION_LOCK_REL)
            self.assertFalse(probe.held)

    def test_automatic_publication_probe_fails_fast_when_lock_is_busy(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            context = multiprocessing.get_context("spawn")
            ready = context.Event()
            release = context.Event()
            holder = context.Process(
                target=_publication_lock_holder,
                args=(str(root), ready, release),
            )
            holder.start()
            try:
                self.assertTrue(ready.wait(5), "lock holder did not start")
                started = time.monotonic()
                with self.assertRaises(subject.ProjectPublicationUnavailable):
                    with subject.project_state_publication_lock(root, wait=False):
                        self.fail("busy automatic publisher entered the critical section")
                self.assertLess(time.monotonic() - started, 1.0)
            finally:
                release.set()
                holder.join(5)
                if holder.is_alive():
                    holder.terminate()
                    holder.join(5)
            self.assertEqual(holder.exitcode, 0)

    def test_automatic_publication_probe_fails_fast_on_same_process_thread(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            ready = threading.Event()
            release = threading.Event()

            def hold() -> None:
                with subject.project_state_publication_lock(root):
                    ready.set()
                    release.wait(5)

            holder = threading.Thread(target=hold)
            holder.start()
            try:
                self.assertTrue(ready.wait(2), "thread lock holder did not start")
                started = time.monotonic()
                with self.assertRaises(subject.ProjectPublicationUnavailable):
                    with subject.project_state_publication_lock(root, wait=False):
                        self.fail("busy automatic publisher entered the critical section")
                self.assertLess(time.monotonic() - started, 0.25)
            finally:
                release.set()
                holder.join(2)
            self.assertFalse(holder.is_alive())


class ReviewStatusProjectionTests(unittest.TestCase):
    def approval(self, key: str, *, actor: str | None = None) -> dict[str, object]:
        return executable_evidence(
            f"approval-{key}",
            f"approval:{key}",
            claim_kind="approval",
            actor=actor or ("council-chair" if key.startswith("wave-council-") else key),
            required_for_approval=True,
        )

    def test_signoff_keys_stay_distinct_even_when_actor_is_shared(self) -> None:
        rows = [
            self.approval("wave-council-readiness"),
            self.approval("wave-council-delivery"),
        ]
        states = {
            row["signoff_key"]: row["state"]
            for row in subject.review_status_rows(
                rows, ["wave-council-readiness", "wave-council-delivery"]
            )
        }
        self.assertEqual(
            states,
            {
                "wave-council-readiness": "approved",
                "wave-council-delivery": "approved",
            },
        )

    def test_valid_unrelated_review_append_preserves_existing_approvals(self) -> None:
        lanes = ["qa-reviewer", "code-reviewer", "wave-council-readiness"]
        rows = [self.approval(lane) for lane in lanes]
        before = subject.review_status_rows(rows, lanes)
        rows.extend(wave_records([review_run("later-empty-pass", candidates=[])]))
        self.assertFalse(subject.validate_review_evidence_records(rows))
        self.assertEqual(subject.review_status_rows(rows, lanes), before)
        self.assertEqual({row["state"] for row in before}, {"approved"})

    def test_pending_readiness_finding_withholds_readiness_approval(self) -> None:
        pending = synthesis(
            finding_id="plan-defect",
            contract_relevance="required_ac",
            supported_reachability=True,
            blocking_required_lanes=["code-reviewer"],
            approval_recheck_lanes=["wave-council-readiness"],
            optional_value="none",
        )
        derive(pending)
        rows = [self.approval("wave-council-readiness"), pending]
        [state] = subject.review_status_rows(rows, ["wave-council-readiness"])
        self.assertEqual(state["state"], "withheld")
        self.assertIn("plan-defect", state["why"])

    def test_readiness_approval_waits_for_every_current_finding_head(self) -> None:
        first = synthesis(
            "plan-first-0",
            finding_id="plan-first",
            contract_relevance="required_ac",
            supported_reachability=True,
            blocking_required_lanes=["code-reviewer"],
            approval_recheck_lanes=["wave-council-readiness"],
            optional_value="none",
        )
        second = synthesis(
            "plan-second-0",
            finding_id="plan-second",
            contract_relevance="required_ac",
            supported_reachability=True,
            blocking_required_lanes=["qa-reviewer"],
            approval_recheck_lanes=["wave-council-readiness"],
            optional_value="none",
        )
        derive(first)
        derive(second)
        first_done = synthesis(
            "plan-first-1",
            finding_id="plan-first",
            cycle=1,
            supersedes_record_id="plan-first-0",
            blocking_required_lanes=[],
            approval_recheck_lanes=["wave-council-readiness"],
            disposition="do_now",
            blocking=False,
            repair_execution_state="completed",
        )
        [still_withheld] = subject.review_status_rows(
            [first, second, first_done, self.approval("wave-council-readiness")],
            ["wave-council-readiness"],
        )
        self.assertEqual(still_withheld["state"], "withheld")
        self.assertIn("plan-second", still_withheld["why"])

        second_done = synthesis(
            "plan-second-1",
            finding_id="plan-second",
            cycle=1,
            supersedes_record_id="plan-second-0",
            blocking_required_lanes=[],
            approval_recheck_lanes=["wave-council-readiness"],
            disposition="do_now",
            blocking=False,
            repair_execution_state="completed",
        )
        [approved] = subject.review_status_rows(
            [first, second, first_done, second_done, self.approval("wave-council-readiness")],
            ["wave-council-readiness"],
        )
        self.assertEqual(approved["state"], "approved")

    def test_affected_repair_withholds_only_its_lane_and_names_recovery(self) -> None:
        rows = [
            self.approval("qa-reviewer"),
            self.approval("code-reviewer"),
            synthesis(
                "repair-1",
                cycle=1,
                finding_id="F-1",
                source_lanes=["qa-reviewer"],
                blocking_required_lanes=["qa-reviewer"],
                approval_recheck_lanes=["qa-reviewer"],
                disposition="do_now",
                blocking=True,
                repair_execution_state="completed",
            ),
        ]
        states = {
            row["signoff_key"]: row
            for row in subject.review_status_rows(
                rows, ["qa-reviewer", "code-reviewer"]
            )
        }
        self.assertEqual(states["qa-reviewer"]["state"], "withheld")
        self.assertIn("F-1", states["qa-reviewer"]["why"])
        self.assertIn("qa-reviewer", states["qa-reviewer"]["next_action"])
        self.assertEqual(states["code-reviewer"]["state"], "approved")

    def test_later_reapproval_restores_affected_lane(self) -> None:
        rows = [
            self.approval("qa-reviewer"),
            synthesis(
                "repair-1",
                cycle=1,
                finding_id="F-1",
                source_lanes=["qa-reviewer"],
                approval_recheck_lanes=["qa-reviewer"],
                disposition="do_now",
                blocking=True,
                repair_execution_state="completed",
            ),
            self.approval("qa-reviewer"),
        ]
        status = subject.review_status_rows(rows, ["qa-reviewer"])
        self.assertEqual(status[0]["state"], "approved")

    def test_nonblocking_current_finding_does_not_withhold_approval(self) -> None:
        rows = [
            self.approval("qa-reviewer"),
            synthesis(
                "nonblocking-1",
                cycle=1,
                finding_id="F-NONBLOCKING",
                source_lanes=["qa-reviewer"],
                approval_recheck_lanes=["qa-reviewer"],
                disposition="dont_do_later",
                blocking=False,
                repair_execution_state="not_required",
            ),
        ]
        status = subject.review_status_rows(rows, ["qa-reviewer"])
        self.assertEqual(status[0]["state"], "approved")
        self.assertNotIn("F-NONBLOCKING", status[0]["why"])

    def test_projection_replaces_generated_lines_but_preserves_human_prose(self) -> None:
        text = (
            "# Wave\n\n## Review Evidence\n\n"
            "- qa-reviewer: approved — old generated state\n"
            "- qa-reviewer was withdrawn during an exploratory review for context.\n"
            "- operator-signoff: <approved when operator confirms closure>\n\n"
            "## Dependencies\n\n- none\n"
        )
        rendered = subject.render_review_status_projection(
            text, [self.approval("qa-reviewer")], ["qa-reviewer", "operator-signoff"]
        )
        self.assertNotIn("old generated state", rendered)
        self.assertIn("withdrawn during an exploratory review", rendered)
        self.assertIn("<approved when operator confirms closure>", rendered)
        self.assertIn("| qa-reviewer | delivery | approved |", rendered)

    def test_malformed_or_duplicate_marker_fails_closed(self) -> None:
        text = (
            "# Wave\n\n## Review Evidence\n\n"
            f"{subject.REVIEW_STATUS_MARKER_BEGIN}\n"
            f"{subject.REVIEW_STATUS_MARKER_BEGIN}\n"
            f"{subject.REVIEW_STATUS_MARKER_END}\n"
        )
        with self.assertRaises(ValueError):
            subject.render_review_status_projection(text, [], ["operator-signoff"])

    def test_projection_size_is_bounded_by_current_heads_not_cycles(self) -> None:
        records: list[dict[str, object]] = []
        for cycle in range(100):
            records.append(
                synthesis(
                    f"repair-{cycle}",
                    cycle=cycle,
                    finding_id="F-1",
                    source_lanes=["qa-reviewer"],
                    approval_recheck_lanes=["qa-reviewer"],
                    disposition="do_now",
                    blocking=True,
                    repair_execution_state="completed",
                    supersedes_record_id=(
                        f"repair-{cycle - 1}" if cycle else None
                    ),
                )
            )
        table = subject.review_status_human_table(records, ["qa-reviewer"])
        self.assertLess(len(table), 700)
        self.assertIn("F-1", table)


class ReadinessDeliveryIsolationTests(unittest.TestCase):
    """207lx: the selected approval phase, not the lane name, owns isolation."""

    LANES = ("code-reviewer", "qa-reviewer", "architecture-reviewer",
             "security-reviewer", "custom-reviewer", subject.COUNCIL_READINESS_SIGNOFF_KEY)

    def fixture(self, origin="initial_delivery"):
        receipt = LapsedApprovalReasonTests._receipt("a" * 64, list(self.LANES))
        rows = [receipt]
        for phase in ("readiness", "delivery"):
            for key in self.LANES:
                rows.append(executable_evidence(
                    f"{phase}-{key}", f"approval:{key}", claim_kind="approval",
                    actor="council-chair" if subject.is_council_signoff_key(key) else key,
                    required_for_approval=True, approval_phase=phase,
                    policy_receipt_id=receipt["receipt_id"]))
        head = synthesis(contract_relevance="required_ac", supported_reachability=True,
                         optional_value="none", blocking_required_lanes=list(self.LANES),
                         approval_recheck_lanes=list(self.LANES))
        derive(head)
        if origin is not None:
            rows.append(review_run(kind=origin))
        rows.append(head)
        return rows

    def project(self, rows, phase):
        return subject.review_authority_projection(rows, self.LANES, approval_phase=phase)

    def test_table_shows_each_recorded_readiness_before_its_delivery(self):
        records = [row for row in self.fixture() if row.get("record_type") == "review_policy_receipt"
                   or row.get("approval_phase") == "readiness"]
        # Council and specialist approvals bind the same receipt.
        self.assertTrue(records[0].get("receipt_id"))
        table = subject.review_status_human_table(records, self.LANES)
        rows = [line.split("|")[1:4] for line in table.splitlines()[2:]]
        cells = [tuple(value.strip() for value in row) for row in rows]
        for key in self.LANES[:-1]:
            pos = cells.index((key, "readiness", "approved"))
            self.assertEqual(cells[pos + 1], (key, "delivery", "pending"))
        self.assertIn((self.LANES[-1], "readiness", "approved"), cells)
        self.assertEqual(len(cells), 2 * len(self.LANES) - 1)
        stale = LapsedApprovalReasonTests._receipt("b" * 64, list(self.LANES), current=records[0])
        records.append(stale)
        lines = subject.review_status_human_table(records, self.LANES).splitlines()
        for key in self.LANES[:-1]:
            self.assertTrue(any(line.startswith(f"| {key} | readiness | pending |") and
                                "approval binding is stale" in line for line in lines), lines)
        default = subject.review_status_rows(records, self.LANES)
        self.assertEqual(len(default), len(self.LANES))
        self.assertTrue(all("phase" not in row for row in default))

    def test_empty_status_block_has_five_columns_and_preserves_legacy_council_label(self):
        before = "# Wave\n\n## Review Evidence\n\n"
        begin, end = subject.REVIEW_STATUS_MARKER_BEGIN, subject.REVIEW_STATUS_MARKER_END
        projected = subject.render_review_status_projection(before, (), ())
        block = projected.split(begin, 1)[1].split(end, 1)[0].strip().splitlines()
        self.assertEqual(block, ["| Signoff | Phase | State | Why | Next action |",
                                 "| --- | --- | --- | --- | --- |", "| — | — | — | — | — |"])
        old = before + begin + "\n| Signoff | State | Why | Next action |\n| --- | --- | --- | --- |\n"
        old += "| wave-council-readiness | pending | old | old |\n" + end + "\n"
        new = subject.render_review_status_projection(old, (), [subject.COUNCIL_READINESS_SIGNOFF_KEY])
        self.assertIn("| wave-council-readiness | readiness | pending |", new)

    def test_delivery_origin_exempts_every_readiness_lane_but_not_delivery(self):
        rows = self.fixture()
        before = copy.deepcopy(rows)
        readiness = self.project(rows, "readiness")
        delivery = self.project(rows, "delivery")
        self.assertEqual({r["state"] for r in readiness["status_rows"]}, {"approved"})
        self.assertEqual({r["state"] for r in delivery["status_rows"]}, {"withheld"})
        self.assertEqual(readiness["finding_facts"][0]["affected_signoff_keys"], ())
        self.assertEqual(rows, before)
        # Mixed presentation retains council-readiness's phase and the others' delivery default.
        mixed = subject.review_authority_projection(rows, self.LANES)
        states = {r["signoff_key"]: r["state"] for r in mixed["status_rows"]}
        self.assertEqual(states.pop(subject.COUNCIL_READINESS_SIGNOFF_KEY), "approved")
        self.assertEqual(set(states.values()), {"withheld"})

    def test_readiness_and_unknown_origins_remain_conservative_despite_mutable_phase(self):
        for origin in ("readiness", None):
            with self.subTest(origin=origin):
                rows = self.fixture(origin)
                rows[-1]["phase"] = "delivery"
                rows.append(executable_evidence(rows[-1]["evidence_record_id"], "finding-1",
                                                phase="delivery"))
                self.assertEqual({r["state"] for r in self.project(rows, "readiness")["status_rows"]},
                                 {"withheld"})
        rows = self.fixture()
        rows[-1]["phase"] = "readiness"
        rows.append(executable_evidence(rows[-1]["evidence_record_id"], "finding-1", phase="readiness"))
        self.assertEqual({r["state"] for r in self.project(rows, "readiness")["status_rows"]}, {"approved"})

    def test_terminal_delivery_repair_requires_only_fresh_delivery_approval(self):
        rows = self.fixture()
        done = dict(rows[-1], record_id="repair-done", supersedes_record_id=rows[-1]["record_id"],
                    repair_execution_state="completed", blocking_required_lanes=[], cycle=1)
        rows.append(done)
        self.assertEqual({r["state"] for r in self.project(rows, "readiness")["status_rows"]}, {"approved"})
        self.assertEqual({r["state"] for r in self.project(rows, "delivery")["status_rows"]}, {"withheld"})
        for row in list(rows):
            if row.get("approval_phase") == "delivery":
                fresh = copy.deepcopy(row)
                fresh["evidence_record_id"] += "-after-repair"
                rows.append(fresh)
        self.assertEqual({r["state"] for r in self.project(rows, "delivery")["status_rows"]}, {"approved"})

    def test_legacy_council_aliases_and_operator_keep_phase_authority(self):
        rows = self.fixture()
        for alias, canonical in subject.LEGACY_COUNCIL_SIGNOFF_KEYS.items():
            if canonical != subject.COUNCIL_READINESS_SIGNOFF_KEY:
                continue
            with self.subTest(alias=alias):
                historical = copy.deepcopy(rows)
                for row in historical:
                    if row.get("claim_id") == f"approval:{canonical}":
                        row["claim_id"] = f"approval:{alias}"
                        row["verification_context"]["actor"] = subject.LEGACY_COUNCIL_ACTORS[0]
                projection = subject.review_authority_projection(historical, [alias])
                self.assertEqual(projection["status_rows"][0]["state"], "approved")
        operator = executable_evidence("operator-before", "approval:operator-signoff",
                                       claim_kind="approval", actor="operator",
                                       required_for_approval=True, approval_phase="delivery")
        rows.insert(1, operator)
        projection = subject.review_authority_projection(rows, ["operator-signoff"],
                                                        approval_phase="delivery")
        self.assertEqual(projection["status_rows"][0]["state"], "withheld")

    def test_delivery_exemption_does_not_launder_invalid_or_stale_readiness(self):
        for defect, expected in (("actor", "invalid"), ("independent", "invalid"),
                                 ("fresh_context", "invalid"), ("receipt", "stale")):
            with self.subTest(defect=defect):
                rows = self.fixture()
                approval = rows[1]
                if defect == "receipt":
                    approval["policy_receipt_id"] = "obsolete"
                elif defect == "actor":
                    approval["verification_context"]["actor"] = "implementer"
                else:
                    approval["verification_context"][defect] = False
                projection = self.project(rows, "readiness")
                fact = projection["approval_facts"][0]
                self.assertEqual(fact["approval_state"], expected)
                self.assertEqual(projection["status_rows"][0]["state"], "pending")

    def test_structured_approval_states_share_status_reason_and_remedy(self):
        for origin, expected in (("initial_delivery", "approved"), ("readiness", "withheld")):
            with self.subTest(origin=origin):
                projection = self.project(self.fixture(origin), "readiness")
                for fact, row in zip(projection["approval_facts"], projection["status_rows"]):
                    self.assertEqual(fact["approval_state"], expected)
                    self.assertEqual(fact["why"], row["why"])
                    self.assertEqual(fact["next_action"], row["next_action"])
                    if expected == "approved":
                        self.assertNotIn("finding-1", row["next_action"])
        absent = self.project([], "readiness")
        self.assertEqual({fact["approval_state"] for fact in absent["approval_facts"]}, {"absent"})


class LapsedApprovalReasonTests(unittest.TestCase):
    """1v0lz: a lapsed approval's reason names the failed conjunct.

    The pre-1v0lz code emitted one undifferentiated string for every invalid
    approval with a record present; receipt supersession (the routine cause)
    was reported as an actor/independence failure (the rare one).
    """

    LEGACY_MISATTRIBUTION = "approval evidence has invalid actor or independence"

    @staticmethod
    def _receipt(
        digest: str,
        required_lanes: list[str],
        current: dict[str, object] | None = None,
    ) -> dict[str, object]:
        semantic = {
            "schema_version": 1,
            "evaluator_version": 7,
            "policy_input_digest": digest,
            "delivery_mode": "targeted",
            "primer_depth": "standard",
            "council_seats": ["red-team"],
            "requested_lanes": [],
            "required_lanes": required_lanes,
            "delivery_council_required": False,
        }
        receipt, _appended = review_policy.build_policy_receipt(semantic, current)
        assert receipt is not None
        return receipt

    @staticmethod
    def _readiness_approval(receipt_id: str, **overrides: object) -> dict[str, object]:
        return executable_evidence(
            "approval-wave-council-readiness",
            "approval:wave-council-readiness",
            claim_kind="approval",
            actor="council-chair",
            required_for_approval=True,
            approval_phase="readiness",
            policy_receipt_id=receipt_id,
            **overrides,
        )

    def _single_row(
        self,
        rows: list[dict[str, object]],
        key: str,
        *,
        approval_phase: str | None = None,
    ) -> dict[str, object]:
        [row] = subject.review_status_rows(
            rows, [key], approval_phase=approval_phase
        )
        return row

    def test_selection_is_receipt_semantic_and_scopes_delivery_currency(self):
        ordinary = self._receipt("a" * 64, ["code-reviewer"])
        selection = {"paths": ["src/helper.py"], "change_id": "1abc-fix helper"}
        fields = {**ordinary, "council_seats": [], "small_change": {
            "effective_lane": "small", "selection": selection, "reasons": []
        }}
        del fields["receipt_id"]
        small, appended = review_policy.build_policy_receipt(fields, ordinary)
        self.assertTrue(appended)
        self.assertFalse(review_policy.validate_policy_receipt(small))
        self.assertNotEqual(small["receipt_id"], ordinary["receipt_id"])
        approval = executable_evidence(
            "ev-code", "approval:code-reviewer", claim_kind="approval", actor="code-reviewer",
            required_for_approval=True, approval_phase="delivery", small_change_impact="internal",
            small_change_content_digest="a" * 64,
        )
        def state(records):
            return self._single_row(records, "code-reviewer", approval_phase="delivery")["state"]
        self.assertEqual(state([ordinary, small, approval]), "approved")
        self.assertEqual(state([ordinary, approval, small]), "pending")
        for field in ("small_change_impact", "small_change_content_digest"):
            self.assertEqual(state([ordinary, small, {k: v for k, v in approval.items() if k != field}]), "pending")
        escalated, _ = review_policy.build_policy_receipt({
            **fields, "council_seats": ["red-team"], "small_change": {
                "effective_lane": "ordinary", "selection": selection, "reasons": ["external effect"],
            }
        }, small)
        self.assertEqual(state([ordinary, small, approval, escalated]), "pending")
        ordinary_approval = {k: v for k, v in approval.items() if not k.startswith("small_change_")}
        self.assertEqual(state([ordinary, small, approval, escalated, ordinary_approval]), "approved")

    def test_supersession_lapse_names_stale_binding_with_both_ids(self) -> None:
        first = self._receipt("a" * 64, ["code-reviewer"])
        second = self._receipt("b" * 64, ["qa-reviewer"], current=first)
        self.assertNotEqual(first["receipt_id"], second["receipt_id"])
        rows = [first, self._readiness_approval(str(first["receipt_id"])), second]
        row = self._single_row(
            rows, "wave-council-readiness", approval_phase="readiness"
        )
        self.assertEqual(row["state"], "pending")
        self.assertIn(str(first["receipt_id"]), row["why"])
        self.assertIn(str(second["receipt_id"]), row["why"])
        self.assertIn("stale", row["why"])
        self.assertNotIn(self.LEGACY_MISATTRIBUTION, row["why"])

    def test_no_current_receipt_edge_renders_pinned_id_with_marker(self) -> None:
        pinned = "review-policy-feedbeeffeedbeeffeed"
        rows = [self._readiness_approval(pinned)]
        row = self._single_row(
            rows, "wave-council-readiness", approval_phase="readiness"
        )
        self.assertEqual(row["state"], "pending")
        self.assertIn(pinned, row["why"])
        self.assertIn("no current receipt", row["why"])
        self.assertNotIn(self.LEGACY_MISATTRIBUTION, row["why"])

    def test_wrong_actor_names_recorded_and_expected(self) -> None:
        rows = [
            executable_evidence(
                "approval-qa-reviewer",
                "approval:qa-reviewer",
                claim_kind="approval",
                actor="implementer",
                required_for_approval=True,
            )
        ]
        row = self._single_row(rows, "qa-reviewer")
        self.assertEqual(row["state"], "pending")
        self.assertIn("invalid actor", row["why"])
        self.assertIn("implementer", row["why"])
        self.assertIn("qa-reviewer", row["why"])
        self.assertNotIn(self.LEGACY_MISATTRIBUTION, row["why"])

    def test_missing_independence_flags_name_their_cause(self) -> None:
        rows = [
            executable_evidence(
                "approval-qa-reviewer",
                "approval:qa-reviewer",
                claim_kind="approval",
                actor="qa-reviewer",
                independent=False,
                required_for_approval=True,
            )
        ]
        row = self._single_row(rows, "qa-reviewer")
        self.assertEqual(row["state"], "pending")
        self.assertIn("lacks independence", row["why"])
        self.assertIn("fresh_context", row["why"])
        self.assertNotIn(self.LEGACY_MISATTRIBUTION, row["why"])

    def test_malformed_verification_context_is_its_own_cause(self) -> None:
        record = executable_evidence(
            "approval-qa-reviewer",
            "approval:qa-reviewer",
            claim_kind="approval",
            required_for_approval=True,
        )
        record["verification_context"] = "not-a-mapping"
        row = self._single_row([record], "qa-reviewer")
        self.assertEqual(row["state"], "pending")
        self.assertIn("verification context", row["why"])
        self.assertNotIn(self.LEGACY_MISATTRIBUTION, row["why"])

    def test_causes_are_pairwise_distinguishable(self) -> None:
        first = self._receipt("a" * 64, ["code-reviewer"])
        second = self._receipt("b" * 64, ["qa-reviewer"], current=first)
        stale = self._single_row(
            [first, self._readiness_approval(str(first["receipt_id"])), second],
            "wave-council-readiness",
            approval_phase="readiness",
        )
        wrong_actor = self._single_row(
            [
                executable_evidence(
                    "approval-qa-reviewer",
                    "approval:qa-reviewer",
                    claim_kind="approval",
                    actor="implementer",
                    required_for_approval=True,
                )
            ],
            "qa-reviewer",
        )
        not_independent = self._single_row(
            [
                executable_evidence(
                    "approval-qa-reviewer",
                    "approval:qa-reviewer",
                    claim_kind="approval",
                    actor="qa-reviewer",
                    fresh_context=False,
                    required_for_approval=True,
                )
            ],
            "qa-reviewer",
        )
        reasons = {stale["why"], wrong_actor["why"], not_independent["why"]}
        self.assertEqual(len(reasons), 3)

    def test_validity_is_derivation_only(self) -> None:
        current = self._receipt("a" * 64, ["code-reviewer"])
        bound = self._readiness_approval(str(current["receipt_id"]))
        row = self._single_row(
            [current, bound], "wave-council-readiness", approval_phase="readiness"
        )
        self.assertEqual(row["state"], "approved")
        absent = self._single_row([], "qa-reviewer")
        self.assertEqual(absent["state"], "pending")
        self.assertEqual(absent["why"], "no current executed approval")

    def test_projection_markdown_carries_the_stale_binding_reason(self) -> None:
        first = self._receipt("a" * 64, ["code-reviewer"])
        second = self._receipt("b" * 64, ["qa-reviewer"], current=first)
        rows = [first, self._readiness_approval(str(first["receipt_id"])), second]
        table = subject.review_status_human_table(
            rows, ["wave-council-readiness"]
        )
        self.assertIn(str(first["receipt_id"]), table)
        self.assertIn(str(second["receipt_id"]), table)
        self.assertNotIn(self.LEGACY_MISATTRIBUTION, table)


class GuidedReviewAuthorityProjectionTests(unittest.TestCase):
    """1tvbs: one structured authority owns status facts and guided actions."""

    @staticmethod
    def _actionable_head(
        finding_id: str,
        *,
        run_id: str,
        cycle: int,
        lanes: list[str],
        supersedes: str | None = None,
    ) -> dict[str, object]:
        extra: dict[str, object] = {
            "validation_status": "real",
            "scope_relation": "admitted",
            "introduced_or_worsened_by_wave": True,
            "contract_relevance": "required_ac",
            "supported_reachability": True,
            "observable_impact": "material",
            "containment": "none",
            "blocking": True,
            "disposition": "do_now",
            "repair_execution_state": "pending",
            "source_lanes": ["code-reviewer", "qa-reviewer"],
            "blocking_required_lanes": lanes,
            "approval_recheck_lanes": ["code-reviewer", "qa-reviewer"],
        }
        if supersedes is not None:
            extra["supersedes_record_id"] = supersedes
        return synthesis(
            f"syn-{finding_id}-{cycle}",
            run_id=run_id,
            finding_id=finding_id,
            cycle=cycle,
            **extra,
        )

    def test_initial_and_repair_heads_emit_discriminated_actions(self):
        initial_run = review_run(
            "run-initial", kind="initial_delivery", candidates=["finding-a"]
        )
        initial_head = self._actionable_head(
            "finding-a", run_id="run-initial", cycle=0,
            lanes=["code-reviewer", "qa-reviewer"],
        )
        initial = subject.review_authority_projection(
            (initial_run, initial_head),
            ("code-reviewer", "qa-reviewer", "operator-signoff"),
            approval_phase="delivery",
        )
        action = initial["recommended_next_action"]
        self.assertEqual(action["action_kind"], "repair_start")
        self.assertEqual(action["actor_role"], "implementer")
        self.assertEqual(action["state_args"]["cycle"], 1)
        self.assertEqual(tuple(action), subject.REVIEW_ACTION_FIELDS)
        self.assertNotIn("judgment", action["state_args"])
        self.assertIn("judgment", action["required_caller_inputs"])

        repair_run = review_run(
            "run-repair", kind="repair_start", cycle=1,
            candidates=["finding-a"],
        )
        repair_head = self._actionable_head(
            "finding-a", run_id="run-repair", cycle=1,
            lanes=["code-reviewer", "qa-reviewer"],
            supersedes="syn-finding-a-0",
        )
        repaired = subject.review_authority_projection(
            (initial_run, initial_head, repair_run, repair_head),
            ("code-reviewer", "qa-reviewer", "operator-signoff"),
            approval_phase="delivery",
        )
        actions = repaired["next_actions"]
        self.assertEqual(
            [item["actor_role"] for item in actions],
            ["code-reviewer", "qa-reviewer"],
        )
        self.assertEqual(actions[0]["state_args"]["blocking_required_lanes"], ["qa-reviewer"])
        self.assertEqual(actions[1]["state_args"]["blocking_required_lanes"], ["code-reviewer"])
        self.assertEqual(actions[0]["legal_alternatives"], [actions[1]["action_id"]])
        self.assertEqual(actions[1]["legal_alternatives"], [actions[0]["action_id"]])

    def test_readiness_findings_stay_in_the_prepare_phase(self):
        readiness_run = review_run(
            "run-readiness", kind="readiness", candidates=["finding-ready"]
        )
        readiness_head = self._actionable_head(
            "finding-ready",
            run_id="run-readiness",
            cycle=0,
            lanes=["architecture-reviewer"],
        )
        projection = subject.review_authority_projection(
            (readiness_run, readiness_head),
            ("architecture-reviewer", "wave-council-readiness"),
            approval_phase="readiness",
        )
        action = projection["recommended_next_action"]
        self.assertEqual(projection["phase"], "readiness")
        self.assertEqual(action["phase"], "readiness")
        self.assertEqual(action["action_kind"], "repair_start")
        self.assertEqual(action["state_args"]["cycle"], 1)
        self.assertEqual(action["state_args"]["approval_recheck_lanes"], [
            "code-reviewer", "qa-reviewer"
        ])

    def test_approval_actions_wait_for_the_required_phase_run(self):
        cases = (
            (
                "readiness", "readiness",
                ("architecture-reviewer", "wave-council-readiness"),
            ),
            (
                "delivery", "initial_delivery",
                ("qa-reviewer", "operator-signoff"),
            ),
        )
        for phase, run_kind, signoff_keys in cases:
            with self.subTest(phase=phase):
                before_run = subject.review_authority_projection(
                    (), signoff_keys, approval_phase=phase,
                    required_run_kind=run_kind,
                )
                self.assertFalse(before_run["required_run_present"])
                self.assertEqual(before_run["next_actions"], ())
                self.assertIsNone(before_run["recommended_next_action"])

                after_run = subject.review_authority_projection(
                    (review_run(f"empty-{phase}", kind=run_kind, candidates=[]),),
                    signoff_keys, approval_phase=phase,
                    required_run_kind=run_kind,
                )
                self.assertTrue(after_run["required_run_present"])
                self.assertEqual(
                    [action["action_id"] for action in after_run["next_actions"]],
                    [f"approval:{key}" for key in signoff_keys],
                )

    def test_zero_lane_repair_has_source_reverification_and_no_withheld_approval(self):
        initial_run = review_run(
            "zero-initial", kind="initial_delivery", candidates=["zero-lane"]
        )
        initial_head = self._actionable_head(
            "zero-lane", run_id="zero-initial", cycle=0, lanes=[]
        )
        repair_run = review_run(
            "zero-repair", kind="repair_start", cycle=1, candidates=["zero-lane"]
        )
        repair_head = self._actionable_head(
            "zero-lane",
            run_id="zero-repair",
            cycle=1,
            lanes=[],
            supersedes="syn-zero-lane-0",
        )
        projection = subject.review_authority_projection(
            (initial_run, initial_head, repair_run, repair_head),
            ("code-reviewer", "qa-reviewer", "operator-signoff"),
            approval_phase="delivery",
            required_run_kind="initial_delivery",
        )
        self.assertEqual(
            [action["action_kind"] for action in projection["next_actions"]],
            ["reverification", "reverification"],
        )
        self.assertEqual(
            [action["actor_role"] for action in projection["next_actions"]],
            ["code-reviewer", "qa-reviewer"],
        )
        self.assertNotIn(
            "approval", {action["action_kind"] for action in projection["next_actions"]}
        )

    def test_zero_lane_implementer_source_never_self_reverifies(self):
        initial_run = review_run(
            "zero-initial", kind="initial_delivery", candidates=["zero-lane"]
        )
        initial_head = self._actionable_head(
            "zero-lane", run_id="zero-initial", cycle=0, lanes=[]
        )
        initial_head["source_lanes"] = ["implementer"]
        repair_run = review_run(
            "zero-repair", kind="repair_start", cycle=1, candidates=["zero-lane"]
        )
        repair_head = self._actionable_head(
            "zero-lane", run_id="zero-repair", cycle=1, lanes=[],
            supersedes="syn-zero-lane-0",
        )
        repair_head["source_lanes"] = ["implementer"]
        repair_evidence = executable_evidence(
            str(repair_head["evidence_record_id"]), "zero-lane",
            actor="implementer", fresh_context=False, independent=False,
        )
        projection = subject.review_authority_projection(
            (initial_run, initial_head, repair_run, repair_evidence, repair_head),
            ("operator-signoff",), approval_phase="delivery",
            required_run_kind="initial_delivery",
        )
        action = projection["recommended_next_action"]
        self.assertEqual(action["action_kind"], "reverification")
        self.assertEqual(action["actor_role"], "code-reviewer")

    def test_action_event_and_run_vocabularies_are_exact_and_mutation_sensitive(self):
        expected_events = ("approval", "finding", "run", "list")
        expected_runs = {
            "readiness", "initial_delivery", "repair_start", "reverification",
            "convergence_checkpoint",
        }
        expected_action_fields = (
            "action_id", "action_kind", "actor_role", "phase", "state_args",
            "required_caller_inputs", "input_schema_ref", "judgment_template",
            "blocking_constraint", "legal_alternatives", "reinspect_after_success",
        )
        self.assertEqual(subject.REVIEW_EVENT_TYPES, expected_events)
        self.assertEqual(subject.RUN_KINDS, expected_runs)
        self.assertEqual(subject.REVIEW_ACTION_FIELDS, expected_action_fields)
        self.assertEqual(
            subject.REVIEW_FINDING_CORE_JUDGMENT_FIELDS,
            (
                "validation_status", "scope_relation",
                "introduced_or_worsened_by_wave", "contract_relevance",
                "supported_reachability", "attacker_reachability",
                "authority_domain", "authority_delta", "observable_impact",
                "containment",
            ),
        )
        self.assertEqual(
            subject.REVIEW_FINDING_REPAIR_JUDGMENT_FIELDS,
            (
                "fix_risk", "optional_value", "repair_scope_bounded",
                "repair_safety", "benefit_vs_fix_risk", "rejection_basis",
            ),
        )
        self.assertEqual(
            subject.REVIEW_FINDING_REQUIRED_EVIDENCE_FIELDS,
            (
                "proposition", "failure_condition", "public_path",
                "command_or_fixture", "expected", "observed",
                "artifact_or_test_id", "limitations",
                "safety_and_authorization", "disposition_rationale",
            ),
        )
        self.assertEqual(
            subject.REVIEW_APPROVAL_REQUIRED_EVIDENCE_FIELDS,
            ("observed", "artifact_or_test_id"),
        )
        self.assertEqual(
            subject.REVIEW_ACTION_STATE_FIELDS,
            {
                "repair_start": (
                    "event", "finding_id", "run_kind", "cycle",
                    "source_lanes", "blocking_required_lanes",
                    "approval_recheck_lanes",
                ),
                "reverification": (
                    "event", "finding_id", "run_kind", "cycle",
                    "source_lanes", "blocking_required_lanes",
                    "approval_recheck_lanes",
                ),
                "operator_waiver": ("event", "finding_id", "run_kind", "cycle"),
                "approval": ("event", "signoff_key", "approval_phase"),
            },
        )
        self.assertEqual(
            subject.REVIEW_ACTION_CALLER_INPUTS,
            {
                "repair_start": (
                    "context_id", "judgment", "evidence", "integrity_checks",
                ),
                "reverification": (
                    "context_id", "judgment", "evidence", "integrity_checks",
                    "fresh_context", "independent",
                ),
                "operator_waiver": ("context_id", "evidence"),
                "approval": (
                    "context_id", "evidence", "integrity_checks",
                    "fresh_context", "independent",
                ),
            },
        )
        for action in (
            initial_action
            for initial_action in subject.review_authority_projection(
                (
                    review_run(
                        "registry-run", kind="initial_delivery",
                        candidates=["registry-finding"],
                    ),
                    self._actionable_head(
                        "registry-finding", run_id="registry-run", cycle=0,
                        lanes=["qa-reviewer"],
                    ),
                ),
                ("qa-reviewer",), approval_phase="delivery",
            )["next_actions"]
        ):
            self.assertEqual(
                tuple(action["state_args"]),
                subject.REVIEW_ACTION_STATE_FIELDS[action["action_kind"]],
            )
        with self.assertRaises(AssertionError):
            self.assertEqual((*subject.REVIEW_EVENT_TYPES, "compact_list"), expected_events)
        with self.assertRaises(AssertionError):
            self.assertEqual(subject.RUN_KINDS | {"guided_transition"}, expected_runs)
        with self.assertRaises(AssertionError):
            self.assertEqual((*subject.REVIEW_ACTION_FIELDS, "inferred_evidence"), expected_action_fields)

    def test_repair_start_cycle_uses_wave_global_progress(self):
        """Post-convergence findings join the legal wave-global cycle."""

        initial_run = review_run(
            "origin", kind="initial_delivery", candidates=["old", "new"]
        )
        old_initial = self._actionable_head(
            "old", run_id="origin", cycle=0, lanes=["qa-reviewer"]
        )
        new_initial = self._actionable_head(
            "new", run_id="origin", cycle=0, lanes=["qa-reviewer"]
        )

        def completed_cycle(cycle: int, supersedes: str):
            repair_run = review_run(
                f"repair-{cycle}", kind="repair_start", cycle=cycle,
                candidates=["old"],
            )
            repair_head = self._actionable_head(
                "old", run_id=f"repair-{cycle}", cycle=cycle,
                lanes=["qa-reviewer"], supersedes=supersedes,
            )
            verify_run = review_run(
                f"verify-{cycle}", kind="reverification", cycle=cycle,
                candidates=["old"],
            )
            verify_head = self._actionable_head(
                "old", run_id=f"verify-{cycle}", cycle=cycle,
                lanes=[], supersedes=f"syn-old-{cycle}",
            )
            verify_head["record_id"] = f"syn-old-{cycle}-done"
            verify_head["repair_execution_state"] = "completed"
            verify_evidence = executable_evidence(
                str(verify_head["evidence_record_id"]), "old",
                actor="qa-reviewer", fresh_context=True, independent=True,
            )
            return repair_run, repair_head, verify_run, verify_evidence, verify_head

        no_prior = subject.review_authority_projection(
            (initial_run, new_initial), ("qa-reviewer",),
            approval_phase="delivery",
        )
        self.assertEqual(
            next(
                action for action in no_prior["next_actions"]
                if action["state_args"].get("finding_id") == "new"
            )["state_args"]["cycle"],
            1,
        )

        cycle_one = completed_cycle(1, "syn-old-0")
        partial_rows = (
            initial_run, old_initial, new_initial,
            cycle_one[0], cycle_one[1],
        )
        partial = subject.review_authority_projection(
            partial_rows, ("qa-reviewer",), approval_phase="delivery"
        )
        self.assertEqual(
            next(
                action for action in partial["next_actions"]
                if action["state_args"].get("finding_id") == "new"
            )["state_args"]["cycle"],
            1,
        )

        completed_one_rows = (*partial_rows, *cycle_one[2:])
        completed_one = subject.review_authority_projection(
            completed_one_rows, ("qa-reviewer",), approval_phase="delivery"
        )
        self.assertEqual(
            next(
                action for action in completed_one["next_actions"]
                if action["state_args"].get("finding_id") == "new"
            )["state_args"]["cycle"],
            2,
        )

        cycle_two = completed_cycle(2, "syn-old-1-done")
        completed_two = subject.review_authority_projection(
            (*completed_one_rows, *cycle_two),
            ("qa-reviewer",), approval_phase="delivery",
        )
        self.assertEqual(
            next(
                action for action in completed_two["next_actions"]
                if action["state_args"].get("finding_id") == "new"
            )["state_args"]["cycle"],
            3,
        )

    def test_cap_reports_exact_named_totals_and_stable_prefix(self):
        records: list[dict[str, object]] = []
        for index in range(5):
            finding_id = f"finding-{index}"
            run_id = f"run-{index}"
            records.append(
                review_run(run_id, kind="repair_start", cycle=1, candidates=[finding_id])
            )
            records.append(
                self._actionable_head(
                    finding_id, run_id=run_id, cycle=1,
                    lanes=["qa-reviewer"],
                )
            )
        with patch.object(subject, "REVIEW_ACTION_CAP", 3):
            projection = subject.review_authority_projection(
                records, ("qa-reviewer",), approval_phase="delivery"
            )
        self.assertEqual(projection["total_current_actions"], 5)
        self.assertEqual(projection["returned_current_actions"], 3)
        self.assertEqual(projection["omitted_current_actions"], 2)
        self.assertTrue(projection["truncated"])
        self.assertEqual(
            [action["state_args"]["finding_id"] for action in projection["next_actions"]],
            ["finding-0", "finding-1", "finding-2"],
        )

    def test_cap_bounds_legal_alternatives_to_returned_actions(self):
        lanes = [f"lane-{index}" for index in range(8)]
        records = (
            review_run("many-lanes", kind="repair_start", cycle=1, candidates=["many"]),
            self._actionable_head(
                "many", run_id="many-lanes", cycle=1, lanes=lanes
            ),
        )
        with patch.object(subject, "REVIEW_ACTION_CAP", 5):
            projection = subject.review_authority_projection(
                records, (), approval_phase="delivery"
            )
        returned_ids = {
            action["action_id"] for action in projection["next_actions"]
        }
        self.assertEqual(projection["total_current_actions"], 8)
        self.assertEqual(projection["returned_current_actions"], 5)
        self.assertEqual(projection["omitted_current_actions"], 3)
        for action in projection["next_actions"]:
            self.assertTrue(set(action["legal_alternatives"]).issubset(returned_ids))
            self.assertEqual(len(action["legal_alternatives"]), 4)

    def test_legacy_status_rows_are_the_projection_presentation(self):
        records = (
            review_run("run-initial", kind="initial_delivery", candidates=["finding-a"]),
            self._actionable_head(
                "finding-a", run_id="run-initial", cycle=0,
                lanes=["qa-reviewer"],
            ),
        )
        projection = subject.review_authority_projection(
            records, ("qa-reviewer",), approval_phase="delivery"
        )
        self.assertEqual(
            subject.review_status_rows(
                records, ("qa-reviewer",), approval_phase="delivery"
            ),
            projection["status_rows"],
        )


class ReviewEvidenceLintIntegrationTests(unittest.TestCase):
    def test_external_ledger_symlink_is_rejected_as_authority(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            wave = waves_dir(root) / "1test unsafe-ledger" / RECORD
            wave.parent.mkdir(parents=True)
            wave.write_text(
                "# Wave\n\nStatus: implementing\n"
                # negative-fixture: test_external_ledger_symlink_is_rejected_as_authority deliberately supplies invalid or unreadable authority
                "review-evidence-source: events.jsonl\n\n"
                "## Review Evidence\n\n## Finding Synthesis\n\n",
                encoding="utf-8",
            )
            outside = root / "outside-events.jsonl"
            outside.write_bytes(b"")
            try:
                wave.parent.joinpath("events.jsonl").symlink_to(outside)
            except OSError as exc:
                self.skipTest(f"file symlinks unavailable: {exc}")

            result = subject.validate_external_review_evidence(wave)

            self.assertFalse(result.ok)
            self.assertIn("events.jsonl may not be a symlink", "\n".join(result.errors))

    def test_wave_docs_routes_marked_records_through_shared_validator(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            wave = waves_dir(root) / "1test integration" / RECORD
            wave.parent.mkdir(parents=True)
            wave.write_text(
                f"{vocabulary_profile.RECORD_TITLE}\n\n"
                "Owner: Engineering\nStatus: planned\nLast verified: 2026-07-14\n"
                # negative-fixture: test_wave_docs_routes_marked_records_through_shared_validator deliberately supplies invalid or unreadable authority
                "review-evidence-source: events.jsonl\n"
                f"{vocabulary_profile.ID_KEY}: `1test integration`\nTitle: Integration\n\n"
                "## Objective\n\nExercise lint routing.\n\n"
                f"{vocabulary_profile.MEMBER_HEADING}\n\n"
                "## Journal Watchpoints\n\n- test\n\n"
                "## Participants\n\n- Coordinator: test\n\n"
                + subject.empty_external_finding_synthesis_section(),
                encoding="utf-8",
            )
            (wave.parent / "events.jsonl").write_text("{not-json}\n", encoding="utf-8")
            errors = check_wave_docs(root)
            self.assertTrue(any("review evidence" in error and "invalid JSON" in error for error in errors), errors)

class RepairReverificationIndependenceTests(unittest.TestCase):
    """1tmb2: chain-aware repair/reverification independence at the append seam.

    Records are produced through the canonical compact producer
    (``build_compact_review_event``) rather than hand-written fixtures, so the
    chains match exactly what the tool appends.
    """

    @staticmethod
    def _judgment() -> dict[str, object]:
        return {
            "validation_status": "real",
            "scope_relation": "admitted",
            "introduced_or_worsened_by_wave": True,
            "contract_relevance": "required_ac",
            "supported_reachability": True,
            "attacker_reachability": False,
            "authority_domain": "none",
            "authority_delta": "none",
            "observable_impact": "material",
            "containment": "preventive",
        }

    @classmethod
    def _finding_event(cls, **overrides: object) -> dict[str, object]:
        event: dict[str, object] = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "ctx-review",
            "finding_id": "finding-1",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": cls._judgment(),
            "proposition": "finding-1 reproduces through the named path",
            "failure_condition": "public result differs from the contract",
            "public_path": "test public path",
            "command_or_fixture": "RepairReverificationIndependenceTests",
            "expected": "contract result",
            "observed": "contract violation observed",
            "artifact_or_test_id": "test:finding-1",
            "known_bad_detection_method": "focused injected old behavior",
            "limitations": "temporary local fixture only",
            "safety_and_authorization": "local disposable fixture; no external effects",
            "disposition_rationale": "real defect on a required AC; repair now",
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": ["qa-reviewer"],
            "approval_recheck_lanes": ["qa-reviewer"],
            "review_boundaries_changed": [],
            "fresh_context": True,
            "independent": True,
            "integrity_checks": integrity_checks(),
        }
        event.update(overrides)
        return event

    def _append(
        self, records: list[dict[str, object]], event: dict[str, object]
    ) -> list[dict[str, object]]:
        rows, errors = subject.build_compact_review_event(records, event)
        self.assertEqual(errors, (), "expected acceptance: " + "\n".join(errors))
        combined = [*records, *rows]
        record_errors = subject.validate_review_evidence_records(tuple(combined))
        self.assertEqual(record_errors, (), "\n".join(record_errors))
        return combined

    def _chain_through_repair_start(
        self,
        *,
        repair_actor: str = "implementer",
        repair_context: str = "ctx-repair",
    ) -> list[dict[str, object]]:
        records = self._append([], self._finding_event())
        return self._append(
            records,
            self._finding_event(
                actor=repair_actor,
                context_id=repair_context,
                run_kind="repair_start",
                cycle=1,
                observed="repair_start recorded before the mutation",
            ),
        )

    def _clearing_reverification(
        self, *, actor: str, context_id: str, fresh_context: bool = True
    ) -> dict[str, object]:
        return self._finding_event(
            actor=actor,
            context_id=context_id,
            run_kind="reverification",
            cycle=1,
            blocking_required_lanes=[],
            fresh_context=fresh_context,
            independent=True,
            observed="repair independently reverified through the original reproduction",
        )

    # ---- AC-1: same-context contradiction ----------------------------------

    def test_reverification_sharing_repair_context_with_fresh_claim_is_rejected(self) -> None:
        """AC-1 red test: a reverification that shares its chain's repair_start
        context while declaring fresh_context=true is self-contradictory and
        must append nothing."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-shared"
        )
        rows, errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(actor="qa-reviewer", context_id="ctx-shared"),
        )
        self.assertEqual(rows, (), "same-context fresh reverification must append nothing")
        joined = "\n".join(errors)
        self.assertIn("reverification_context_not_fresh", joined)
        # The prior synthesis head remains the current-state authority.
        head = subject.current_synthesis_heads(records)["finding-1"]
        self.assertEqual(head.get("repair_execution_state"), "pending")

    def test_same_context_on_another_finding_is_retained(self) -> None:
        """1ypy4: another finding's repair context is retained, not fresh."""
        records = self._append([], self._finding_event())
        records = self._append(records, self._finding_event(finding_id="finding-2"))
        records = self._append(
            records,
            self._finding_event(
                actor="implementer",
                context_id="ctx-finding-1",
                run_kind="repair_start",
                cycle=1,
                observed="repair_start recorded before the mutation",
            ),
        )
        records = self._append(
            records,
            self._finding_event(
                finding_id="finding-2",
                actor="implementer",
                context_id="ctx-shared",
                run_kind="repair_start",
                cycle=1,
                observed="repair_start recorded before the mutation",
            ),
        )
        rows, errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(actor="qa-reviewer", context_id="ctx-shared"),
        )
        self.assertEqual(rows, ())
        self.assertIn("review_context_retained", "\n".join(errors))

    def test_same_context_on_earlier_cycle_is_retained(self) -> None:
        """1ypy4: an earlier cycle's repair context is still retained."""
        records = self._chain_through_repair_start(repair_context="ctx-cycle1")
        records = self._append(
            records,
            self._clearing_reverification(actor="qa-reviewer", context_id="ctx-verify-1"),
        )
        records = self._append(
            records,
            self._finding_event(
                actor="implementer",
                context_id="ctx-cycle2",
                run_kind="repair_start",
                cycle=2,
                observed="repair_start recorded before the mutation",
            ),
        )
        event = self._finding_event(
            actor="qa-reviewer",
            context_id="ctx-cycle1",  # equals cycle 1's repair context only
            run_kind="reverification",
            cycle=2,
            blocking_required_lanes=[],
            observed="cycle 2 repair independently reverified",
        )
        rows, errors = subject.build_compact_review_event(records, event)
        self.assertEqual(rows, ())
        self.assertIn("review_context_retained", "\n".join(errors))

    # ---- AC-2: same-actor protocol policy ----------------------------------

    @staticmethod
    def _retained_approval(context_id, *, key="qa-reviewer", phase="delivery", receipt=None):
        return {
            "event": "approval", "actor": "council-chair" if key.startswith("wave-council") else key,
            "context_id": context_id, "signoff_key": key, "approval_phase": phase,
            "policy_receipt_id": receipt, "fresh_context": True, "independent": True,
            "observed": "reviewed current boundary", "artifact_or_test_id": "test:retained",
            "integrity_checks": integrity_checks(),
        }

    def _completed_repair(self):
        records = self._chain_through_repair_start()
        return self._append(records, self._clearing_reverification(
            actor="qa-reviewer", context_id="ctx-verifier"))

    def test_retained_approval_refuses_and_names_repair_evidence(self):
        records = self._completed_repair()
        rows, errors = subject.build_compact_review_event(records, self._retained_approval("ctx-repair"))
        self.assertEqual(rows, ())
        repair_id = next(row["evidence_record_id"] for row in records
                         if row.get("verification_context", {}).get("context_id") == "ctx-repair")
        self.assertIn("review_context_retained", " ".join(errors))
        self.assertIn(repair_id, " ".join(errors))
        self.assertIn("review_context_retained", subject.INDEPENDENCE_DIAGNOSTIC_CODES)

    def test_retained_approval_supersession_and_history(self):
        records = self._completed_repair()
        with patch.object(subject, "_retained_review_context_start", return_value=None):
            records = self._append(records, self._retained_approval("ctx-repair"))
        self.assertTrue(subject.repair_independence_violations(records))
        records = self._append(records, self._retained_approval("ctx-new"))
        self.assertEqual(subject.repair_independence_violations(records), ())
        summary = {row["context_id"]: row for row in subject.review_context_summary(records)}
        retained = summary["ctx-repair"]
        self.assertEqual(retained["row_count"], 2)
        self.assertEqual(retained["actors"], ["implementer", "qa-reviewer"])
        self.assertEqual((retained["first_kind"], retained["last_kind"]), ("repair_start", "approval"))
        self.assertTrue(retained["authored_finding"])
        self.assertTrue(retained["authored_repair_start"])
        self.assertTrue(retained["authored_approval"])
        self.assertFalse(retained["authored_reverification"])
        self.assertEqual(len(retained["retained_context_history"]), 1)
        self.assertFalse(retained["retained_context_history"][0]["current_authority"])

    def test_earlier_good_approval_does_not_supersede_later_retained_approval(self):
        records = self._append(self._completed_repair(), self._retained_approval("ctx-new"))
        with patch.object(subject, "_retained_review_context_start", return_value=None):
            records = self._append(records, self._retained_approval("ctx-repair"))
        self.assertTrue(subject.repair_independence_violations(records))

    def test_future_repair_does_not_retroactively_taint_approval(self):
        records = self._append([], self._retained_approval("ctx-later", key="architecture-reviewer"))
        records = self._append(records, self._finding_event())
        records = self._append(records, self._finding_event(
            actor="implementer", context_id="ctx-later", run_kind="repair_start", cycle=1))
        self.assertEqual(subject.repair_independence_violations(records), ())
        summary = subject.review_context_summary(records)
        self.assertFalse(summary[0]["retained_context_history"])

    def test_same_context_batch_approvals_remain_legal(self):
        records = self._append([], self._retained_approval("ctx-batch"))
        records = self._append(records, self._retained_approval("ctx-batch", key="code-reviewer"))
        self.assertEqual(subject.repair_independence_violations(records), ())
        self.assertEqual(subject.review_context_summary(records)[0]["row_count"], 2)

    def test_readiness_receipt_rotation_preserves_retained_audit_verdict(self):
        for context_id, expected_bad in (("ctx-fresh", False), ("ctx-repair", True)):
            with self.subTest(context=context_id):
                records = self._completed_repair()
                old = LapsedApprovalReasonTests._receipt("a" * 64, ["qa-reviewer"])
                records.append(old)
                event = self._retained_approval(context_id, phase="readiness", receipt=old["receipt_id"])
                with patch.object(subject, "_retained_review_context_start", return_value=None):
                    records = self._append(records, event)
                self.assertEqual(bool(subject.repair_independence_violations(records)), expected_bad)
                new = LapsedApprovalReasonTests._receipt("b" * 64, ["qa-reviewer"], old)
                records.append(new)
                # The old approval has lapsed; it is not current authority.
                self.assertEqual(subject.repair_independence_violations(records), ())
                event["policy_receipt_id"] = new["receipt_id"]
                with patch.object(subject, "_retained_review_context_start", return_value=None):
                    records = self._append(records, event)
                self.assertEqual(bool(subject.repair_independence_violations(records)), expected_bad)

    def test_approval_phases_have_independent_supersession(self):
        records = self._completed_repair()
        receipt = LapsedApprovalReasonTests._receipt("c" * 64, ["qa-reviewer"])
        records.append(receipt)
        with patch.object(subject, "_retained_review_context_start", return_value=None):
            records = self._append(records, self._retained_approval("ctx-repair"))
        records = self._append(records, self._retained_approval(
            "ctx-fresh", phase="readiness", receipt=receipt["receipt_id"]))
        self.assertTrue(subject.repair_independence_violations(records))
        records = self._append(records, self._retained_approval("ctx-delivery"))
        self.assertEqual(subject.repair_independence_violations(records), ())

    def test_cross_finding_retained_reverification_replacement_clears(self):
        records = self._chain_through_repair_start()
        records = self._append(records, self._finding_event(finding_id="finding-2"))
        records = self._append(records, self._finding_event(
            finding_id="finding-2", actor="implementer", context_id="ctx-other-repair",
            run_kind="repair_start", cycle=1))
        event = self._clearing_reverification(actor="qa-reviewer", context_id="ctx-repair")
        event["finding_id"] = "finding-2"
        with patch.object(subject, "_retained_review_context_start", return_value=None):
            records = self._append(records, event)
        self.assertTrue(subject.repair_independence_violations(records))
        records = self._append(records, self._clearing_reverification(
            actor="qa-reviewer", context_id="ctx-first-verifier"))
        records = self._append(records, self._finding_event(
            finding_id="finding-2", actor="implementer", context_id="ctx-next-repair",
            run_kind="repair_start", cycle=2, blocking_required_lanes=[]))
        event["context_id"] = "ctx-second-verifier"
        event["cycle"] = 2
        records = self._append(records, event)
        self.assertEqual(subject.repair_independence_violations(records), ())

    def test_nonfresh_cross_finding_reverification_is_not_retained(self):
        records = self._chain_through_repair_start()
        records = self._append(records, self._finding_event(finding_id="finding-2"))
        records = self._append(records, self._finding_event(
            finding_id="finding-2", actor="implementer", context_id="ctx-other-repair",
            run_kind="repair_start", cycle=1))
        event = self._finding_event(finding_id="finding-2", run_kind="reverification", cycle=1,
                                    actor="qa-reviewer", context_id="ctx-repair", fresh_context=False)
        records = self._append(records, event)
        self.assertEqual(subject.repair_independence_violations(records), ())

    def test_same_actor_reverification_is_rejected_as_protocol_policy(self) -> None:
        """AC-2 red test: actor equality with the resolving repair_start is
        rejected as protocol policy without claiming caller identity."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-repair"
        )
        rows, errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(actor="implementer", context_id="ctx-verify"),
        )
        self.assertEqual(rows, (), "same-actor reverification must append nothing")
        joined = "\n".join(errors)
        self.assertIn("reverification_actor_not_distinct", joined)
        self.assertIn("protocol policy", joined)
        self.assertIn("not proof", joined)
        self.assertIn("distinct acting role", joined)

    def test_same_actor_nonfresh_nonclearing_reverification_is_rejected(self) -> None:
        """AC-2 coverage (1to7k finding same-actor-nonfresh-rejection-untested):
        the actor policy does not depend on the freshness declaration.  A
        same-actor reverification from a distinct context is rejected with
        ``reverification_actor_not_distinct`` even when it honestly declares
        fresh_context=false and clears nothing (blocking_required_lanes
        unchanged) — the shape a mutation narrowing the actor check to
        fresh_context=true would wrongly accept."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-repair"
        )
        event = self._finding_event(
            actor="implementer",
            context_id="ctx-verify",
            run_kind="reverification",
            cycle=1,
            fresh_context=False,
            observed="same-actor non-fresh reverification attempt",
        )
        rows, errors = subject.build_compact_review_event(records, event)
        self.assertEqual(
            rows, (), "same-actor non-fresh non-clearing reverification must append nothing"
        )
        self.assertIn("reverification_actor_not_distinct", "\n".join(errors))
        # The prior chain stays the untouched current-state authority.
        record_errors = subject.validate_review_evidence_records(tuple(records))
        self.assertEqual(record_errors, (), "\n".join(record_errors))
        head = subject.current_synthesis_heads(records)["finding-1"]
        self.assertEqual(head.get("repair_execution_state"), "pending")

    def test_same_actor_same_context_nonfresh_reverification_is_rejected(self) -> None:
        """AC-2 coverage (1to7k finding
        same-actor-same-context-nonfresh-reverification-accepted): the actor
        policy fires whenever the higher-precedence fresh-context contradiction
        did not fire.  A same-actor reverification sharing its repair_start
        context and honestly declaring fresh_context=false must be rejected
        with ``reverification_actor_not_distinct`` and append nothing — not
        slip through the same-context/non-fresh early return."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-shared"
        )
        event = self._finding_event(
            actor="implementer",
            context_id="ctx-shared",
            run_kind="reverification",
            cycle=1,
            fresh_context=False,
            observed="same-actor same-context non-fresh reverification attempt",
        )
        rows, errors = subject.build_compact_review_event(records, event)
        self.assertEqual(
            rows,
            (),
            "same-actor same-context non-fresh reverification must append nothing",
        )
        self.assertIn("reverification_actor_not_distinct", "\n".join(errors))
        # The prior chain stays the untouched current-state authority.
        record_errors = subject.validate_review_evidence_records(tuple(records))
        self.assertEqual(record_errors, (), "\n".join(record_errors))
        head = subject.current_synthesis_heads(records)["finding-1"]
        self.assertEqual(head.get("repair_execution_state"), "pending")

    def test_same_actor_same_context_fresh_claim_returns_only_contradiction(self) -> None:
        """AC-2/AC-1 precedence control: when actor AND context both match and
        fresh_context=true, only the decidable same-context contradiction is
        returned — actor policy is evaluated only when the contradiction did
        not fire."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-shared"
        )
        rows, errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(actor="implementer", context_id="ctx-shared"),
        )
        self.assertEqual(rows, (), "contradictory reverification must append nothing")
        joined = "\n".join(errors)
        self.assertIn("reverification_context_not_fresh", joined)
        self.assertNotIn("reverification_actor_not_distinct", joined)

    def test_distinct_actor_same_context_nonfresh_reverification_passes_policy(self) -> None:
        """AC-2 quadrant control: a DISTINCT-actor reverification sharing the
        repair context while honestly declaring fresh_context=false passes the
        independence policies (it can never clear a lane — freshness gating
        lives elsewhere)."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-shared"
        )
        event = self._finding_event(
            actor="qa-reviewer",
            context_id="ctx-shared",
            run_kind="reverification",
            cycle=1,
            fresh_context=False,
            observed="distinct-actor same-context non-fresh reverification",
        )
        records = self._append(records, event)
        head = subject.current_synthesis_heads(records)["finding-1"]
        # Non-clearing: the blocking lane remains; the chain is not terminal.
        self.assertEqual(head.get("blocking_required_lanes"), ["qa-reviewer"])

    def test_distinct_role_and_context_reverification_succeeds(self) -> None:
        """AC-2 control, composing with the clearing-lane constraint: the
        implementer records repair_start and the blocking reviewer lane clears
        its own lane from a distinct context."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-repair"
        )
        records = self._append(
            records,
            self._clearing_reverification(actor="qa-reviewer", context_id="ctx-verify"),
        )
        head = subject.current_synthesis_heads(records)["finding-1"]
        self.assertEqual(head.get("repair_execution_state"), "completed")
        self.assertEqual(head.get("blocking_required_lanes"), [])

    # ---- 1tsyx AC-6: unresolved anchors fail closed ----------------------

    def test_anchorless_reverification_is_rejected_at_append(self) -> None:
        """A prior finding is not itself an independence anchor.

        This deliberately omits the cycle-1 repair_start while retaining the
        initial finding synthesis, so the compact producer reaches the
        independence check instead of the unrelated "earlier finding" guard.
        Pre-1tsyx code returned rows and no errors here.
        """
        records = self._append([], self._finding_event())
        rows, errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(
                actor="qa-reviewer", context_id="ctx-anchorless"
            ),
        )
        self.assertEqual(rows, (), "an anchorless reverification must append nothing")
        self.assertIn("reverification_anchor_unresolved", "\n".join(errors))

    def test_anchorless_reverification_is_rejected_by_close_audit(self) -> None:
        """The close-time backstop rejects an older-code anchorless chain."""
        records = self._append([], self._finding_event())
        # Simulate only the older append-time defect while keeping the
        # canonical producer and complete current schema.  This remains
        # load-bearing after the append guard is repaired: the local patch
        # admits the historical shape so the independent close audit still
        # has something real to reject.
        with patch.object(subject, "_reverification_independence_defect", return_value=None):
            rows, errors = subject.build_compact_review_event(
                records,
                self._clearing_reverification(
                    actor="qa-reviewer", context_id="ctx-anchorless"
                ),
            )
        self.assertEqual(errors, (), errors)
        self.assertTrue(rows, "older-code simulation must actually append the bad chain")
        violations = subject.repair_independence_violations([*records, *rows])
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("anchor", violations[0].casefold())

    def test_cycle_mismatched_repair_start_is_not_an_anchor(self) -> None:
        """The join key is (finding_id, cycle), not finding_id alone."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-cycle-1"
        )
        event = self._finding_event(
            actor="qa-reviewer",
            context_id="ctx-cycle-2-verify",
            run_kind="reverification",
            cycle=2,
            blocking_required_lanes=[],
            observed="cycle 2 reverification without a cycle 2 repair_start",
        )
        rows, errors = subject.build_compact_review_event(records, event)
        self.assertEqual(rows, (), "cycle 1 must not anchor a cycle 2 reverification")
        self.assertIn("reverification_anchor_unresolved", "\n".join(errors))

    def test_canonical_repair_producer_always_writes_resolvable_anchor(self) -> None:
        """Green control: normal compact repair production is not blocked."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-canonical-repair"
        )
        anchor = subject._resolving_repair_start_context(records, "finding-1", 1)
        self.assertIsNotNone(anchor)
        self.assertEqual(anchor.get("actor"), "implementer")
        self.assertEqual(anchor.get("context_id"), "ctx-canonical-repair")
        rows, errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(
                actor="qa-reviewer", context_id="ctx-canonical-verify"
            ),
        )
        self.assertFalse(errors, errors)
        self.assertTrue(rows)

    def test_waiver_fields_do_not_bypass_independence_policies(self) -> None:
        """AC-2: the broad repair waiver has different semantics and must not
        become an independence bypass."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-repair"
        )
        event = self._clearing_reverification(actor="implementer", context_id="ctx-verify")
        event.update(
            {
                "waiver_id": "waiver-1",
                "waiver_scope": "finding-1",
                "waiver_reason": "attempted bypass",
                "waiver_risk": "low",
            }
        )
        rows, errors = subject.build_compact_review_event(records, event)
        self.assertEqual(rows, ())
        self.assertIn("reverification_actor_not_distinct", "\n".join(errors))

    def test_context_contradiction_takes_precedence_over_actor_policy(self) -> None:
        """Requirement 3: when both match, only the decidable same-context
        contradiction is returned."""
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-shared"
        )
        rows, errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(actor="implementer", context_id="ctx-shared"),
        )
        self.assertEqual(rows, ())
        joined = "\n".join(errors)
        self.assertIn("reverification_context_not_fresh", joined)
        self.assertNotIn("reverification_actor_not_distinct", joined)

    # ---- AC-4: close-time audit over older-code chains ---------------------

    def _older_code_chain(self, *, same_context: bool) -> list[dict[str, object]]:
        """Simulate a chain appended by older code (no append-time check).

        Built through the canonical producer with distinct roles, then the
        repair_start evidence's verification context is edited to collide the
        actor (or context) — the shape old code accepted.  Generic validation
        must remain green over these records (Requirement 4).
        """
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-repair"
        )
        records = self._append(
            records,
            self._clearing_reverification(actor="qa-reviewer", context_id="ctx-verify"),
        )
        for record in records:
            context = record.get("verification_context")
            if (
                isinstance(context, dict)
                and context.get("actor") == "implementer"
                and context.get("context_id") == "ctx-repair"
            ):
                if same_context:
                    context["context_id"] = "ctx-verify"
                else:
                    context["actor"] = "qa-reviewer"
        record_errors = subject.validate_review_evidence_records(tuple(records))
        self.assertEqual(record_errors, (), "\n".join(record_errors))
        return records

    def test_close_audit_flags_latest_same_actor_chain(self) -> None:
        records = self._older_code_chain(same_context=False)
        violations = subject.repair_independence_violations(records)
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("finding-1", violations[0])
        self.assertIn("repair_start", violations[0])

    def test_close_audit_flags_latest_same_context_chain(self) -> None:
        records = self._older_code_chain(same_context=True)
        violations = subject.repair_independence_violations(records)
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("finding-1", violations[0])
        self.assertIn("context", violations[0])

    def test_close_audit_clears_after_next_cycle_recovery(self) -> None:
        """AC-4 recovery: repair_start at the next cycle plus a distinct-role
        and distinct-context reverification supersedes the invalid terminal
        chain and clears the audit."""
        records = self._older_code_chain(same_context=False)
        self.assertTrue(subject.repair_independence_violations(records))
        records = self._append(
            records,
            self._finding_event(
                actor="implementer",
                context_id="ctx-recovery-repair",
                run_kind="repair_start",
                cycle=2,
                observed="recovery repair_start recorded before the mutation",
            ),
        )
        records = self._append(
            records,
            self._finding_event(
                actor="qa-reviewer",
                context_id="ctx-recovery-verify",
                run_kind="reverification",
                cycle=2,
                blocking_required_lanes=[],
                observed="recovery reverification by a distinct role and context",
            ),
        )
        self.assertEqual(subject.repair_independence_violations(records), ())

    def test_close_audit_accepts_clean_chain(self) -> None:
        records = self._chain_through_repair_start()
        records = self._append(
            records,
            self._clearing_reverification(actor="qa-reviewer", context_id="ctx-verify"),
        )
        self.assertEqual(subject.repair_independence_violations(records), ())

    # ---- AC-6: seed prose pinned against validator behavior ----------------

    def test_seed_enforced_versus_declared_split_is_pinned_to_validator_behavior(self) -> None:
        """AC-6: the seed states which independence properties are enforced
        and which stay declared, using the validator's exact diagnostic
        codes, and this test proves the validator actually emits them — so a
        change to either side breaks the pin."""
        seed = (SCRIPTS_ROOT.parent / "seeds" / "209-agent-harness-core.prompt.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Enforced versus declared independence", seed)
        for code in (
            subject.REVERIFICATION_CONTEXT_NOT_FRESH,
            subject.REVERIFICATION_ACTOR_NOT_DISTINCT,
            subject.REVIEW_EVIDENCE_INDEPENDENCE_INVALID,
        ):
            self.assertIn(f"`{code}`", seed)
        # The declared-limit claims a reader must not over-read.
        self.assertIn("sees strings, not callers", seed)
        self.assertIn("never proof of shared caller identity", seed)
        self.assertIn("cannot be authenticated in-process", seed)
        # Behavioral half of the pin: the codes the seed names are exactly
        # the leading tokens of the validator's rejections.
        records = self._chain_through_repair_start(
            repair_actor="implementer", repair_context="ctx-shared"
        )
        _rows, context_errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(actor="implementer", context_id="ctx-shared"),
        )
        self.assertTrue(
            context_errors
            and context_errors[0].startswith(
                f"{subject.REVERIFICATION_CONTEXT_NOT_FRESH}: "
            ),
            context_errors,
        )
        _rows, actor_errors = subject.build_compact_review_event(
            records,
            self._clearing_reverification(actor="implementer", context_id="ctx-distinct"),
        )
        self.assertTrue(
            actor_errors
            and actor_errors[0].startswith(
                f"{subject.REVERIFICATION_ACTOR_NOT_DISTINCT}: "
            ),
            actor_errors,
        )
        # QA seed carries the obligation with the same vocabulary.
        qa_seed = (SCRIPTS_ROOT.parent / "seeds" / "239-qa-reviewer.prompt.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(f"`{subject.REVERIFICATION_ACTOR_NOT_DISTINCT}`", qa_seed)
        self.assertIn("without claiming caller identity", qa_seed)

    def test_guided_reverification_template_writes_while_softening_is_refused(self):
        """1ug68 AC-1: paired positive control and the real RED case.

        (a) is GREEN on the pre-change tree and must stay green: the guided
        action's own `state_args` plus the finding's original judgment write
        cleanly. It is asserted first precisely so (b) cannot be mistaken for a
        test that could never have failed.

        (b) is the observed failure: the same `state_args` with a SOFTENED
        judgment, the natural "it is repaired now" move. It must stay refused,
        and the refusal must name the coupling and point at `judgment_template`
        rather than only naming the field.
        """

        # Two blocking lanes, which is wave 1uhcb's actual shape. With only one
        # lane the reverification empties the list, so the retention rule cannot
        # fire and a softened judgment would legitimately terminalize the
        # finding as not_issue; the coupling is only reachable while a lane
        # remains outstanding.
        both = ["code-reviewer", "qa-reviewer"]
        records = self._append(
            [], self._finding_event(source_lanes=both, blocking_required_lanes=both)
        )
        records = self._append(
            records,
            self._finding_event(
                actor="implementer", context_id="ctx-repair", run_kind="repair_start",
                cycle=1, source_lanes=both, blocking_required_lanes=both,
                observed="repair_start recorded before the mutation",
            ),
        )
        projection = subject.review_authority_projection(
            records, (*both, "operator-signoff"), approval_phase="delivery"
        )
        action = next(
            a for a in projection["next_actions"]
            if a["action_kind"] == "reverification"
            and a["actor_role"] == "code-reviewer"
        )
        self.assertEqual(
            action["state_args"]["blocking_required_lanes"], ["qa-reviewer"],
            "code-reviewer clears only itself, leaving qa-reviewer outstanding",
        )
        self.assertEqual(action["input_schema_ref"], "review_event_inputs")
        self.assertEqual(
            action["blocking_constraint"]["must_derive_blocking"], True,
            "the action must state that its lanes require a blocking judgment",
        )
        template = action["judgment_template"]
        self.assertEqual(
            template["validation_status"], "real",
            "the template must carry the finding's ORIGINAL judgment",
        )

        def event_with(judgment: dict[str, object]) -> dict[str, object]:
            return self._finding_event(
                actor="code-reviewer",
                context_id="ctx-reverify-paired",
                run_kind="reverification",
                cycle=1,
                judgment=judgment,
                source_lanes=both,
                blocking_required_lanes=list(
                    action["state_args"]["blocking_required_lanes"]
                ),
                observed="repair reverified from the guided action",
            )

        def build_and_validate(judgment: dict[str, object]) -> tuple[str, ...]:
            """Produce, then validate the resulting ledger.

            The coupling is enforced by `validate_review_evidence_records`, not
            by the compact producer, so a test that stops at
            `build_compact_review_event` would see the softened judgment
            "succeed" and prove nothing.
            """

            rows, errors = subject.build_compact_review_event(
                records, event_with(judgment)
            )
            if errors:
                return tuple(errors)
            return tuple(
                subject.validate_review_evidence_records(tuple([*records, *rows]))
            )

        # (a) positive control: the template writes and validates cleanly.
        errors = build_and_validate(dict(template))
        self.assertEqual(errors, (), "guided template must write: " + "\n".join(errors))

        # (b) softening the judgment is still refused, now with the coupling named.
        softened = dict(template)
        softened["validation_status"] = "conforming"
        softened_errors = build_and_validate(softened)
        self.assertTrue(softened_errors, "a softened judgment must not write")
        joined = "\n".join(softened_errors)
        self.assertIn("blocking_required_lanes", joined)
        self.assertIn("judgment_template", joined)
        self.assertIn("DERIVED", joined)


@default_profile_only("a census of this repository's own closed wave records, which are written in the default profile")
class RealCorpusRegressionTests(unittest.TestCase):
    """1tmb2 AC-5: executed over the real corpus, not a fixture.

    The fixtures elsewhere in this file were written by the same model that
    wrote the validator; the repository's own closed ledgers are the only
    oracle they cannot substitute for.  On installed targets without a wave
    corpus the test skips.
    """

    REPO_ROOT = SCRIPTS_ROOT.parents[2]

    def _corpus(self) -> list[Path]:
        waves_dir = self.REPO_ROOT / "docs" / "waves"
        if not waves_dir.is_dir():
            return []
        return sorted(
            wave_md.parent
            for wave_md in waves_dir.glob("*/wave.md")
            if (wave_md.parent / "events.jsonl").is_file()
        )

    def test_every_real_ledger_still_validates_and_no_sealed_wave_changes_state(self) -> None:
        corpus = self._corpus()
        if not corpus:
            self.skipTest("no real wave corpus in this checkout")
        for wave_dir in corpus:
            wave_md = wave_dir / "wave.md"
            events = wave_dir / "events.jsonl"
            before = (wave_md.read_bytes(), events.read_bytes())
            result = subject.validate_external_review_evidence(wave_md)
            self.assertTrue(
                result.ok, f"{wave_dir.name}: " + "\n".join(result.errors)
            )
            self.assertEqual(
                (wave_md.read_bytes(), events.read_bytes()),
                before,
                f"{wave_dir.name}: validation must not change sealed state",
            )

    def test_known_closed_archives_with_historical_chains_stay_passing(self) -> None:
        """The two known archive classes (same-actor chains, same-context
        contradictions) remain readable and passing while closed; the audit
        function would flag their latest chains only if explicitly reopened."""
        corpus = {wave_dir.name: wave_dir for wave_dir in self._corpus()}
        known = [name for name in corpus if name.split()[0] in {"1skt1", "1slep"}]
        if not known:
            self.skipTest("known historical archives not present in this checkout")
        for name in known:
            wave_md = corpus[name] / "wave.md"
            text = wave_md.read_text(encoding="utf-8")
            self.assertRegex(text, r"(?mi)^Status:\s*closed\s*$")
            result = subject.validate_external_review_evidence(wave_md)
            self.assertTrue(result.ok, f"{name}: " + "\n".join(result.errors))
            self.assertTrue(
                subject.repair_independence_violations(result.records),
                f"{name}: expected the latest chains to carry the historical "
                "independence defect the forward audit would flag on reopen",
            )


class ReviewAuthorityFacadeTests(unittest.TestCase):
    """Wave 1to78: the single authority-resolution facade for gate reads.

    Typed branch (declared waves) derives exclusively from events.jsonl via the
    ``review_status_rows`` chronology; the legacy prose branch preserves the
    historical parsing that used to live in server_impl.py.
    """

    @staticmethod
    def _approval(signoff_key: str, actor: str, *, fresh: bool = True, independent: bool = True) -> dict:
        return {
            "record_type": "executable_evidence",
            "evidence_record_id": f"approval-{signoff_key}",
            "claim_id": f"approval:{signoff_key}",
            "claim_kind": "approval",
            "required_for_approval": True,
            "phase": "delivery",
            "execution_status": "executed",
            "verification_context": {
                "actor": actor,
                "context_id": f"ctx-{signoff_key}",
                "fresh_context": fresh,
                "independent": independent,
            },
        }

    @staticmethod
    def _head(finding_id: str, **overrides: object) -> dict:
        head: dict = {
            "record_type": "finding_synthesis",
            "finding_id": finding_id,
            "validation_status": "real",
            "disposition": "do_now",
            "authority_delta": "none",
            "observable_impact": "none",
        }
        head.update(overrides)
        return head

    def test_dispatch_on_declaration(self):
        legacy = subject.resolve_review_authority(None, None, wave_text="# Wave Record\n")
        self.assertFalse(legacy.typed)
        declared = subject.resolve_review_authority(
            # component-fixture: test_dispatch_on_declaration exercises this input representation directly
            None, None, wave_text="# Wave Record\n\nreview-evidence-source: events.jsonl\n"
        )
        self.assertTrue(declared.typed)
        self.assertEqual(declared.records, ())

    def test_malformed_declaration_fails_closed_as_typed(self):
        malformed = subject.resolve_review_authority(
            None, None, wave_text="# Wave Record\n\nreview-evidence-source: wrong.jsonl\n"
        )
        self.assertTrue(malformed.typed)
        self.assertFalse(malformed.signoff_current("operator-signoff"))
        self.assertFalse(malformed.evidence_present())

    def test_typed_signoff_requires_exact_actor_and_ignores_prose(self):
        wave_text = (
            # component-fixture: test_typed_signoff_requires_exact_actor_and_ignores_prose exercises this input representation directly
            "# Wave Record\n\nreview-evidence-source: events.jsonl\n\n"
            "## Review Evidence\n\n- qa-reviewer: approved\n- operator-signoff: approved\n"
        )
        authority = subject.ReviewAuthority(
            typed=True,
            wave_text=wave_text,
            records=(self._approval("qa-reviewer", "qa-reviewer"),),
        )
        self.assertTrue(authority.signoff_current("qa-reviewer"))
        # prose operator-signoff line is narrative: no typed record, no approval
        self.assertFalse(authority.operator_signoff_present())
        forged = subject.ReviewAuthority(
            typed=True,
            wave_text=wave_text,
            records=(self._approval("qa-reviewer", "code-reviewer"),),
        )
        self.assertFalse(forged.signoff_current("qa-reviewer"))

    def test_legacy_reviewer_prose_never_authorizes(self):
        for lane, prose in (
            ("qa-reviewer", "qa-reviewer has not approved"),
            ("qa-reviewer", "qa-reviewer approval pending; checks passed earlier"),
            ("qa-reviewer", "qa-reviewer might approve after acceptance"),
            ("qa-reviewer", "qa-reviewer completed the review"),
            ("acceptance-reviewer", "acceptance-reviewer has no verdict"),
            ("signoff-reviewer", "signoff-reviewer pending"),
        ):
            for authorization in (None, False, True):
                with self.subTest(lane=lane, prose=prose, authorization=authorization):
                    self.assertFalse(subject.lane_has_signoff_in_evidence(
                        prose, lane, authorization=authorization))

    def test_legacy_explicit_states_keep_last_state_and_table_precedence(self):
        lane = "qa-reviewer"
        for state in ("approved", "passed", "complete"):
            self.assertTrue(subject.lane_has_signoff_in_evidence(f"- **{lane}**: {state}; current check", lane))
        for state in ("not approved", "pending", "blocked because checks passed", "rejected", "withdrawn", "<approved>", "approval pending"):
            self.assertFalse(subject.lane_has_signoff_in_evidence(
                f"{lane}: approved\n{lane}: {state}\n{lane}(superseded): approved", lane))
        self.assertTrue(subject.lane_has_signoff_in_evidence(f"{lane}: pending\n{lane}: approved", lane))
        self.assertFalse(subject.lane_has_signoff_in_evidence(f"| {lane} | pending |\n{lane}: approved", lane))
        self.assertTrue(subject.lane_has_signoff_in_evidence(f"| {lane} | approved |\n{lane}: pending", lane))
        self.assertFalse(subject.lane_has_signoff_in_evidence(f"{lane}-notes: approved", lane))

    def test_legacy_current_table_last_row_governs(self):
        for first, last, approved in (("approved", "pending", False), ("pending", "approved", True)):
            with self.subTest(last=last):
                self.assertEqual(subject.lane_has_signoff_in_evidence(
                    f"| qa-reviewer | {first} |\n| qa-reviewer | {last} |\nqa-reviewer: approved",
                    "qa-reviewer"), approved)

    def test_prose_branch_matches_legacy_parsers(self):
        wave_text = (
            "# Wave Record\n\n"
            "## Prepare Review Evidence\n\n- qa-reviewer: approved\n\n"
            "## Review Evidence\n\n- operator-signoff: approved\n- code-reviewer: approved\n"
        )
        authority = subject.resolve_review_authority(None, None, wave_text=wave_text)
        self.assertFalse(authority.typed)
        self.assertTrue(authority.operator_signoff_present())
        self.assertTrue(authority.signoff_current("code-reviewer"))
        self.assertTrue(authority.signoff_current("qa-reviewer", section="prepare"))
        # section separation: qa-reviewer signed only in the prepare section
        self.assertFalse(authority.signoff_current("qa-reviewer", section="review"))
        self.assertTrue(authority.evidence_present())
        self.assertTrue(authority.any_signoff_evidence())

    def test_typed_max_severity_maps_impact_facts_not_words(self):
        # component-fixture: test_typed_max_severity_maps_impact_facts_not_words exercises this input representation directly
        base = "# Wave Record\n\nreview-evidence-source: events.jsonl\n"
        cases = [
            ((), "none"),
            ((self._head("f1", observable_impact="low"),), "low"),
            ((self._head("f1", observable_impact="material"),), "high"),
            ((self._head("f1", authority_delta="critical"),), "critical"),
            ((self._head("f1", observable_impact="unverified"),), "none"),
            # invalid / not_issue heads never contribute
            ((self._head("f1", observable_impact="critical", validation_status="invalid"),), "none"),
            ((self._head("f1", observable_impact="critical", disposition="not_issue"),), "none"),
            # only the CURRENT head per finding counts (append-order last wins)
            (
                (
                    self._head("f1", observable_impact="critical"),
                    self._head("f1", observable_impact="low"),
                ),
                "low",
            ),
        ]
        for records, expected in cases:
            authority = subject.ReviewAuthority(typed=True, wave_text=base, records=records)
            self.assertEqual(authority.max_severity(), expected, records)

    def test_typed_max_severity_ignores_prose_severity_words(self):
        wave_text = (
            # component-fixture: test_typed_max_severity_ignores_prose_severity_words exercises this input representation directly
            "# Wave Record\n\nreview-evidence-source: events.jsonl\n\n"
            "## Review Evidence\n\n- note: a high severity remark with critical wording\n"
        )
        authority = subject.ReviewAuthority(typed=True, wave_text=wave_text, records=())
        self.assertEqual(authority.max_severity(), "none")
        legacy = subject.ReviewAuthority(typed=False, wave_text=wave_text)
        self.assertEqual(legacy.max_severity(), "critical")

    def test_resolve_reads_ledger_for_declared_wave(self):
        with tempfile.TemporaryDirectory() as tmp:
            wave_dir = waves_dir(tmp) / "1test sample"
            wave_dir.mkdir(parents=True)
            wave_md = wave_dir / RECORD
            records = (
                executable_evidence("dedup-run-readiness", "dedup-run-readiness", claim_kind="dedup"),
                review_run("run-readiness", kind="readiness", candidates=[]),
            )
            wave_md.write_text(
                # component-fixture: test_resolve_reads_ledger_for_declared_wave exercises this input representation directly
                "# Wave\nreview-evidence-source: events.jsonl\n\n"
                + subject.render_review_evidence_projection(
                    subject.empty_external_finding_synthesis_section(), records
                ),
                encoding="utf-8",
            )
            (wave_dir / "events.jsonl").write_bytes(
                subject.canonical_review_events_bytes(records)
            )
            authority = subject.resolve_review_authority(Path(tmp), wave_dir)
            self.assertTrue(authority.typed)
            self.assertEqual(authority.ledger_errors, (), authority.ledger_errors)
            self.assertTrue(authority.evidence_present())
            # a corrupted ledger fails every read closed
            (wave_dir / "events.jsonl").write_bytes(b"{not-json}\n")
            broken = subject.resolve_review_authority(Path(tmp), wave_dir)
            self.assertTrue(broken.typed)
            self.assertTrue(broken.ledger_errors)
            self.assertEqual(broken.records, ())
            self.assertFalse(broken.evidence_present())

    @staticmethod
    def _declared_wave(tmp: str) -> Path:
        """A minimal declared wave directory whose record starts out readable."""
        wave_dir = waves_dir(tmp) / "1test sample"
        wave_dir.mkdir(parents=True)
        (wave_dir / RECORD).write_text(
            # negative-fixture: _declared_wave deliberately supplies invalid or unreadable authority
            "# Wave\nreview-evidence-source: events.jsonl\n", encoding="utf-8"
        )
        return wave_dir

    def _assert_fails_closed_with_errors(self, authority) -> str:
        """Shared shape assertions for the 1v1de typed-with-errors result."""
        self.assertTrue(
            authority.typed,
            "an unreadable wave record must not classify as legacy prose",
        )
        self.assertEqual(authority.records, ())
        self.assertEqual(authority.wave_text, "")
        self.assertTrue(authority.ledger_errors)
        # every consumer-facing read fails closed on the shape
        self.assertFalse(
            authority.signoff_current(
                "wave-council-readiness", approval_phase="readiness"
            )
        )
        self.assertFalse(
            authority.signoff_recorded(
                "wave-council-readiness", approval_phase="readiness"
            )
        )
        self.assertFalse(
            authority.signoff_current(
                "wave-council-delivery", approval_phase="delivery"
            )
        )
        self.assertFalse(authority.operator_signoff_present())
        self.assertFalse(authority.evidence_present())
        self.assertFalse(authority.any_signoff_evidence())
        self.assertEqual(authority.max_severity(), "none")
        return " ".join(authority.ledger_errors)

    def test_permission_unreadable_wave_record_is_typed_with_errors(self):
        """1v1de AC-1 (red-first): before the fix the permission cause returned
        ``typed=False`` with empty ``wave_text`` and empty ``ledger_errors``,
        the silent legacy-prose downgrade."""
        with tempfile.TemporaryDirectory() as tmp:
            wave_dir = self._declared_wave(tmp)
            wave_md = wave_dir / RECORD
            os.chmod(wave_md, 0)
            try:
                # Reach guard: the record is demonstrably unreadable.
                with self.assertRaises(PermissionError):
                    wave_md.read_text(encoding="utf-8")
                authority = subject.resolve_review_authority(Path(tmp), wave_dir)
                message = self._assert_fails_closed_with_errors(authority)
            finally:
                os.chmod(wave_md, stat.S_IRUSR | stat.S_IWUSR)
            self.assertIn("wave record is unreadable", message)
            self.assertIn(RECORD, message)
            self.assertIn("Permission denied", message)
            self.assertNotIn(tmp, message, "authority errors must stay path-free")
            self.assertNotIn(str(Path(tmp).resolve()), message)

    def test_undecodable_wave_record_is_typed_with_errors(self):
        """1v1de AC-2 (red-first): before the fix ``UnicodeDecodeError`` raised
        out of the facade uncaught."""
        with tempfile.TemporaryDirectory() as tmp:
            wave_dir = self._declared_wave(tmp)
            wave_md = wave_dir / RECORD
            wave_md.write_bytes(b"\xff\xfe not valid utf-8 \xff")
            # Reach guard: the record is demonstrably undecodable.
            with self.assertRaises(UnicodeDecodeError):
                wave_md.read_text(encoding="utf-8")
            authority = subject.resolve_review_authority(Path(tmp), wave_dir)
            message = self._assert_fails_closed_with_errors(authority)
            self.assertIn("wave record is unreadable", message)
            self.assertIn(RECORD, message)
            self.assertIn("UnicodeDecodeError", message)
            self.assertNotIn(tmp, message, "authority errors must stay path-free")
            self.assertNotIn(str(Path(tmp).resolve()), message)

    def test_validate_unreadable_message_names_file_and_cause_path_free(self):
        """1v1de AC-3 (red-first): the permission cause rendered ``{exc}`` with
        the absolute path; the decode cause named no file at all."""
        with tempfile.TemporaryDirectory() as tmp:
            wave_dir = self._declared_wave(tmp)
            wave_md = wave_dir / RECORD
            wave_md.write_bytes(b"\xff\xfe not valid utf-8 \xff")
            decode_result = subject.validate_external_review_evidence(wave_md)
            self.assertFalse(decode_result.ok)
            decode_message = " ".join(decode_result.authority_errors)
            # Reach guard: the unreadable branch, not the declaration branch.
            self.assertIn("wave record is unreadable", decode_message)
            self.assertIn(RECORD, decode_message)
            self.assertIn("UnicodeDecodeError", decode_message)
            self.assertNotIn(tmp, decode_message)
            self.assertNotIn(str(Path(tmp).resolve()), decode_message)

            wave_md.write_text(
                # negative-fixture: test_validate_unreadable_message_names_file_and_cause_path_free deliberately supplies invalid or unreadable authority
                "# Wave\nreview-evidence-source: events.jsonl\n", encoding="utf-8"
            )
            os.chmod(wave_md, 0)
            try:
                permission_result = subject.validate_external_review_evidence(
                    wave_md
                )
            finally:
                os.chmod(wave_md, stat.S_IRUSR | stat.S_IWUSR)
            self.assertFalse(permission_result.ok)
            permission_message = " ".join(permission_result.authority_errors)
            self.assertIn("wave record is unreadable", permission_message)
            self.assertIn(RECORD, permission_message)
            self.assertIn("Permission denied", permission_message)
            self.assertNotIn(tmp, permission_message)
            self.assertNotIn(str(Path(tmp).resolve()), permission_message)

    def _assert_unresolvable_path_free(self, tmp: str, cases) -> None:
        resolved_tmp = str(Path(tmp).resolve())
        for label, message in cases:
            with self.subTest(label):
                # Reach guard: the path-error branch actually fired.
                self.assertIn("not safely resolvable", message)
                self.assertNotIn(tmp, message, "path errors must stay path-free")
                self.assertNotIn(resolved_tmp, message)

    def _mode0_wave_messages(self, tmp: str) -> list[tuple[str, str]]:
        """Ledger and validation messages for a mode-0 (untraversable) wave directory."""
        wave_dir = self._declared_wave(tmp)
        wave_md = wave_dir / RECORD
        os.chmod(wave_dir, 0)
        try:
            _records, ledger_errors = subject.read_review_event_ledger(wave_md)
            validation = subject.validate_external_review_evidence(wave_md)
        finally:
            os.chmod(wave_dir, stat.S_IRWXU)
        return [
            ("dir ledger", " ".join(ledger_errors)),
            ("dir validation", " ".join(validation.authority_errors)),
        ]

    @unittest.skipIf(
        os.name == "nt",
        "chmod 0 only sets the read-only attribute on Windows and does not deny "
        "directory traversal, so the mode-0 fixture cannot reach the guard",
    )
    def test_untraversable_wave_directory_path_error_is_path_free(self):
        """1v1de census item (AC-3's spirit, red-first):
        ``_review_authority_path_error`` rendered ``{exc}`` verbatim, leaking
        the absolute path through BOTH the ledger and validation paths. Wave
        1zqe4: on Python 3.14 the ``pathlib`` predicates returned ``False``
        here and the guard passed an undetermined path."""
        with tempfile.TemporaryDirectory() as tmp:
            self._assert_unresolvable_path_free(tmp, self._mode0_wave_messages(tmp))

    @unittest.skipIf(
        os.name == "nt",
        "chmod 0 only sets the read-only attribute on Windows and does not deny "
        "directory traversal, so the mode-0 fixture cannot reach the guard",
    )
    def test_untraversable_wave_directory_holds_under_3_14_predicate_semantics(self):
        """Wave 1zqe4 AC-15: Python 3.14 ``Path.is_symlink`` and ``Path.exists``
        return ``False`` on any ``OSError``. Imposing that on every interpreter
        keeps the guard pinned on 3.11 to 3.13, not only on 3.14."""

        def swallowing(original):
            def predicate(self, *args, **kwargs):
                try:
                    return original(self, *args, **kwargs)
                except OSError:
                    return False
            return predicate

        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(Path, "is_symlink", swallowing(Path.is_symlink)), \
                patch.object(Path, "exists", swallowing(Path.exists)):
            self._assert_unresolvable_path_free(tmp, self._mode0_wave_messages(tmp))

    def test_symlink_loop_wave_parent_path_error_is_path_free(self):
        """1v1de census item: a symlink-loop parent of the wave directory is
        "not safely resolvable", path-free. On Windows without symlink
        privilege (WinError 1314 only) an invalid path component (WinError 123)
        reaches the same branch; any other ``OSError`` fails the test."""
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp) / "loop"
            try:
                os.symlink("loop", parent)
            except OSError as exc:
                if os.name != "nt" or getattr(exc, "winerror", None) != 1314:
                    raise
                parent = Path(tmp) / "bad|name"
                try:
                    os.lstat(parent / "waves")
                except OSError:
                    pass
                else:
                    self.skipTest(
                        "no symlink privilege (WinError 1314) and the "
                        "invalid-name fixture did not raise on this host"
                    )
            wave_md = parent / "waves" / RECORD
            _records, ledger_errors = subject.read_review_event_ledger(wave_md)
            validation = subject.validate_external_review_evidence(wave_md)
            self._assert_unresolvable_path_free(tmp, [
                ("loop ledger", " ".join(ledger_errors)),
                ("loop validation", " ".join(validation.authority_errors)),
            ])

    def _symlink_or_skip(self, target, link: Path, **kwargs) -> None:
        try:
            os.symlink(target, link, **kwargs)
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                self.skipTest("symlink creation needs Developer Mode or elevation (WinError 1314)")
            raise

    def test_regular_file_wave_directory_is_not_safely_resolvable(self):
        """Wave 1zqe4 AC-14: a regular file in the wave-directory position is
        refused before any member is inspected, path-free."""
        with tempfile.TemporaryDirectory() as tmp:
            stand_in = waves_dir(tmp) / "1test sample"
            stand_in.parent.mkdir(parents=True)
            stand_in.write_text("not a directory\n", encoding="utf-8")
            wave_md = stand_in / RECORD
            with patch.object(
                subject, "_authority_member_lstat",
                side_effect=AssertionError("a member was inspected"),
            ):
                message = subject._review_authority_path_error(wave_md)
                _records, ledger_errors = subject.read_review_event_ledger(wave_md)
                validation = subject.validate_external_review_evidence(wave_md)
            self.assertIsNotNone(message)
            self._assert_unresolvable_path_free(tmp, [
                ("guard", message),
                ("file ledger", " ".join(ledger_errors)),
                ("file validation", " ".join(validation.authority_errors)),
            ])

    def test_member_lstat_errors_other_than_not_found_are_not_safely_resolvable(self):
        """Wave 1zqe4 AC-13: ``ELOOP`` and ``EACCES`` on ``wave.md`` or
        ``events.jsonl`` are "not safely resolvable"; ``FileNotFoundError``
        and ``NotADirectoryError`` read as absent."""
        import errno as errno_module

        real_lstat = os.lstat
        with tempfile.TemporaryDirectory() as tmp:
            wave_dir = self._declared_wave(tmp)
            (wave_dir / "events.jsonl").write_bytes(b"")
            wave_md = wave_dir / RECORD
            for member in (RECORD, "events.jsonl"):
                for code in (errno_module.ELOOP, errno_module.EACCES):
                    def injected(path, *args, _member=member, _code=code, **kwargs):
                        if Path(path).name == _member and Path(path).parent.name == wave_dir.name:
                            raise OSError(_code, os.strerror(_code), str(path))
                        return real_lstat(path, *args, **kwargs)

                    with patch("os.lstat", side_effect=injected):
                        message = subject._review_authority_path_error(wave_md)
                    with self.subTest(member=member, errno=code):
                        self.assertIsNotNone(message)
                        self.assertIn("not safely resolvable", message)
                        self.assertIn(member, message)
                        self.assertIn(os.strerror(code), message)
                        self.assertNotIn(tmp, message)
                        self.assertNotIn(str(Path(tmp).resolve()), message)
                for absent in (FileNotFoundError, NotADirectoryError):
                    def injected(path, *args, _member=member, _absent=absent, **kwargs):
                        if Path(path).name == _member and Path(path).parent.name == wave_dir.name:
                            raise _absent(errno_module.ENOENT, "absent", str(path))
                        return real_lstat(path, *args, **kwargs)

                    with patch("os.lstat", side_effect=injected):
                        message = subject._review_authority_path_error(wave_md)
                    with self.subTest(member=member, absent=absent.__name__):
                        self.assertIsNone(message)

    def test_missing_members_are_absent_to_the_guard(self):
        """Wave 1zqe4 AC-6: a missing ``wave.md`` or ``events.jsonl`` passes the
        guard, so the existing missing-file messages are unchanged."""
        with tempfile.TemporaryDirectory() as tmp:
            wave_dir = self._declared_wave(tmp)
            wave_md = wave_dir / RECORD
            self.assertIsNone(subject._review_authority_path_error(wave_md))
            _records, ledger_errors = subject.read_review_event_ledger(wave_md)
            self.assertEqual(
                ledger_errors,
                ("canonical review event ledger is missing: events.jsonl",),
            )
            wave_md.unlink()
            self.assertIsNone(subject._review_authority_path_error(wave_md))
            self.assertIsNone(subject._review_authority_path_error(wave_dir))

    def test_symlinked_and_escaping_authority_keeps_existing_messages(self):
        """Wave 1zqe4 AC-5: the rewrite keeps every existing rejection."""
        with tempfile.TemporaryDirectory() as tmp:
            wave_dir = self._declared_wave(tmp)
            wave_md = wave_dir / RECORD
            ledger = wave_dir / "events.jsonl"
            ledger.write_bytes(b"")

            linked_dir = wave_dir.parent / "1test linked"
            self._symlink_or_skip(wave_dir.name, linked_dir, target_is_directory=True)
            self.assertEqual(
                subject._review_authority_path_error(linked_dir / RECORD),
                f"{vocabulary_profile.CONTAINER_NAME.lower()} directory may not be a symlink",
            )

            outside = Path(tmp) / "outside"
            outside.mkdir()
            (outside / RECORD).write_text("# Outside\n", encoding="utf-8")
            (outside / "events.jsonl").write_bytes(b"")

            wave_md.unlink()
            self._symlink_or_skip(outside / RECORD, wave_md)
            self.assertEqual(
                subject._review_authority_path_error(wave_md),
                f"{RECORD} may not be a symlink",
            )
            wave_md.unlink()
            wave_md.write_text("# Wave\n", encoding="utf-8")

            ledger.unlink()
            self._symlink_or_skip(outside / "events.jsonl", ledger)
            self.assertEqual(
                subject._review_authority_path_error(wave_md),
                "events.jsonl may not be a symlink",
            )
            ledger.unlink()
            ledger.write_bytes(b"")

            real_resolve = Path.resolve
            for member, expected in (
                (RECORD, f"{RECORD} escapes its {vocabulary_profile.CONTAINER_NAME.lower()} directory"),
                ("events.jsonl", f"events.jsonl escapes its {vocabulary_profile.CONTAINER_NAME.lower()} directory"),
            ):
                def escaping(path, *args, _member=member, **kwargs):
                    if path.name == _member:
                        return real_resolve(outside / _member, *args, **kwargs)
                    return real_resolve(path, *args, **kwargs)

                with patch.object(Path, "resolve", escaping):
                    message = subject._review_authority_path_error(wave_md)
                with self.subTest(member=member):
                    self.assertEqual(message, expected)


class ReviewActionInputSchemaTests(unittest.TestCase):
    def test_schema_exposes_all_nested_evidence_and_integrity_requirements(self):
        schema = subject.review_action_input_schema()
        self.assertEqual(
            schema["evidence"]["finding"]["required_fields"],
            list(subject.REVIEW_FINDING_REQUIRED_EVIDENCE_FIELDS),
        )
        self.assertEqual(
            schema["evidence"]["approval"]["required_fields"],
            list(subject.REVIEW_APPROVAL_REQUIRED_EVIDENCE_FIELDS),
        )
        self.assertEqual(
            set(schema["integrity_checks"]), set(subject.INTEGRITY_CHECK_FIELDS),
        )
        # Pin the whole map, not one key: emitting only `reverification` and
        # dropping `repair_start` and `approval` previously survived, which
        # defeats the point of a response-level schema a caller reads before
        # its first write.
        self.assertEqual(
            schema["action_required_inputs"],
            {kind: list(inputs)
             for kind, inputs in subject.REVIEW_ACTION_CALLER_INPUTS.items()},
        )




class OperatorReviewEvidenceTests(unittest.TestCase):
    def event(self, kind: str) -> dict[str, object]:
        event = {
            "event": kind, "actor": "qa-reviewer", "context_id": "operator-fixture",
            "fresh_context": True, "independent": True,
            "run_kind": "initial_delivery", "cycle": 0,
            "signoff_key": "qa-reviewer", "approval_phase": "delivery",
            "observed": "fixture outcome", "artifact_or_test_id": "operator-fixture",
            "integrity_checks": integrity_checks(),
        }
        if kind == "finding":
            event.update(
                finding_id="operator-finding",
                judgment={
                    "validation_status": "real", "scope_relation": "admitted",
                    "introduced_or_worsened_by_wave": True,
                    "contract_relevance": "required_ac", "supported_reachability": True,
                    "attacker_reachability": False, "authority_domain": "integrity",
                    "authority_delta": "low", "observable_impact": "material",
                    "containment": "none",
                },
                proposition="required behavior holds", failure_condition="behavior differs",
                public_path="wf_review_event", command_or_fixture="operator-fixture",
                expected="required behavior", limitations="local fixture",
                safety_and_authorization="disposable fixture",
                disposition_rationale="required contract regression needs repair",
                review_boundaries_changed=[], source_lanes=["qa-reviewer"],
                blocking_required_lanes=["qa-reviewer"], approval_recheck_lanes=["qa-reviewer"],
            )
        return event

    def test_explicit_current_attestation_preserves_legacy_text_without_inventing_runs(self):
        legacy = "## Review Evidence\n\nThe qa-reviewer has not approved; historical review pending.\n"
        # component-fixture: in-memory typed projection preserves prose without inventing historical runs.
        text = "# Wave\nOwner: local-owner\nreview-evidence-source: events.jsonl\n\n" + legacy + "\n" + subject.empty_external_finding_synthesis_section()
        self.assertFalse(subject.ReviewAuthority(typed=True, wave_text=text).signoff_current("qa-reviewer"))
        event = dict(self.event("approval"), actor="operator", signoff_key="operator-signoff",
                     context_id="current-operator-attestation", observed="Explicit current approval")
        rows, errors = subject.build_identified_review_event(
            [], "20qvp fixture", event,
            operator={"handle": "local-owner", "source": "explicit"}, attested_by="local-owner")
        self.assertEqual(errors, ())
        self.assertFalse(subject.validate_review_evidence_records(rows))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["record_type"], "executable_evidence")
        self.assertEqual(rows[0]["claim_id"], "approval:operator-signoff")
        self.assertEqual(rows[0]["verification_context"]["attested_by"], "local-owner")
        projected = subject.render_review_evidence_projection(text, rows)
        self.assertIn(legacy, projected)
        self.assertIn("Owner: local-owner", projected)
        authority = subject.ReviewAuthority(typed=True, wave_text=projected, records=rows)
        self.assertTrue(authority.signoff_current("operator-signoff"))
        self.assertFalse(authority.signoff_current("qa-reviewer"))

    def test_identified_operator_propagates_without_changing_digest(self) -> None:
        for kind in ("run", "approval", "finding"):
            event = self.event(kind)
            plain, errors = subject.build_identified_review_event([], "1y9sv fixture", event)
            self.assertEqual(errors, ())
            for source in ("explicit", "git_email"):
                with self.subTest(kind=kind, source=source):
                    operator = {"handle": "alice", "source": source}
                    rows, errors = subject.build_identified_review_event(
                        [], "1y9sv fixture", event, operator=operator
                    )
                    self.assertEqual(errors, ())
                    self.assertEqual(rows[0][subject.REQUEST_DIGEST_FIELD], plain[0][subject.REQUEST_DIGEST_FIELD])
                    self.assertEqual(rows[0][subject.EVENT_IDENTITY_FIELD], plain[0][subject.EVENT_IDENTITY_FIELD])
                    contexts = [row["verification_context"] for row in rows if "verification_context" in row]
                    self.assertEqual(len(contexts), 1)
                    self.assertEqual(contexts[0]["operator"], operator)
                    self.assertIsNot(contexts[0]["operator"], operator)
                    self.assertFalse(subject.validate_review_evidence_records(rows))
                    self.assertNotIn("operator", plain[0]["verification_context"])

    def test_generated_convergence_checkpoint_retains_operator(self) -> None:
        records = ()
        base = self.event("finding")
        operator = {"handle": "alice", "source": "git_email"}
        sequence = [dict(base)]
        for cycle in (1, 2):
            sequence.extend([
                dict(base, actor="implementer", run_kind="repair_start", cycle=cycle,
                     context_id=f"repair-{cycle}"),
                dict(base, run_kind="reverification", cycle=cycle,
                     context_id=f"verify-{cycle}", blocking_required_lanes=[]),
            ])
        for event in sequence:
            rows, errors = subject.build_identified_review_event(
                records, "1y9sv fixture", event, operator=operator
            )
            self.assertEqual(errors, ())
            records = (*records, *rows)
            self.assertFalse(subject.validate_review_evidence_records(records))
        checkpoints = [row for row in records if row.get("run_kind") == "convergence_checkpoint"]
        self.assertEqual(len(checkpoints), 1)
        self.assertEqual(checkpoints[0]["verification_context"]["operator"], operator)
        for row in records:
            if "verification_context" in row:
                self.assertEqual(row["verification_context"]["operator"], operator)

    def test_operator_shape_is_strict_for_run_and_evidence(self) -> None:
        cases = [
            (None, "must be an object"),
            ([], "must be an object"),
            ({}, "missing fields"),
            ({"handle": "alice"}, "missing fields"),
            ({"source": "explicit"}, "missing fields"),
            ({"handle": "", "source": "explicit"}, "non-empty string"),
            ({"handle": " \t", "source": "explicit"}, "non-empty string"),
            ({"handle": 7, "source": "explicit"}, "non-empty string"),
            ({"handle": "alice", "source": "unknown"}, "source"),
            ({"handle": "alice", "source": ""}, "source"),
            ({"handle": "alice", "source": None}, "source"),
            ({"handle": "alice", "source": []}, "source"),
            ({"handle": "alice", "source": {}}, "source"),
            ({"handle": "alice", "source": "explicit", "email": "private"}, "unknown fields"),
        ]
        for kind in ("run", "approval"):
            rows, errors = subject.build_compact_review_event([], self.event(kind))
            self.assertEqual(errors, ())
            self.assertFalse(subject.validate_review_evidence_records(rows))
            for operator, expected in cases:
                with self.subTest(kind=kind, operator=operator):
                    invalid = copy.deepcopy(rows)
                    invalid[0]["verification_context"]["operator"] = operator
                    errors = subject.validate_review_evidence_records(invalid)
                    self.assertIn(expected, "\n".join(errors))
                    self.assertIn("verification_context.operator", "\n".join(errors))

    def test_shared_recording_account_preserves_distinct_approval_actors(self):
        records = []
        keys = ["qa-reviewer", "operator-signoff"]
        for key, actor in zip(keys, ("qa-reviewer", "operator")):
            event = dict(self.event("approval"), signoff_key=key, actor=actor, context_id=key)
            additions, errors = subject.build_identified_review_event(
                records, "24onj fixture", event,
                operator={"handle": "coordinator", "source": "git_email"},
                local_user={"name": "shared", "source": "local_os_account"})
            self.assertEqual(errors, ())
            records.extend(additions)
        before = subject.canonical_review_events_bytes(records)
        rows = subject.review_status_rows(records, keys)
        for row, decision in zip(rows, ("qa-reviewer approved delivery", "operator authorized closure")):
            self.assertEqual(row["state"], "approved")
            self.assertEqual(row["why"], decision + " after every affected repair (not receipt-bound)"
                             " (recording handle (Git email): coordinator) (local account: shared)")
        self.assertEqual(subject.canonical_review_events_bytes(records), before)

    def test_approval_why_uses_stored_handle_only(self) -> None:
        rows, errors = subject.build_compact_review_event([], self.event("approval"))
        self.assertEqual(errors, ())
        plain = subject.review_status_rows(rows, ["qa-reviewer"])[0]
        self.assertEqual(plain["why"], "qa-reviewer approved delivery after every affected repair (not receipt-bound)")
        rows[0]["verification_context"]["operator"] = {"handle": "alice", "source": "explicit"}
        attributed = subject.review_status_rows(rows, ["qa-reviewer"])[0]
        self.assertEqual(attributed["why"], "qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (explicit): alice)")
        self.assertEqual(attributed["state"], plain["state"])
        historical = copy.deepcopy(rows)
        historical[0].pop("approval_phase", None)
        historical[0]["claim_id"] = "approval:wave-council-readiness"
        historical[0]["verification_context"]["actor"] = "wave-council"
        readiness = subject.review_status_rows(historical, ["wave-council-readiness"])[0]
        recorded_actor = historical[0]["verification_context"]["actor"]
        self.assertEqual(readiness["why"], f"{recorded_actor} approved readiness after every affected repair (recording handle (explicit): alice)")



class LocalUserReviewEvidenceTests(unittest.TestCase):
    event = OperatorReviewEvidenceTests.event
    LOCAL = {"name": "local-person", "source": "local_os_account"}

    def test_all_builder_contexts_carry_account_outside_semantic_identity(self):
        for kind in ("run", "approval", "finding"):
            event = self.event(kind)
            plain, errors = subject.build_identified_review_event([], "20k5v fixture", event)
            self.assertEqual(errors, ())
            for name in ("first-account", "different-account"):
                local = dict(self.LOCAL, name=name)
                with self.subTest(kind=kind, name=name):
                    rows, errors = subject.build_identified_review_event(
                        [], "20k5v fixture", event, local_user=local,
                        operator={"handle": "alice", "source": "explicit"}, attested_by="Ada")
                    self.assertEqual(errors, ())
                    self.assertFalse(subject.validate_review_evidence_records(rows))
                    for key in (subject.REQUEST_DIGEST_FIELD, subject.EVENT_IDENTITY_FIELD):
                        self.assertEqual(rows[0][key], plain[0][key])
                    contexts = [r["verification_context"] for r in rows if "verification_context" in r]
                    self.assertTrue(contexts)
                    for context in contexts:
                        self.assertIn("local_user", context)
                        self.assertEqual(context["local_user"], local)
                        self.assertIsNot(context["local_user"], local)
                        self.assertEqual(context["operator"]["handle"], "alice")
                        self.assertEqual(context["attested_by"], "Ada")
            self.assertFalse(subject.validate_review_evidence_records(plain))
            for row in plain:
                self.assertNotIn("local_user", row.get("verification_context", {}))

    def test_account_change_preserves_current_readiness_receipt_and_approval(self):
        receipt = LapsedApprovalReasonTests._receipt("a" * 64, ["qa-reviewer"])
        event = dict(self.event("approval"), approval_phase="readiness",
                     policy_receipt_id=receipt["receipt_id"])
        identities = []
        before = json.dumps(receipt, sort_keys=True)
        for name in ("first-account", "next-account"):
            rows, errors = subject.build_identified_review_event(
                [receipt], "20k5v fixture", event, local_user=dict(self.LOCAL, name=name))
            self.assertEqual(errors, ())
            self.assertEqual(rows[0]["policy_receipt_id"], receipt["receipt_id"])
            self.assertFalse(subject.validate_review_evidence_records([receipt, *rows]))
            self.assertEqual(subject.review_status_rows([receipt, *rows], ["qa-reviewer"],
                                                        approval_phase="readiness")[0]["state"], "approved")
            identities.append((rows[0][subject.EVENT_IDENTITY_FIELD], rows[0][subject.REQUEST_DIGEST_FIELD]))
        self.assertEqual(identities[0], identities[1])
        self.assertEqual(json.dumps(receipt, sort_keys=True), before)

    def test_convergence_context_retains_account(self):
        records = ()
        base = self.event("finding")
        sequence = [dict(base)]
        for cycle in (1, 2):
            sequence.extend([
                dict(base, actor="implementer", run_kind="repair_start", cycle=cycle,
                     context_id=f"repair-{cycle}"),
                dict(base, run_kind="reverification", cycle=cycle,
                     context_id=f"verify-{cycle}", blocking_required_lanes=[]),
            ])
        for event in sequence:
            rows, errors = subject.build_identified_review_event(
                records, "20k5v fixture", event, local_user=self.LOCAL)
            self.assertEqual(errors, ())
            records = (*records, *rows)
        self.assertFalse(subject.validate_review_evidence_records(records))
        checkpoint, = [r for r in records if r.get("run_kind") == "convergence_checkpoint"]
        self.assertEqual(checkpoint["verification_context"]["local_user"], self.LOCAL)

    def test_malformed_local_metadata_is_rejected_for_run_and_evidence(self):
        invalid = (None, [], {}, {"name": "a"}, {"source": "local_os_account"},
                   dict(self.LOCAL, source="explicit"), dict(self.LOCAL, source=[]),
                   dict(self.LOCAL, host="private"),
                   *(dict(self.LOCAL, name=n) for n in (None, 7, "", " a", "x" * 257, "a\n", "a\u202eb", "a\ud800")))
        for kind in ("run", "approval"):
            rows, errors = subject.build_compact_review_event([], self.event(kind))
            self.assertEqual(errors, ())
            for local in invalid:
                with self.subTest(kind=kind, local=local):
                    modified = copy.deepcopy(rows)
                    modified[0]["verification_context"]["local_user"] = local
                    self.assertIn("verification_context.local_user", "\n".join(subject.validate_review_evidence_records(modified)))

    def test_account_label_escapes_markdown_and_preserves_attribution_and_authority(self):
        name = "a[link](x)|<b>*_&（user）"
        rows, errors = subject.build_identified_review_event(
            [], "20k5v fixture", self.event("approval"), local_user=dict(self.LOCAL, name=name),
            operator={"handle": "alice", "source": "explicit"}, attested_by="Ada")
        self.assertEqual(errors, ())
        before = json.dumps(rows, sort_keys=True)
        row = subject.review_status_rows(rows, ["qa-reviewer"])[0]
        self.assertEqual(row["state"], "approved")
        self.assertIn("(recording handle (explicit): alice) (self-attested name: Ada)", row["why"])
        self.assertIn("local account: a&#91;link&#93;&#40;x&#41;&#124;&#60;b&#62;&#42;&#95;&#38;&#65288;user&#65289;", row["why"])
        self.assertEqual(json.dumps(rows, sort_keys=True), before)
        plain = copy.deepcopy(rows)
        del plain[0]["verification_context"]["local_user"]
        self.assertEqual(subject.review_status_rows(plain, ["qa-reviewer"])[0]["state"], row["state"])

class AttestedByReviewEvidenceTests(unittest.TestCase):
    """Wave 1zyc3 (1zyc1): self-attested names on review records."""

    event = OperatorReviewEvidenceTests.event

    def test_attested_by_reaches_every_builder_record_outside_the_digest(self) -> None:
        for kind in ("run", "approval", "finding"):
            event = self.event(kind)
            plain, errors = subject.build_identified_review_event([], "1zyc1 fixture", event)
            self.assertEqual(errors, ())
            with self.subTest(kind=kind):
                rows, errors = subject.build_identified_review_event(
                    [], "1zyc1 fixture", event, attested_by="Ada Lovelace"
                )
                self.assertEqual(errors, ())
                self.assertEqual(
                    rows[0][subject.REQUEST_DIGEST_FIELD], plain[0][subject.REQUEST_DIGEST_FIELD]
                )
                self.assertEqual(
                    rows[0][subject.EVENT_IDENTITY_FIELD], plain[0][subject.EVENT_IDENTITY_FIELD]
                )
                contexts = [row["verification_context"] for row in rows if "verification_context" in row]
                self.assertTrue(contexts)
                for context in contexts:
                    self.assertEqual(context["attested_by"], "Ada Lovelace")
                self.assertFalse(subject.validate_review_evidence_records(rows))
                for row in plain:
                    if "verification_context" in row:
                        self.assertNotIn("attested_by", row["verification_context"])

    def test_generated_convergence_checkpoint_retains_attested_by(self) -> None:
        records = ()
        base = self.event("finding")
        sequence = [dict(base)]
        for cycle in (1, 2):
            sequence.extend([
                dict(base, actor="implementer", run_kind="repair_start", cycle=cycle,
                     context_id=f"repair-{cycle}"),
                dict(base, run_kind="reverification", cycle=cycle,
                     context_id=f"verify-{cycle}", blocking_required_lanes=[]),
            ])
        for event in sequence:
            rows, errors = subject.build_identified_review_event(
                records, "1zyc1 fixture", event, attested_by="Ada Lovelace"
            )
            self.assertEqual(errors, ())
            records = (*records, *rows)
            self.assertFalse(subject.validate_review_evidence_records(records))
        checkpoints = [row for row in records if row.get("run_kind") == "convergence_checkpoint"]
        self.assertEqual(len(checkpoints), 1)
        self.assertEqual(checkpoints[0]["verification_context"]["attested_by"], "Ada Lovelace")

    def test_normalize_trims_and_composes(self) -> None:
        self.assertEqual(subject.normalize_attested_by("  Ada Lovelace "), ("Ada Lovelace", None))
        decomposed = "Jose\u0301"
        name, problem = subject.normalize_attested_by(decomposed)
        self.assertIsNone(problem)
        self.assertEqual(name, "Jos\u00e9")
        self.assertEqual(subject.normalize_attested_by("x" * 100), ("x" * 100, None))

    INVALID_NAMES = (
        ("", "non-empty"),
        ("   ", "non-empty"),
        ("x" * 101, "at most 100"),
        ("Ada\u0000", "U+0000"),
        ("Ada\nLovelace", "U+000A"),
        ("Ada\tLovelace", "U+0009"),
        ("Ada\u202eLovelace", "U+202E"),
        ("Ada\u202aLovelace", "U+202A"),
        ("Ada\u2066Lovelace", "U+2066"),
        ("Ada\u2069Lovelace", "U+2069"),
        ("Ada\u200bLovelace", "U+200B"),
        ("Ada\u200dLovelace", "U+200D"),
        ("Ada\ufeffLovelace", "U+FEFF"),
        ("Ada\u0085Lovelace", "U+0085"),
        ("Ada\u2028Lovelace", "U+2028"),
        ("Ada\u2029Lovelace", "U+2029"),
        ("Ada <b>", "U+003C"),
        ("Ada>", "U+003E"),
        ("Ada `x`", "U+0060"),
        ("Ada | x", "U+007C"),
        ("Ada\ud800", "U+D800"),
        ("[Ada](x)", "U+005B"),
        ("Ada]", "U+005D"),
        ("Ada\\x", "U+005C"),
    )

    def test_invalid_names_are_refused_by_normalize(self) -> None:
        for value, expected in self.INVALID_NAMES:
            with self.subTest(value=value):
                name, problem = subject.normalize_attested_by(value)
                self.assertIsNone(name)
                self.assertIn(expected, problem)
        for value in (None, 7, ["Ada"]):
            with self.subTest(value=value):
                self.assertEqual(subject.normalize_attested_by(value), (None, "must be a string"))

    def test_stored_name_is_validated_on_read_without_renormalizing(self) -> None:
        for kind in ("run", "approval"):
            rows, errors = subject.build_compact_review_event(
                [], self.event(kind), attested_by="Ada Lovelace"
            )
            self.assertEqual(errors, ())
            self.assertFalse(subject.validate_review_evidence_records(rows))
            invalid_stored = [*self.INVALID_NAMES, (" Ada", "surrounding spaces"),
                              (7, "must be a string"), (None, "must be a string")]
            for value, expected in invalid_stored:
                with self.subTest(kind=kind, value=value):
                    invalid = copy.deepcopy(rows)
                    invalid[0]["verification_context"]["attested_by"] = value
                    errors = "\n".join(subject.validate_review_evidence_records(invalid))
                    self.assertIn("verification_context.attested_by", errors)
                    self.assertIn(expected, errors)
            # A stored decomposed name is valid as stored and not rewritten.
            decomposed = copy.deepcopy(rows)
            decomposed[0]["verification_context"]["attested_by"] = "Jose\u0301"
            self.assertFalse(subject.validate_review_evidence_records(decomposed))
            self.assertEqual(decomposed[0]["verification_context"]["attested_by"], "Jose\u0301")

    def test_ledger_without_attested_by_stays_valid(self) -> None:
        rows, errors = subject.build_compact_review_event([], self.event("approval"))
        self.assertEqual(errors, ())
        self.assertNotIn("attested_by", rows[0]["verification_context"])
        self.assertFalse(subject.validate_review_evidence_records(rows))

    def test_approval_why_renders_name_and_handle(self) -> None:
        action = "qa-reviewer approved delivery after every affected repair (not receipt-bound)"
        rows, errors = subject.build_compact_review_event([], self.event("approval"))
        self.assertEqual(errors, ())
        cases = (
            ({}, action),
            ({"operator": {"handle": "alice", "source": "explicit"}},
             action + " (recording handle (explicit): alice)"),
            ({"attested_by": "Ada Lovelace"},
             action + " (self-attested name: Ada Lovelace)"),
            ({"attested_by": "Ada Lovelace", "operator": {"handle": "alice", "source": "git_email"}},
             action + " (recording handle (Git email): alice) (self-attested name: Ada Lovelace)"),
        )
        for extra, expected in cases:
            with self.subTest(extra=extra):
                variant = copy.deepcopy(rows)
                variant[0]["verification_context"].update(extra)
                self.assertFalse(subject.validate_review_evidence_records(variant))
                row = subject.review_status_rows(variant, ["qa-reviewer"])[0]
                self.assertEqual(row["state"], "approved")
                self.assertEqual(row["why"], expected)

    def test_attested_name_cannot_render_as_handle_only_or_mutate_ledger(self) -> None:
        rows, errors = subject.build_identified_review_event(
            [], "1zyc1 fixture", self.event("approval"), attested_by="bob"
        )
        self.assertEqual(errors, ())
        before = json.dumps(rows, sort_keys=True)
        row = subject.review_status_rows(rows, ["qa-reviewer"])[0]
        self.assertEqual(row["state"], "approved")
        self.assertIn("(self-attested name: bob)", row["why"])
        self.assertNotIn("by bob,", row["why"])
        self.assertEqual(json.dumps(rows, sort_keys=True), before)
        plain, errors = subject.build_identified_review_event(
            [], "1zyc1 fixture", self.event("approval")
        )
        self.assertEqual(errors, ())
        self.assertEqual(rows[0][subject.REQUEST_DIGEST_FIELD], plain[0][subject.REQUEST_DIGEST_FIELD])
        self.assertEqual(rows[0][subject.EVENT_IDENTITY_FIELD], plain[0][subject.EVENT_IDENTITY_FIELD])

    def test_brackets_in_an_attested_name_are_replaced_on_display_only(self) -> None:
        """Wave 200ey (200ev) AC-3: every Ps/Pe character of a stored name is
        shown as U+FFFD, so the status cannot show a bracketed handle; the
        name is still accepted, stored and validated as before."""
        name = "Ada (mallory) （eve） ❨x❩ ﹙y﹚ ⁽z⁾ {w}"
        self.assertEqual(subject.normalize_attested_by(name), (name, None))
        self.assertIsNone(subject.attested_by_problem(name))
        rows, errors = subject.build_compact_review_event(
            [], self.event("approval"), attested_by=name,
            operator={"handle": "alice", "source": "explicit"},
        )
        self.assertEqual(errors, ())
        self.assertFalse(subject.validate_review_evidence_records(rows))
        self.assertEqual(rows[0]["verification_context"]["attested_by"], name)
        shown = ("Ada �mallory� �eve� �x� "
                 "�y� �z� �w�")
        action = "qa-reviewer approved delivery after every affected repair (not receipt-bound)"
        row = subject.review_status_rows(rows, ["qa-reviewer"])[0]
        self.assertEqual(row["why"], f"{action} (recording handle (explicit): alice) (self-attested name: {shown})")
        self.assertEqual(rows[0]["verification_context"]["attested_by"], name)
        name_only = copy.deepcopy(rows)
        del name_only[0]["verification_context"]["operator"]
        self.assertFalse(subject.validate_review_evidence_records(name_only))
        row = subject.review_status_rows(name_only, ["qa-reviewer"])[0]
        self.assertEqual(row["why"], f"{action} (self-attested name: {shown})")


class EphemeralArtifactTokensTests(unittest.TestCase):
    def test_roots_boundaries_and_path_token_grammar(self):
        with patch.object(subject, "EPHEMERAL_ARTIFACT_ROOTS", ("/tmp", "C:\\Users\\Alice\\Temp")):
            self.assertEqual(subject.ephemeral_artifact_tokens(
                "/tmp/a.log, C:/users/ALICE/temp/b.log; project/scratchpad/check.txt."
            ), ("/tmp/a.log", "C:/users/ALICE/temp/b.log", "project/scratchpad/check.txt"))
            self.assertEqual(subject.ephemeral_artifact_tokens("/tmp-long/a docs/report.md test:unit"), ())
            self.assertEqual(subject.artifact_path_tokens("test:unit"), ())
            self.assertEqual(subject.artifact_path_tokens("test:unit /tmp/a"), ("/tmp/a",))



class ReviewEvidenceCRLFHeadingTests(unittest.TestCase):
    def test_canonical_record_crlf_heading_matches_and_projects_like_lf(self):
        from server_tools_support import load_server
        srv = load_server()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/workflow-config.json").write_bytes(b'{"wave_review":{"enabled":true}}\n')
            with patch.object(srv._lifecycle_module(), "build_id", return_value="00001 crlf-heading"):
                result = srv.create_wave(root, "crlf-heading", mode="create")
            path = root / result["path"]
            self.assertEqual(subject.validate_external_review_evidence(path).errors, ())
            lf = path.read_text("utf-8")
            crlf = lf.replace("\n", "\r\n")
            path.write_bytes(crlf.encode("utf-8"))
            self.assertEqual(len(list(subject._REVIEW_EVIDENCE_SECTION_RE.finditer(crlf))), 1)
            keys = ["council-readiness", "operator-signoff"]
            self.assertEqual(subject._status_block_row_keys(crlf), subject._status_block_row_keys(lf))
            for text in (lf, crlf):
                rendered = subject.render_review_status_projection(text, (), keys)
                self.assertEqual(rendered.replace("\r\n", "\n"), subject.render_review_status_projection(lf, (), keys))


class SignoffCompatibilityTests(unittest.TestCase):
    def test_explicit_ignored_keyword_does_not_change_authority(self):
        for value in (None, False, True):
            for text, expected in [('- qa-reviewer: approved', True),
                                   ('- qa-reviewer: pending', False),
                                   ('qa-reviewer not approved yet', False)]:
                with self.subTest(value=value, text=text):
                    self.assertEqual(subject.lane_has_signoff_in_evidence(
                        text, 'qa-reviewer', authorization=value), expected)
        with self.assertRaises(TypeError):
            subject.lane_has_signoff_in_evidence('', 'qa-reviewer', invented=True)


class OperatorApprovalHonestAttestationTests(unittest.TestCase):
    """Wave 21sld (change 21qbb): an operator sign-off asserts no checks it never ran."""

    def approval(self, signoff_key: str = "operator-signoff", actor: str = "operator", **overrides):
        event = {
            "event": "approval", "actor": actor, "context_id": f"ctx-{signoff_key}",
            "signoff_key": signoff_key, "approval_phase": "delivery",
            "observed": "operator approved the reviewed scope", "artifact_or_test_id": "fixture",
        }
        if actor != "operator":
            event.update(fresh_context=True, independent=True, integrity_checks=integrity_checks())
        event.update(overrides)
        return event

    def build(self, event):
        return subject.build_identified_review_event([], "21sld fixture", event)

    def closure_rows(self, approval_rows):
        run_rows, errors = subject.build_identified_review_event([], "21sld fixture", {
            "event": "run", "actor": "council-chair", "context_id": "ctx-run",
            "run_kind": "initial_delivery", "cycle": 0,
        })
        self.assertEqual(errors, ())
        return [*run_rows, *approval_rows]

    def test_omitted_checks_store_not_applicable_null_and_no_independence_claim(self):
        # Wave 21s6f (change 21s53) AC-1: omitted means not applicable (null), not false.
        rows, errors = self.build(self.approval())
        self.assertEqual(errors, ())
        record = rows[0]
        for field in ("test_ran_without_unintended_skip", "public_path_reached",
                      "boundary_values_realistic", "assertions_non_vacuous", "known_bad_detected"):
            self.assertIn(field, record)
            self.assertIsNone(record[field], field)
        self.assertIn("not applicable", record["known_bad_detection_method"])
        self.assertNotIn("independent", record["expected"])
        self.assertNotIn("independent", record["counterexample_or_failure_condition"])
        self.assertEqual(record["execution_status"], "executed")
        self.assertFalse(subject.validate_review_evidence_records(rows))

    def test_supplied_checks_may_be_false_or_true(self):
        mixed = integrity_checks(known_bad_detected=False, public_path_reached=False)
        rows, errors = self.build(self.approval(integrity_checks=mixed))
        self.assertEqual(errors, ())
        self.assertIs(rows[0]["known_bad_detected"], False)
        self.assertIs(rows[0]["assertions_non_vacuous"], True)
        rows, errors = self.build(self.approval(integrity_checks=integrity_checks()))
        self.assertEqual(errors, ())
        self.assertIs(rows[0]["known_bad_detected"], True)
        # The shape is still exact: an extra field is refused even for the operator.
        _rows, errors = self.build(self.approval(integrity_checks={**integrity_checks(), "extra": True}))
        self.assertTrue(errors)

    def test_new_and_old_operator_shapes_close_alike(self):
        new_rows, _ = self.build(self.approval())
        old_rows, _ = self.build(self.approval(integrity_checks=integrity_checks()))
        for rows in (new_rows, old_rows):
            records = self.closure_rows(rows)
            self.assertFalse(subject.validate_review_evidence_records(records, closure=True))
            # component-fixture: in-memory typed authority over builder-produced rows.
            text = ("# Wave\nreview-evidence-source: events.jsonl\n\n"
                    + subject.empty_external_finding_synthesis_section())
            authority = subject.ReviewAuthority(typed=True, wave_text=text, records=records)
            self.assertTrue(authority.signoff_current("operator-signoff"))

    def test_other_executed_records_keep_the_all_true_rule(self):
        for key in ("qa-reviewer", "council-delivery"):
            with self.subTest(key=key):
                actor = subject.COUNCIL_ACTOR if subject.is_council_signoff_key(key) else key
                event = self.approval(key, actor, integrity_checks=integrity_checks(known_bad_detected=False))
                if key == "council-delivery":
                    event["intent_fit"] = "establishes"
                _rows, errors = self.build(event)
                self.assertTrue(any("cannot carry integrity_checks.known_bad_detected=false" in e for e in errors), errors)
                self.assertTrue(any("affirm only checks actually demonstrated" in e
                                    for e in errors), errors)

    def test_retry_fingerprint_treats_an_omitted_operator_default_as_spelled_out(self):
        # Fixed literals, not read back from the code under test.
        spelled_out = {
            "expected": "the operator approves the reviewed scope; operator approval runs no check of its own",
            "failure_condition": "the approval predates an affected repair",
            "integrity_checks": {
                **{field: None for field in subject.INTEGRITY_CHECK_BOOLEAN_FIELDS},
                "known_bad_detection_method": (
                    "not applicable: operator approval attests the reviewed scope and runs no check"
                ),
            },
        }
        digest = subject.review_event_request_digest
        self.assertEqual(digest(self.approval()), digest(self.approval(**spelled_out)))
        rows, errors = self.build(self.approval())
        self.assertEqual(errors, ())
        self.assertEqual(rows[0]["expected"], spelled_out["expected"])
        self.assertEqual(rows[0]["counterexample_or_failure_condition"], spelled_out["failure_condition"])
        # A specialist approval keeps its own defaults: the operator text is a real difference.
        specialist = self.approval("qa-reviewer", "qa-reviewer")
        self.assertNotEqual(
            digest(specialist),
            digest({**specialist, "expected": spelled_out["expected"]}),
        )

    def test_stated_operator_values_may_be_true_false_or_null(self):
        # AC-2: an operator who did check states each value; stored verbatim.
        stated = integrity_checks(public_path_reached=False, known_bad_detected=None,
                                  known_bad_detection_method="operator replayed the fixture")
        rows, errors = self.build(self.approval(integrity_checks=stated))
        self.assertEqual(errors, ())
        record = rows[0]
        self.assertIs(record["test_ran_without_unintended_skip"], True)
        self.assertIs(record["public_path_reached"], False)
        self.assertIsNone(record["known_bad_detected"])
        self.assertEqual(record["known_bad_detection_method"], "operator replayed the fixture")
        self.assertFalse(subject.validate_review_evidence_records(rows))
        # A non-boolean, non-null value and a missing field are still refused.
        _rows, errors = self.build(self.approval(integrity_checks=integrity_checks(known_bad_detected="n/a")))
        self.assertTrue(any("known_bad_detected must be boolean or null" in e for e in errors), errors)
        missing = integrity_checks()
        del missing["public_path_reached"]
        _rows, errors = self.build(self.approval(integrity_checks=missing))
        self.assertTrue(any("missing fields: public_path_reached" in e for e in errors), errors)

    def test_null_is_refused_on_every_non_operator_write(self):
        # AC-3 (write time): the null-specific diagnostic, not some other refusal.
        null_message = "integrity_checks.known_bad_detected must be boolean: null (not applicable)"
        nulled = integrity_checks(known_bad_detected=None)
        for key in ("qa-reviewer", "council-delivery"):
            with self.subTest(key=key):
                actor = subject.COUNCIL_ACTOR if subject.is_council_signoff_key(key) else key
                event = self.approval(key, actor, integrity_checks=nulled)
                if key == "council-delivery":
                    event["intent_fit"] = "establishes"
                _rows, errors = self.build(event)
                self.assertTrue(any(null_message in e for e in errors), errors)
        finding = ReviewEvidenceStateMachineTests._compact_integrity_finding_event(
            self, actor="operator", integrity_checks=nulled)
        _rows, errors = subject.build_compact_review_event([], finding)
        self.assertTrue(any(null_message in e for e in errors), errors)
        # An operator-signoff key from a non-operator actor gets the null refusal too
        # (alongside the exact-actor refusal).
        wrong_actor = self.approval("operator-signoff", "operator", integrity_checks=nulled)
        wrong_actor["actor"] = "qa-reviewer"
        _rows, errors = self.build(wrong_actor)
        self.assertTrue(any(null_message in e for e in errors), errors)

    def test_null_is_refused_on_every_non_operator_record(self):
        # AC-3 (read time): each half of the record predicate, and claim_kind alone.
        self.assertFalse(subject.validate_review_evidence_records([self._operator_record()]))
        null_message = "`known_bad_detected` must be boolean: null (not applicable)"
        # Wave 22upa (22ubf): operator finding evidence may carry null checks only as the
        # operator close of a security_unsettled finding; standalone, it is refused.
        close_message = "valid only as the operator close"
        for name, record, message in (
            ("actor", self._operator_record(actor="qa-reviewer"), null_message),
            ("claim", self._operator_record(claim_id="approval:qa-reviewer"), null_message),
            ("claim_kind", self._operator_record(claim_kind="finding"), close_message),
        ):
            with self.subTest(half=name):
                errors = subject.validate_review_evidence_records([record])
                self.assertTrue(any(message in e for e in errors), errors)

    def test_historical_operator_values_stay_valid(self):
        # AC-4 (regression guard): 21sld-style false and older all-true records.
        for values in (False, True):
            with self.subTest(values=values):
                record = self._operator_record(**{field: values for field in (
                    "test_ran_without_unintended_skip", "public_path_reached",
                    "boundary_values_realistic", "assertions_non_vacuous", "known_bad_detected")})
                self.assertFalse(subject.validate_review_evidence_records([record]))

    def _operator_record(self, **changes):
        rows, _ = self.build(self.approval())
        record = dict(rows[0])
        record["verification_context"] = dict(record["verification_context"])
        for key, value in changes.items():
            if key == "actor":
                record["verification_context"]["actor"] = value
            else:
                record[key] = value
        return record

    def test_record_exemption_needs_both_the_operator_actor_and_the_operator_claim(self):
        self.assertFalse(subject.validate_review_evidence_records([self._operator_record()]))
        wrong_actor = self._operator_record(actor="qa-reviewer")
        self.assertTrue(any("false evidence-integrity" in e
                            for e in subject.validate_review_evidence_records([wrong_actor])))
        wrong_claim = self._operator_record(claim_id="approval:qa-reviewer")
        self.assertTrue(any("false evidence-integrity" in e
                            for e in subject.validate_review_evidence_records([wrong_claim])))
        finding = self._operator_record(claim_id="operator-finding", claim_kind="finding",
                                        required_for_approval=False)
        # Wave 22upa (22ubf): standalone operator finding evidence is refused as not
        # being the operator close of a security_unsettled finding.
        self.assertTrue(any("valid only as the operator close" in e
                            for e in subject.validate_review_evidence_records([finding])))

    def test_operator_approval_action_does_not_ask_for_integrity_checks(self):
        projection = subject.review_authority_projection(
            (review_run("run-initial", kind="initial_delivery", candidates=[]),),
            ("qa-reviewer", "operator-signoff"), approval_phase="delivery",
            required_run_kind="initial_delivery",
        )
        actions = {a["action_id"]: a for a in projection["next_actions"]}
        self.assertNotIn("integrity_checks", actions["approval:operator-signoff"]["required_caller_inputs"])
        self.assertIn("integrity_checks", actions["approval:qa-reviewer"]["required_caller_inputs"])
        self.assertIn("integrity_checks", subject.REVIEW_ACTION_CALLER_INPUTS["approval"])

    def test_contract_text_no_longer_demands_operator_affirmation(self):
        framework = Path(__file__).resolve().parents[2]
        seed_text = (framework / "seeds" / "209-agent-harness-core.prompt.md").read_text(encoding="utf-8")
        self.assertNotIn("If any boolean cannot be honestly affirmed, do not approve", seed_text)
        # Wave 21s6f AC-6: null means not applicable, agents do not ask, no "may carry false".
        self.assertEqual(seed_text.count(
            "| Yes | Boolean, or `null` (not applicable) on an `operator-signoff` approval;"), 4)
        self.assertIn("Do not ask the operator for check values: omit `integrity_checks`", seed_text)
        self.assertIn("stores all five booleans as `null` (not applicable)", seed_text)
        self.assertNotIn("may carry `false` integrity checks", seed_text)
        self.assertNotIn("supplied with honest `false` values", seed_text)
        self.assertIn("Except for the specialist readiness case below", seed_text)
        self.assertIn("`operator-signoff` approval has a separate exception", seed_text)
        server = (framework / "scripts" / "wf_server" / "server_impl.py").read_text(encoding="utf-8")
        self.assertIn("An ``operator-signoff`` approval is the exception", server)
        self.assertIn("Optional for an operator-signoff approval", server)
        self.assertIn("so do not ask the operator for values", server)
        self.assertIn("omitted\n                means null (not applicable)", server)
        self.assertNotIn("may carry false values", server)


if __name__ == "__main__":
    unittest.main()


class FocusedRereviewTests(unittest.TestCase):
    CHANGE = "abc12-enh cumulative example"

    def receipt(self, body, parent=None):
        digest, inputs = review_policy.policy_input_snapshot(
            wave_review={"enabled": True, "delivery_mode": "targeted"},
            project_lanes=(), review_policies={},
            changes=((self.CHANGE, "enh", body),), requested_lanes=())
        fields = {"schema_version": review_policy.REVIEW_POLICY_SCHEMA_VERSION,
                  "evaluator_version": review_policy.REVIEW_POLICY_EVALUATOR_VERSION,
                  "policy_input_digest": digest, "policy_inputs": inputs,
                  "review_context": review_policy.build_review_context({self.CHANGE: body}),
                  "delivery_mode": "targeted", "primer_depth": "standard", "council_seats": ["red-team"],
                  "requested_lanes": [], "required_lanes": ["code-reviewer", "qa-reviewer"],
                  "delivery_council_required": False}
        return review_policy.build_policy_receipt(fields, parent)[0]

    def approval(self, lane, receipt):
        return executable_evidence("evidence-" + lane, "approval:" + lane,
            claim_kind="approval", actor=lane, required_for_approval=True,
            approval_phase="readiness", policy_receipt_id=receipt["receipt_id"])

    def test_independent_cumulative_oracle_differs_by_each_last_approval(self):
        # Oracle is independently stated: Scope changed in R2, Constraints in
        # R3. A latest-two-only implementation necessarily loses the Scope edit.
        bodies = [b"## Scope\nalpha\n## Constraints\nloose\n",
                  b"## Scope\nbeta\n## Constraints\nloose\n",
                  b"## Scope\nbeta\n## Constraints\nstrict\n"]
        r1 = self.receipt(bodies[0]); r2 = self.receipt(bodies[1], r1); r3 = self.receipt(bodies[2], r2)
        rows = [r1, self.approval("code-reviewer", r1), r2, self.approval("qa-reviewer", r2), r3]
        snapshots = {r["receipt_id"]: {"available": True, "path": "snapshots/" + r["receipt_id"],
                     "documents": {self.CHANGE: body}} for r, body in zip((r1, r2, r3), bodies)}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wave = waves_dir(root) / "abc12 example" / RECORD
            wave.parent.mkdir(parents=True)
            (wave.parent / (self.CHANGE + ".md")).write_bytes(bodies[-1])
            with patch("wave_work.read_snapshot", side_effect=lambda root, wave, receipt: snapshots[receipt["receipt_id"]]):
                brief = subject.focused_rereview(root, wave, rows,
                                                ["code-reviewer", "qa-reviewer", "security-reviewer"])
        lanes = {lane["signoff_key"]: lane for lane in brief["lanes"]}
        self.assertEqual(set(lanes), {"code-reviewer", "qa-reviewer"})
        self.assertEqual(lanes["code-reviewer"]["baseline_receipt_id"], r1["receipt_id"])
        self.assertEqual(lanes["qa-reviewer"]["baseline_receipt_id"], r2["receipt_id"])
        self.assertEqual({s["heading"] for s in lanes["code-reviewer"]["section_changes"][0]["sections"]}, {"Scope", "Constraints"})
        self.assertEqual({s["heading"] for s in lanes["qa-reviewer"]["section_changes"][0]["sections"]}, {"Constraints"})
        self.assertIn("-alpha", lanes["code-reviewer"]["documents"][0]["normalized_diff"])
        self.assertNotIn("-alpha", lanes["qa-reviewer"]["documents"][0]["normalized_diff"])
        self.assertIn("+strict", lanes["code-reviewer"]["documents"][0]["normalized_diff"])
        self.assertEqual(lanes["code-reviewer"]["prior_approval"]["evidence_record_id"], "evidence-code-reviewer")
        self.assertTrue(lanes["code-reviewer"]["full_plan_paths"])
        self.assertFalse(lanes["code-reviewer"]["full_review_required"])
        states = subject.review_authority_projection(rows, ["code-reviewer", "qa-reviewer"], approval_phase="readiness")
        self.assertTrue(all(fact["approval_state"] == "stale" for fact in states["approval_facts"]))

    def test_missing_legacy_stale_and_readonly_full_review_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); wave = waves_dir(root) / "abc12 example" / RECORD
            wave.parent.mkdir(parents=True); wave.write_text("# Wave\n")
            r1 = self.receipt(b"## Scope\none\n"); r2 = self.receipt(b"## Scope\ntwo\n", r1)
            rows = [r1, self.approval("code-reviewer", r1), r2]
            for stale in (True, False):
                brief = subject.focused_rereview(root, wave, rows, ["code-reviewer"], current_inputs_valid=not stale)
                self.assertTrue(brief["lanes"][0]["full_review_required"])
                self.assertTrue(brief["lanes"][0]["limitations"])
                self.assertFalse((root / ".wavefoundry").exists(), "read-only review must create nothing")
            del r1["review_context"]
            brief = subject.focused_rereview(root, wave, rows, ["code-reviewer"])
            self.assertIn("legacy", " ".join(brief["lanes"][0]["limitations"]))

    def test_aggregate_bound_is_explicit_and_keeps_full_review_route(self):
        r1 = self.receipt(b"## Scope\nold\n"); r2 = self.receipt(b"## Scope\nnew\n", r1)
        rows = [r1, self.approval("code-reviewer", r1), r2]
        # This fits a character-only budget but exceeds the UTF-8 byte budget.
        bodies = {r1["receipt_id"]: ("雪" * 8000).encode(), r2["receipt_id"]: ("火" * 8000).encode()}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wave = waves_dir(root) / "abc12 example" / RECORD
            wave.parent.mkdir(parents=True)
            (wave.parent / (self.CHANGE + ".md")).write_bytes(b"## Scope\nnew\n")
            with patch("wave_work.read_snapshot", side_effect=lambda root, wave, receipt: {
                    "available": True, "path": "raw.json", "documents": {self.CHANGE: bodies[receipt["receipt_id"]]}}):
                brief = subject.focused_rereview(root, wave, rows, ["code-reviewer"])
        self.assertLessEqual(len(json.dumps(brief, ensure_ascii=False).encode("utf-8")), 24000)
        self.assertTrue(brief["truncated"])
        self.assertTrue(brief["lanes"][0]["full_review_required"])
        self.assertTrue(brief["full_plan_directory"])

    def test_actual_current_document_change_refuses_diff_despite_default_true(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); wave = waves_dir(root) / "abc12 example" / RECORD
            wave.parent.mkdir(parents=True)
            r1 = self.receipt(b"## Scope\none\n"); r2 = self.receipt(b"## Scope\ntwo\n", r1)
            rows = [r1, self.approval("code-reviewer", r1), r2]
            (wave.parent / (self.CHANGE + ".md")).write_bytes(b"## Scope\nunprepared edit\n")
            with patch("wave_work.read_snapshot") as read:
                brief = subject.focused_rereview(root, wave, rows, ["code-reviewer"])
            read.assert_not_called()
            self.assertTrue(brief["lanes"][0]["full_review_required"])
            self.assertIn("stale", " ".join(brief["lanes"][0]["limitations"]))
            self.assertFalse(brief["lanes"][0]["documents"])


class DeliveryMembershipHelperTests(unittest.TestCase):
    """Change 23q1g: the pure helpers behind the delivery membership rule."""

    def test_closed_requires_one_visible_header_value(self):
        for text, closed in (
            ("# Wave\nStatus: closed\n", True),
            ("# Wave\nstatus:   CLOSED  \n", True),
            ("# Wave\nStatus: completed\n", False),
            ("# Wave\nStatus: implementing\n", False),
            ("# Wave\nStatus: closed later\n", False),
            ("# Wave\n## Notes\nStatus: closed\n", False),
            ("# Wave\nStatus: closed\nStatus: active\n", False),
            ("# Wave\nStatus: active\n## Notes\nStatus: closed\n", False),
            ("# Wave\n<!--\n## Hidden\nStatus: active\n-->\nStatus: closed\n", True),
            ("# Wave\n```\n## Hidden\nStatus: active\n```\nStatus: closed\n", True),
            ("", False),
            (None, False),
        ):
            with self.subTest(text=text):
                self.assertIs(subject.wave_record_closed(text), closed)

    def test_change_set_data_is_the_receipt_change_list(self):
        receipt = {"policy_inputs": {"changes": [{"change_id": "a"}, {"change_id": "b"}]}}
        self.assertEqual(subject.receipt_change_ids(receipt), frozenset({"a", "b"}))
        self.assertEqual(subject.receipt_change_ids({"policy_inputs": {"changes": []}}), frozenset())
        for no_data in (None, {}, {"policy_inputs": None}, {"policy_inputs": {"changes": "x"}}):
            with self.subTest(receipt=no_data):
                self.assertIsNone(subject.receipt_change_ids(no_data))

    def test_the_receipt_in_force_is_the_last_one_before_the_approval(self):
        def receipt(rid, ids):
            return {"record_type": "review_policy_receipt", "receipt_id": rid,
                    "policy_inputs": {"changes": [{"change_id": i} for i in ids]}}
        rows = (receipt("r1", ["a"]), receipt("r2", ["a", "b"]), {"record_type": "approval"},
                receipt("r3", ["a", "b", "c"]))
        self.assertEqual(subject.delivery_approval_admissions(rows, 2, rows[3]), ("c",))
        self.assertEqual(subject.delivery_approval_admissions(rows, 2, rows[1]), ())
        self.assertEqual(subject.delivery_approval_admissions(rows, 0, rows[3]), (), "no earlier receipt")
        self.assertEqual(subject.delivery_approval_admissions(rows, 2, None), ())
        renamed = (receipt("r1", ["a-old"]), {"record_type": "approval"}, receipt("r2", ["a-new"]))
        self.assertEqual(subject.delivery_approval_admissions(renamed, 1, renamed[2]), ("a-new",))


class ExecutionStatusHonestyTests(unittest.TestCase):
    """Change 242k4: a finding states how its claim was verified, and evidence
    that was not executed clears no lane and completes no repair.

    Every case builds through ``build_compact_review_event`` and then validates
    the whole ledger, because the defect was a builder-only test that never
    reached the validator. The handler-level cases live in
    ``test_server_tools_lifecycle.ReviewEventExecutionStatusTests``.
    """

    HONEST = {
        "test_ran_without_unintended_skip": False,
        "public_path_reached": False,
        "boundary_values_realistic": True,
        "assertions_non_vacuous": True,
        "known_bad_detected": False,
        "known_bad_detection_method": "none: read the source only",
    }
    JUDGMENT = {
        "validation_status": "real",
        "scope_relation": "admitted",
        "introduced_or_worsened_by_wave": True,
        "contract_relevance": "public_contract",
        "supported_reachability": True,
        "attacker_reachability": False,
        "authority_domain": "none",
        "authority_delta": "none",
        "observable_impact": "material",
        "containment": "none",
    }
    REPAIR = {
        "fix_risk": "lower",
        "optional_value": "none",
        "repair_scope_bounded": True,
        "repair_safety": "safe",
        "benefit_vs_fix_risk": "less",
        "rejection_basis": "insufficient_evidence",
    }
    NONBLOCKING = dict(JUDGMENT, contract_relevance="none", observable_impact="low")
    INVALID = dict(JUDGMENT, validation_status="invalid")
    UNSETTLED = dict(
        JUDGMENT, contract_relevance="none", introduced_or_worsened_by_wave=False,
        observable_impact="low", containment="preventive",
        attacker_reachability="unverified", authority_domain="integrity", **REPAIR,
    )
    SETTLED_NOT_ACTIONABLE = dict(UNSETTLED, attacker_reachability=False)
    SETTLED_ACTIONABLE = dict(
        JUDGMENT, authority_domain="integrity", authority_delta="material",
        attacker_reachability=True,
    )
    IMPLEMENTER = {"fresh_context": False, "independent": False}
    OMIT = object()

    def event(self, finding_id, actor, context, run_kind, cycle, lanes, *,
              status="executed", judgment=None, **overrides):
        judgment = dict(self.JUDGMENT if judgment is None else judgment)
        event = {
            "event": "finding", "actor": actor, "context_id": context,
            "finding_id": finding_id, "run_kind": run_kind, "cycle": cycle,
            "judgment": judgment,
            "proposition": "the handler forwards the flag",
            "failure_condition": "the flag is dropped",
            "public_path": "handler source",
            "command_or_fixture": "read of the handler",
            "expected": "flag forwarded",
            "observed": "flag forwarded",
            "artifact_or_test_id": "handler",
            "limitations": "read-only",
            "safety_and_authorization": "local read",
            "disposition_rationale": "actionable",
            "integrity_checks": (
                integrity_checks() if status in ("executed", self.OMIT) else dict(self.HONEST)
            ),
            "review_boundaries_changed": [],
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": list(lanes),
            "approval_recheck_lanes": list(lanes),
            "fresh_context": True, "independent": True,
        }
        if judgment.get("rejection_basis") in subject.PROMOTION_TRIGGER_REJECTION_BASES:
            event["promotion_trigger"] = "evidence that the path is reachable"
        if status is not self.OMIT:
            event["execution_status"] = status
        event.update(overrides)
        return event

    def apply(self, records, event):
        """Build and validate one event; return (rows, refusal text)."""
        rows, errors = subject.build_compact_review_event(tuple(records), event)
        if errors:
            return (), "\n".join(errors)
        problems = subject.validate_review_evidence_records([*records, *rows])
        if problems:
            return (), "\n".join(problems)
        return rows, ""

    def chain(self, *events):
        """Apply events that must all record; return the ledger."""
        records = []
        for event in events:
            rows, refusal = self.apply(records, event)
            self.assertEqual(refusal, "", event["run_kind"])
            records.extend(rows)
        return records

    def repaired(self, origin, lanes, *, finding_id="F-1", judgment=None):
        """A finding with its repair cycle open, recorded as executed."""
        return self.chain(
            self.event(finding_id, "qa-reviewer", "origin", origin, 0, lanes, judgment=judgment),
            self.event(finding_id, "implementer", "repair", "repair_start", 1, lanes,
                       judgment=judgment, **self.IMPLEMENTER),
        )

    def head(self, records, finding_id="F-1"):
        return subject.current_synthesis_heads(records)[finding_id]

    def assert_outcome_refused(self, records, event, *, finding_id="F-1"):
        before = dict(self.head(records, finding_id))
        rows, refusal = self.apply(records, event)
        self.assertEqual(rows, ())
        self.assertIn("requires executed evidence", refusal)
        self.assertEqual(dict(self.head(records, finding_id)), before)
        return refusal

    # --- AC-1 / AC-3: recording a finding honestly --------------------------------

    def test_non_executed_finding_with_false_checks_records_and_validates(self) -> None:
        for status, judgment, lanes in (
            ("inferred", self.JUDGMENT, ["qa-reviewer"]),
            ("unverified", self.INVALID, []),
            ("not_applicable", self.INVALID, []),
        ):
            with self.subTest(status=status):
                rows, refusal = self.apply(
                    [], self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0, lanes,
                                   status=status, judgment=judgment))
                self.assertEqual(refusal, "")
                evidence = rows[0]
                self.assertEqual(evidence["execution_status"], status)
                for field in ("test_ran_without_unintended_skip", "public_path_reached",
                              "known_bad_detected"):
                    self.assertIs(evidence[field], False, field)

    def test_safe_boundary_inferred_finding_records(self) -> None:
        rows, refusal = self.apply(
            [], self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0, ["qa-reviewer"],
                           status="inferred", safe_boundary=True,
                           unexecuted_remainder_prohibited=True))
        self.assertEqual(refusal, "")
        self.assertIs(rows[0]["safe_boundary"], True)

    def test_inferred_repair_start_with_false_checks_records(self) -> None:
        records = self.chain(
            self.event("F-1", "qa-reviewer", "c0", "readiness", 0, ["qa-reviewer"]))
        rows, refusal = self.apply(
            records, self.event("F-1", "implementer", "c1", "repair_start", 1, ["qa-reviewer"],
                                status="inferred", **self.IMPLEMENTER))
        self.assertEqual(refusal, "")
        self.assertEqual(rows[0]["execution_status"], "inferred")
        self.assertEqual(self.head([*records, *rows])["repair_execution_state"], "pending")

    def test_omitted_status_is_executed_and_equals_stated_executed(self) -> None:
        for run_kind in ("readiness", "initial_delivery"):
            with self.subTest(run_kind=run_kind):
                omitted = self.event("F-1", "qa-reviewer", "c0", run_kind, 0, ["qa-reviewer"],
                                     status=self.OMIT)
                stated = self.event("F-1", "qa-reviewer", "c0", run_kind, 0, ["qa-reviewer"])
                rows_omitted, errors_omitted = subject.build_compact_review_event((), omitted)
                rows_stated, errors_stated = subject.build_compact_review_event((), stated)
                self.assertEqual((errors_omitted, errors_stated), ((), ()))
                self.assertEqual(rows_omitted, rows_stated)
                self.assertEqual(rows_omitted[0]["execution_status"], "executed")
                self.assertEqual(
                    subject.review_event_request_digest(omitted),
                    subject.review_event_request_digest(stated),
                )
        records = self.chain(
            self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0, ["qa-reviewer"],
                       status=self.OMIT),
            self.event("F-1", "implementer", "c1", "repair_start", 1, ["qa-reviewer"],
                       status=self.OMIT, **self.IMPLEMENTER),
            self.event("F-1", "qa-reviewer", "c2", "reverification", 1, [], status=self.OMIT),
        )
        statuses = {
            row["execution_status"] for row in records
            if row["record_type"] == "executable_evidence"
        }
        self.assertEqual(statuses, {"executed"})
        self.assertEqual(self.head(records)["repair_execution_state"], "completed")

    def test_unknown_status_is_refused_by_the_builder_with_the_allowed_values(self) -> None:
        for value in ("bogus", "", 7):
            with self.subTest(value=value):
                rows, errors = subject.build_compact_review_event(
                    (), self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0,
                                   ["qa-reviewer"], status=value))
                self.assertEqual(rows, ())
                joined = "\n".join(errors)
                self.assertIn("evidence.execution_status must be one of", joined)
                for status in subject.EVIDENCE_STATUSES:
                    self.assertIn(status, joined)

    def test_executed_finding_with_a_false_check_names_the_remedy(self) -> None:
        for status in ("executed", self.OMIT):
            with self.subTest(stated=status is not self.OMIT):
                rows, errors = subject.build_compact_review_event(
                    (), self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0,
                                   ["qa-reviewer"], status=status,
                                   integrity_checks=dict(self.HONEST)))
                self.assertEqual(rows, ())
                joined = "\n".join(errors)
                self.assertIn(
                    "executed finding event cannot carry integrity_checks.public_path_reached=false",
                    joined)
                self.assertIn("evidence.execution_status", joined)
                self.assertIn("inferred", joined)
                self.assertIn("unverified", joined)
                self.assertIn("Never change false to true", joined)

    def test_null_check_and_empty_method_are_refused_on_every_finding(self) -> None:
        for status in sorted(subject.EVIDENCE_STATUSES):
            with self.subTest(status=status, case="null"):
                checks = integrity_checks(known_bad_detected=None)
                rows, errors = subject.build_compact_review_event(
                    (), self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0, [],
                                   status=status, judgment=self.INVALID,
                                   integrity_checks=checks))
                self.assertEqual(rows, ())
                self.assertIn("integrity_checks.known_bad_detected must be boolean",
                              "\n".join(errors))
        for status in ("inferred", "unverified", "not_applicable"):
            with self.subTest(status=status, case="method"):
                checks = dict(self.HONEST, known_bad_detection_method="")
                rows, errors = subject.build_compact_review_event(
                    (), self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0, [],
                                   status=status, judgment=self.INVALID,
                                   integrity_checks=checks))
                self.assertEqual(rows, ())
                self.assertIn("known_bad_detection_method", "\n".join(errors))

    # --- AC-4: approvals and operator records stay executed -----------------------

    def approval(self, signoff_key, actor, phase="delivery", **overrides):
        event = {
            "event": "approval", "actor": actor, "context_id": f"approve-{signoff_key}",
            "signoff_key": signoff_key, "approval_phase": phase,
            "observed": "review pass complete", "artifact_or_test_id": "review:pass",
            "fresh_context": True, "independent": True,
            "integrity_checks": integrity_checks(),
        }
        if subject.requires_intent_fit(signoff_key):
            event["intent_fit"] = "establishes"
        if actor == "operator":
            event.pop("integrity_checks")
            event.update(fresh_context=False, independent=False)
        event.update(overrides)
        return event

    def test_approval_stating_a_non_executed_status_is_refused(self) -> None:
        for signoff_key, actor in (
            ("qa-reviewer", "qa-reviewer"),
            ("council-delivery", "council-chair"),
            ("operator-signoff", "operator"),
        ):
            for status in ("inferred", "unverified", "not_applicable"):
                with self.subTest(signoff_key=signoff_key, status=status):
                    rows, errors = subject.build_compact_review_event(
                        (), self.approval(signoff_key, actor, execution_status=status))
                    self.assertEqual(rows, ())
                    joined = "\n".join(errors)
                    self.assertIn("evidence.execution_status", joined)
                    self.assertIn("records a finding or does not approve", joined)

    def test_approval_omitting_or_stating_executed_is_recorded_as_before(self) -> None:
        for signoff_key, actor in (
            ("qa-reviewer", "qa-reviewer"),
            ("council-delivery", "council-chair"),
            ("operator-signoff", "operator"),
        ):
            with self.subTest(signoff_key=signoff_key):
                omitted, errors_omitted = subject.build_compact_review_event(
                    (), self.approval(signoff_key, actor))
                stated, errors_stated = subject.build_compact_review_event(
                    (), self.approval(signoff_key, actor, execution_status="executed"))
                self.assertEqual((errors_omitted, errors_stated), ((), ()))
                self.assertEqual(omitted, stated)
                self.assertEqual(omitted[0]["execution_status"], "executed")
                self.assertEqual(subject.validate_review_evidence_records(omitted), ())

    def operator_close(self, **overrides):
        event = {
            "event": "finding", "actor": "operator", "context_id": "operator-close",
            "finding_id": "F-1", "run_kind": "reverification", "cycle": 1,
            "observed": "the operator accepts the residual risk",
            "artifact_or_test_id": "operator:close",
            "waiver": {
                "waiver_id": "W-1", "waiver_scope": "F-1", "waiver_reason": "accepted",
                "waiver_risk": "the factor stays unverified",
            },
        }
        event.update(overrides)
        return event

    def unsettled(self):
        records = self.chain(
            self.event("F-1", "security-reviewer", "c0", "initial_delivery", 0, [],
                       judgment=self.UNSETTLED))
        self.assertEqual(self.head(records)["disposition"], subject.SECURITY_UNSETTLED)
        return records

    def test_operator_close_refuses_a_contrary_status_and_keeps_the_omitted_form(self) -> None:
        records = self.unsettled()
        rows, errors = subject.build_compact_review_event(
            tuple(records), self.operator_close(execution_status="inferred"))
        self.assertEqual(rows, ())
        self.assertIn("evidence.execution_status", "\n".join(errors))
        omitted, refusal = self.apply(records, self.operator_close())
        self.assertEqual(refusal, "")
        stated, errors_stated = subject.build_compact_review_event(
            tuple(records), self.operator_close(execution_status="executed"))
        self.assertEqual(errors_stated, ())
        self.assertEqual(omitted, stated)
        self.assertEqual(omitted[0]["execution_status"], "executed")
        self.assertEqual(
            self.head([*records, *omitted])["repair_execution_state"], "operator_waived")

    # --- AC-5: evidence that was not executed clears and completes nothing ---------

    def test_non_executed_reverification_cannot_clear_a_lane(self) -> None:
        for origin in ("readiness", "initial_delivery"):
            for status in ("inferred", "unverified", "not_applicable"):
                with self.subTest(origin=origin, status=status):
                    records = self.repaired(origin, ["qa-reviewer"])
                    self.assert_outcome_refused(
                        records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1, [],
                                            status=status))
                    self.assertEqual(self.head(records)["blocking_required_lanes"],
                                     ["qa-reviewer"])

    def test_readiness_label_after_a_delivery_run_selects_no_easier_rule(self) -> None:
        records = self.chain(
            self.event("F-0", "qa-reviewer", "d0", "initial_delivery", 0, ["qa-reviewer"]),
            self.event("F-1", "qa-reviewer", "c0", "readiness", 0, ["qa-reviewer"]),
            self.event("F-1", "implementer", "c1", "repair_start", 1, ["qa-reviewer"],
                       **self.IMPLEMENTER),
        )
        self.assertEqual(subject._finding_origin_phases(records)["F-1"], "readiness")
        self.assert_outcome_refused(
            records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1, [],
                                status="inferred"))

    def test_one_of_two_lanes_cannot_be_dropped_by_inferred_evidence(self) -> None:
        lanes = ["qa-reviewer", "code-reviewer"]
        records = self.chain(
            self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0, lanes,
                       source_lanes=lanes),
            self.event("F-1", "implementer", "c1", "repair_start", 1, lanes,
                       source_lanes=lanes, **self.IMPLEMENTER),
        )
        refusal = self.assert_outcome_refused(
            records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1,
                                ["code-reviewer"], status="inferred", source_lanes=lanes))
        self.assertIn("clear a required lane", refusal)

    def test_lane_less_terminal_reverification_needs_executed_evidence(self) -> None:
        for origin in ("readiness", "initial_delivery"):
            for status in ("inferred", "unverified", "not_applicable"):
                with self.subTest(origin=origin, status=status):
                    records = self.repaired(origin, [], judgment=self.NONBLOCKING)
                    self.assert_outcome_refused(
                        records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1, [],
                                            status=status, judgment=self.NONBLOCKING))
                    self.assertEqual(self.head(records)["repair_execution_state"], "pending")
            with self.subTest(origin=origin, status="executed"):
                records = self.repaired(origin, [], judgment=self.NONBLOCKING)
                rows, refusal = self.apply(
                    records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1, [],
                                        judgment=self.NONBLOCKING))
                self.assertEqual(refusal, "")
                self.assertEqual(
                    self.head([*records, *rows])["repair_execution_state"], "completed")

    def checkpoint_ledger(self, judgment):
        """Two repair cycles; F-C's cycle-2 repair is open and lane-less."""
        return self.chain(
            self.event("F-A", "qa-reviewer", "a0", "initial_delivery", 0, [], judgment=judgment),
            self.event("F-C", "qa-reviewer", "c0", "initial_delivery", 0, [], judgment=judgment),
            self.event("F-A", "implementer", "a1", "repair_start", 1, [], judgment=judgment,
                       **self.IMPLEMENTER),
            self.event("F-A", "qa-reviewer", "a2", "reverification", 1, [], judgment=judgment),
            self.event("F-C", "implementer", "c1", "repair_start", 2, [], judgment=judgment,
                       **self.IMPLEMENTER),
        )

    def test_caller_authored_checkpoint_cannot_complete_a_repair_without_execution(self) -> None:
        for status in ("inferred", "unverified", "not_applicable"):
            with self.subTest(status=status):
                records = self.checkpoint_ledger(self.NONBLOCKING)
                self.assert_outcome_refused(
                    records,
                    self.event("F-C", "qa-reviewer", "c2", "convergence_checkpoint", 2, [],
                               status=status, judgment=self.NONBLOCKING,
                               frozen_boundary=["F-A", "F-C"]),
                    finding_id="F-C")
                self.assertEqual(self.head(records, "F-C")["repair_execution_state"], "pending")
        records = self.checkpoint_ledger(self.NONBLOCKING)
        rows, refusal = self.apply(
            records,
            self.event("F-C", "qa-reviewer", "c2", "convergence_checkpoint", 2, [],
                       judgment=self.NONBLOCKING, frozen_boundary=["F-A", "F-C"]))
        self.assertEqual(refusal, "", "the executed control records as today")
        self.assertEqual(
            self.head([*records, *rows], "F-C")["repair_execution_state"], "completed")

    def test_completed_condition_alone_refuses_a_checkpoint_on_a_terminal_head(self) -> None:
        """The head is already terminal and lane-less, so no lane drops and nothing
        becomes terminal: only `completed` on a head with no lanes left refuses.
        The approval that predates the repair must stay stale."""
        lane = "security-reviewer"
        approval = self.approval(lane, lane)
        records = []
        rows, errors = subject.build_compact_review_event((), approval)
        self.assertEqual(errors, ())
        records.extend(rows)
        for event in (
            self.event("F-A", "qa-reviewer", "a0", "initial_delivery", 0, [],
                       approval_recheck_lanes=[]),
            self.event("F-A", "implementer", "a1", "repair_start", 1, [],
                       approval_recheck_lanes=[], **self.IMPLEMENTER),
            self.event("F-A", "qa-reviewer", "a2", "reverification", 1, [],
                       approval_recheck_lanes=[]),
            self.event("F-C", "qa-reviewer", "c0", "initial_delivery", 0, [],
                       approval_recheck_lanes=[lane]),
            self.event("F-C", "implementer", "c1", "repair_start", 2, [],
                       approval_recheck_lanes=[lane], **self.IMPLEMENTER),
            self.event("F-C", "qa-reviewer", "c2", "reverification", 2, [],
                       approval_recheck_lanes=[lane]),
        ):
            rows, refusal = self.apply(records, event)
            self.assertEqual(refusal, "", event["context_id"])
            records.extend(rows)

        def approval_state(ledger):
            projection = subject.review_authority_projection(
                ledger, [lane], approval_phase="delivery")
            return projection["status_rows"][0]["state"]

        self.assertNotEqual(approval_state(records), "approved")
        head = dict(self.head(records, "F-C"))
        self.assertEqual(head["repair_execution_state"], "completed")
        self.assertEqual(head["blocking_required_lanes"], [])
        refusal = self.assert_outcome_refused(
            records,
            self.event("F-C", "qa-reviewer", "c3", "convergence_checkpoint", 2, [],
                       status="inferred", approval_recheck_lanes=[],
                       frozen_boundary=["F-A", "F-C"]),
            finding_id="F-C")
        self.assertIn("complete a repair", refusal)
        self.assertNotIn("clear a required lane", refusal)
        self.assertNotIn("make a finding terminal", refusal)
        self.assertNotEqual(approval_state(records), "approved")

    def test_inferred_reverification_that_keeps_its_lanes_is_recorded(self) -> None:
        for origin in ("readiness", "initial_delivery"):
            with self.subTest(origin=origin):
                records = self.repaired(origin, ["qa-reviewer"])
                rows, refusal = self.apply(
                    records, self.event("F-1", "code-reviewer", "c2", "reverification", 1,
                                        ["qa-reviewer"], status="inferred"))
                self.assertEqual(refusal, "")
                self.assertEqual(rows[0]["execution_status"], "inferred")
                head = self.head([*records, *rows])
                self.assertEqual(head["blocking_required_lanes"], ["qa-reviewer"])
                self.assertEqual(head["repair_execution_state"], "completed")
                facts = subject.review_authority_projection(
                    [*records, *rows], [], approval_phase="delivery")["finding_facts"]
                fact = next(item for item in facts if item["finding_id"] == "F-1")
                self.assertIs(fact["terminal"], False)

    def test_executed_reverification_clears_the_lane_as_before(self) -> None:
        for origin in ("readiness", "initial_delivery"):
            with self.subTest(origin=origin):
                records = self.repaired(origin, ["qa-reviewer"])
                rows, refusal = self.apply(
                    records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1, []))
                self.assertEqual(refusal, "")
                self.assertEqual(self.head([*records, *rows])["blocking_required_lanes"], [])

    def test_inferred_reclassification_to_invalid_is_refused_on_a_non_blocking_finding(self) -> None:
        records = self.repaired("initial_delivery", [], judgment=self.NONBLOCKING)
        self.assertIs(self.head(records)["blocking"], False)
        invalid = dict(self.NONBLOCKING, validation_status="invalid")
        refusal = self.assert_outcome_refused(
            records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1, [],
                                status="inferred", judgment=invalid))
        self.assertIn("make a finding terminal", refusal)
        self.assertNotIn("complete a repair", refusal)
        rows, executed_refusal = self.apply(
            records, self.event("F-1", "qa-reviewer", "c2", "reverification", 1, [],
                                judgment=invalid))
        self.assertEqual(executed_refusal, "", "the executed control records as today")
        self.assertEqual(self.head([*records, *rows])["repair_execution_state"], "not_required")

    def test_security_unsettled_settlement_follows_the_outcome_rule(self) -> None:
        def opened():
            records = self.unsettled()
            rows, refusal = self.apply(
                records, self.event("F-1", "implementer", "c1", "repair_start", 1, [],
                                    judgment=self.UNSETTLED, **self.IMPLEMENTER))
            self.assertEqual(refusal, "")
            return [*records, *rows]

        records = opened()
        refusal = self.assert_outcome_refused(
            records, self.event("F-1", "security-reviewer", "c2", "reverification", 1, [],
                                status="inferred", judgment=self.SETTLED_NOT_ACTIONABLE))
        self.assertIn("make a finding terminal", refusal)
        for label, judgment, disposition in (
            ("actionable", self.SETTLED_ACTIONABLE, "do_now"),
            ("still unsettled", self.UNSETTLED, subject.SECURITY_UNSETTLED),
        ):
            with self.subTest(label=label):
                records = opened()
                rows, refusal = self.apply(
                    records, self.event("F-1", "security-reviewer", "c2", "reverification", 1,
                                        [], status="inferred", judgment=judgment))
                self.assertEqual(refusal, "")
                head = self.head([*records, *rows])
                self.assertEqual(head["disposition"], disposition)
                self.assertEqual(head["repair_execution_state"], "pending")

    # --- AC-6: the remaining gates keep their outcomes ------------------------------

    def test_blocking_finding_needs_executed_or_inferred_evidence(self) -> None:
        for status in ("unverified", "not_applicable"):
            with self.subTest(status=status):
                rows, refusal = self.apply(
                    [], self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0,
                                   ["qa-reviewer"], status=status))
                self.assertEqual(rows, ())
                self.assertIn("cannot rely on unverified/not_applicable evidence", refusal)
        rows, refusal = self.apply(
            [], self.event("F-1", "qa-reviewer", "c0", "initial_delivery", 0, ["qa-reviewer"],
                           status="inferred"))
        self.assertEqual(refusal, "")
        self.assertIs(self.head(list(rows))["blocking"], True)

    def test_validator_still_rejects_inferred_approval_reassessment_and_dedup(self) -> None:
        approval = executable_evidence(
            "approval-1", "approval:qa-reviewer", claim_kind="approval",
            required_for_approval=True, execution_status="inferred")
        self.assertIn(
            "must be executed in delivery", "\n".join(validate_records([approval]).errors))
        for phase in ("readiness", "delivery"):
            with self.subTest(phase=phase):
                reassessment = executable_evidence(
                    "reassess-1", "F-1", claim_kind="lane_reassessment", phase=phase,
                    execution_status="inferred")
                self.assertIn(
                    "lane reassessment evidence must be executed",
                    "\n".join(validate_records([reassessment]).errors))
        dedup = executable_evidence("dedup-run-0", "dedup-run-0", claim_kind="dedup",
                                    execution_status="inferred")
        result = validate_records([dedup, review_run(candidates=[])])
        self.assertIn("dedup evidence must be executed", "\n".join(result.errors))

    # --- AC-7: records written before the change stay valid -------------------------

    def test_pre_change_record_shapes_still_validate(self) -> None:
        read_only_stored_as_executed = self.chain(
            self.event("F-1", "qa-reviewer", "c0", "readiness", 0, ["qa-reviewer"],
                       status=self.OMIT, limitations="Read-only; no probe executed"))
        self.assertEqual(read_only_stored_as_executed[0]["execution_status"], "executed")
        self.assertEqual(
            subject.validate_review_evidence_records(read_only_stored_as_executed), ())
        finding_evidence = executable_evidence(
            "evidence-synthesis-0", "finding-1", execution_status="inferred",
            public_path_reached=False)
        hand_authored = [
            executable_evidence("dedup-run-0", "dedup-run-0", claim_kind="dedup"),
            finding_evidence,
            review_run(),
            synthesis(),
        ]
        self.assertEqual(validate_records(hand_authored).errors, ())

    # --- AC-9: guidance matches the code -------------------------------------------

    def test_schema_describes_the_optional_status_field(self) -> None:
        finding = subject.review_action_input_schema()["evidence"]["finding"]
        self.assertNotIn("execution_status", finding["required_fields"])
        field = finding["optional_fields"]["execution_status"]
        self.assertEqual(field["allowed_values"], list(subject.EXECUTION_STATUS_MEANINGS))
        self.assertEqual(set(field["allowed_values"]), set(subject.EVIDENCE_STATUSES))
        self.assertEqual(field["default"], "executed")
        self.assertEqual(field["meanings"], dict(subject.EXECUTION_STATUS_MEANINGS))
        self.assertIs(field["required"], False)

    def test_seed_209_states_each_status_meaning_verbatim(self) -> None:
        seed = " ".join(
            (SCRIPTS_ROOT.parent / "seeds" / "209-agent-harness-core.prompt.md")
            .read_text(encoding="utf-8").split())
        self.assertEqual(set(subject.EXECUTION_STATUS_MEANINGS), set(subject.EVIDENCE_STATUSES))
        for status, meaning in subject.EXECUTION_STATUS_MEANINGS.items():
            self.assertIn(f"`{status}`: {meaning}", seed, status)
        for phrase in (
            "`grep` or `code_read`",
            "clears no lane and completes no repair",
            "attests that the approving actor performed its review pass",
            "is `unverified`",
        ):
            self.assertIn(phrase, seed, phrase)
