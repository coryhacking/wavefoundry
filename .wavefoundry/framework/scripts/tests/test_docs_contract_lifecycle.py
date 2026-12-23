"""Rehearse first-use contract review with scripted verdicts in a packaged project."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from server_tools_support import (
    SCRIPTS_ROOT, _make_repo, declared_wave_doc_gates, integrity_checks,
    load_server, make_declared_wave, review_policy_config,
)
from test_declared_wave_fixtures import fixture_doc_stubs
from test_docs_contract_reviewer import LANE, ROLE, SEED

import build_pack
import render_agent_surfaces
import review_evidence
import review_policy
from subprocess_util import isolated_run
import vocabulary_profile


TARGET = "docs/architecture/contracts/decision-names.md"
COMMAND = "wf lifecycle-id --kind adr --slug sample-decision"
PROMISE = f"`{COMMAND}` prints a stem and creates a decision page."
REPAIR = f"`{COMMAND}` previews a stem without creating a page or reserving the prefix."


class DocsContractLifecycleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = _make_repo(Path(temp.name).resolve())
        config = self.root / "docs/workflow-config.json"
        settings = json.loads(config.read_text(encoding="utf-8"))
        settings["wave_review"] = review_policy_config()
        config.write_text(json.dumps(settings), encoding="utf-8")
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as pack:
            for path, rel in build_pack.collect_files(SCRIPTS_ROOT.parent):
                pack.write(path, rel)
        with zipfile.ZipFile(archive) as pack:
            pack.extractall(self.root)
        render_agent_surfaces.render_agent_surfaces(self.root)
        self.assertFalse((self.root / ROLE).exists())
        self.srv = load_server()
        self.stubs = fixture_doc_stubs()
        self.enterContext(declared_wave_doc_gates(self.srv, self.stubs))

    def ok(self, result):
        self.assertEqual(result["status"], "ok", result["diagnostics"])
        return result["data"]

    def prepare(self):
        made = self.ok(self.srv._change_create_response(
            self.root, "enh", "decision-names", mode="create"))
        change = made["change_id"]
        spec = self.root / made["path"]
        spec.write_text(
            f"# Decision names\n\n{vocabulary_profile.MEMBER_ID_LABEL}: `{change}`\n"
            f"{vocabulary_profile.MEMBER_STATUS_LABEL}: `planned`\n\n"
            "## Rationale\n\nCallers need to know who writes the page.\n\n"
            "## Requirements\n\n1. Describe the ADR command's output and side effects.\n\n"
            "## Scope\n\nDecision naming contract.\n\n"
            "## Acceptance Criteria\n\n- [ ] AC-1: The page claim matches the CLI.\n\n"
            "## Tasks\n\n- [ ] Compare the contract to a CLI invocation.\n\n"
            f"## Serialization Points\n\n- `{TARGET}`\n\n"
            "## AC Priority\n\n| AC | Priority | Rationale |\n| --- | --- | --- |\n"
            "| AC-1 | required | Avoid losing a decision. |\n", encoding="utf-8")
        self.wave, wave_md = make_declared_wave(
            self.srv, self.root, "decision-contract", change_ids=[change],
            ready=True, readiness_run=True, doc_gate_stubs=self.stubs,
            approvals=["council-readiness", "architecture-reviewer", LANE])
        prepared = self.ok(self.srv.wf_prepare_wave_response(self.root, self.wave, mode="create"))
        self.assertIn(LANE, prepared["review_policy"]["required_lanes"])
        self.assertIn(LANE, prepared["review_policy"]["delivery_lanes"])
        self.ok(self.srv.wf_review_wave_response(self.root, self.wave, phase="prepare"))
        return wave_md, wave_md.parent / f"{change}.md"

    def event(self, kind, actor, context, **fields):
        return self.ok(self.srv.wf_review_event_response(
            self.root, self.wave, kind, actor, context, mode="create", **fields))

    def approve(self, key, actor, observed):
        self.event("approval", actor, "delivery-" + key, signoff_key=key,
                   approval_phase="delivery", fresh_context=True, independent=True,
                   integrity_checks=integrity_checks(), evidence={
                       "observed": observed, "artifact_or_test_id": self.id(),
                       **({"intent_fit": "establishes"} if review_evidence.requires_intent_fit(key) else {}),
                   })

    def observe(self, *, expect_match):
        source, brief = review_policy.docs_contract_brief(self.root)
        self.assertEqual(source, SEED)
        self.assertIn("public entry point", brief)
        contract = (self.root / TARGET).read_bytes()
        claim = contract.decode().splitlines()[2]
        self.assertIn(claim, (PROMISE, REPAIR))
        fingerprint = hashlib.sha256(contract).hexdigest()
        decisions = self.root / "docs/architecture/decisions"
        before = set(decisions.iterdir())
        cli = self.root / ".wavefoundry/framework/scripts/wf_cli.py"
        result = isolated_run(
            [sys.executable, "-B", str(cli), *COMMAND.split()[1:]], cwd=self.root,
            env=dict(os.environ, PROJECT_ROOT=str(self.root), REPO_ROOT=str(self.root)),
            capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        stem = result.stdout.strip()
        self.assertRegex(stem, r"^[0-9][a-z0-9]{4}-adr sample-decision$")
        created = (decisions / f"{stem}.md").is_file()
        promises_page = claim == PROMISE
        self.assertEqual(promises_page == created, expect_match, claim)
        self.assertFalse(created)
        self.assertEqual(set(decisions.iterdir()), before)
        return f"{TARGET}:3 sha256={fingerprint}, {source}, stdout={stem}, no page created"

    def finding(self, kind, observed):
        cleared = kind == "reverification"
        self.event(
            "finding", "implementer" if kind == "repair_start" else LANE, kind,
            finding_id="missing-decision-page", run_kind=kind, cycle=int(kind != "initial_delivery"),
            source_lanes=[LANE], blocking_required_lanes=[] if cleared else [LANE],
            approval_recheck_lanes=[LANE], fresh_context=kind != "repair_start",
            independent=kind != "repair_start",
            integrity_checks=integrity_checks(),
            judgment={
                "validation_status": "conforming", "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": False, "contract_relevance": "none",
                "supported_reachability": False, "attacker_reachability": False,
                "authority_domain": "none", "authority_delta": "none",
                "observable_impact": "none", "containment": "preventive",
            } if cleared else {
                "validation_status": "real", "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True, "contract_relevance": "required_ac",
                "supported_reachability": True, "attacker_reachability": False,
                "authority_domain": "integrity", "authority_delta": "low",
                "observable_impact": "material", "containment": "none",
            },
            evidence={
                "proposition": REPAIR if cleared else PROMISE,
                "failure_condition": "A caller relies on an unwritten page.",
                "public_path": "wf lifecycle-id", "command_or_fixture": COMMAND,
                "expected": "Stem only" if cleared else "Stem and decision page",
                "observed": observed, "artifact_or_test_id": self.id(),
                "known_bad_detection_method": "Check for the returned stem plus .md.",
                "limitations": "One ADR slug", "safety_and_authorization": "Temporary project",
                "disposition_rationale": "Only an explicit --create-in request publishes the decision.",
            })

    def assert_missing_lane(self):
        close = self.srv.wf_close_wave_response(self.root, self.wave, mode="dry_run")
        self.assertEqual(close["status"], "error")
        blockers = [d for d in close["diagnostics"] if not d.get("advisory")]
        self.assertCountEqual([d["code"] for d in blockers], [
            "missing_executable_approval_evidence", "missing_required_lane"], blockers)
        for blocker in blockers:
            self.assertIn(LANE, blocker["message"])

    def test_first_contract_requires_delivery_approval_after_repair(self):
        wave_md, spec = self.prepare()
        contract = self.root / TARGET
        contract.parent.mkdir(parents=True, exist_ok=True)
        (self.root / "docs/architecture/decisions").mkdir(parents=True, exist_ok=True)
        contract.write_text(f"# Decision names\n\n{PROMISE}\n", encoding="utf-8")
        self.event("run", "council-chair", "delivery", run_kind="initial_delivery")
        self.approve("architecture-reviewer", "architecture-reviewer", "Contract placement checked.")
        self.approve("council-delivery", "council-chair", "Delivery scope checked.")
        failed = self.observe(expect_match=False)
        self.finding("initial_delivery", failed)
        review = self.srv.wf_review_wave_response(self.root, self.wave)
        self.assertEqual(review["status"], "error")
        self.assertTrue(any(d["code"] == "missing_required_lane" and
                            "missing-decision-page" in d["message"] for d in review["diagnostics"]),
                        review["diagnostics"])
        self.finding("repair_start", failed)
        contract.write_text(f"# Decision names\n\n{REPAIR}\n", encoding="utf-8")
        verified = self.observe(expect_match=True)
        self.finding("reverification", verified)
        for path in (wave_md, spec):
            text = path.read_text(encoding="utf-8")
            label = vocabulary_profile.MEMBER_STATUS_LABEL
            text = text.replace(f"{label}: `planned`", f"{label}: `complete`")
            path.write_text(text.replace("- [ ]", "- [x]"), encoding="utf-8")
        self.approve("operator-signoff", "operator", "Fixture closure authorized after repair.")
        self.assert_missing_lane()
        with wave_md.open("a", encoding="utf-8") as stream:
            stream.write(f"\n## TechDocs check\n\n- technical-writer: approved `{TARGET}` page layout.\n")
        writer = self.srv.wf_review_event_response(
            self.root, self.wave, "approval", "technical-writer", "techdocs", mode="create",
            signoff_key=LANE, approval_phase="delivery", fresh_context=True, independent=True,
            integrity_checks=integrity_checks(),
            evidence={"observed": "TechDocs page layout checked.", "artifact_or_test_id": TARGET})
        self.assertEqual(writer["status"], "error", writer["diagnostics"])
        self.assertIn(f"approval actor must be `{LANE}`", writer["diagnostics"][0]["message"])
        self.assert_missing_lane()
        self.approve(LANE, LANE, verified)
        self.ok(self.srv.wf_review_wave_response(self.root, self.wave))
        close = self.srv.wf_close_wave_response(self.root, self.wave, mode="dry_run")
        self.assertEqual(close["status"], "dry_run", close["diagnostics"])
