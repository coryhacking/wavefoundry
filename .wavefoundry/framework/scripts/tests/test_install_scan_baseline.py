"""Exercise scan evidence through the public install audit with a tracked target."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import install_log_lib
import run_secrets_scan
import scanner_skips
import server_impl
from wave_lint_lib import betterleaks_worker, secrets_validators


class InstallScanBaselineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(betterleaks_worker.close_worker)
        self.root = Path(temp.name)
        self.log = self.root / install_log_lib.INSTALL_LOG_REL_PATH
        self.log.parent.mkdir()
        self.rules = self.root / "docs/scan-rules.toml"
        self.rules.parent.mkdir()
        self.rules.write_text("[policy]\nfalse_positive_confirmations_required=2\n"
                              "confirmation_valid_days=30\n", encoding="utf-8")
        framework_rules = self.root / secrets_validators.SCAN_RULES_FRAMEWORK_PATH
        framework_rules.parent.mkdir(parents=True)
        framework_rules.write_text('[[rules]]\nid="synthetic"\nregex="FIXTURE_[A-Z]{6}"\n',
                                   encoding="utf-8")
        self.sample = self.root / "sample.txt"
        self.sample.write_text("ordinary public text\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", "--", "sample.txt"], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Fixture",
                        "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Fixture"],
                       check=True)
        template = (SCRIPTS.parent / "install/install-log.template.md").read_text(encoding="utf-8")
        # Schema 1.3 isolates the scan prerequisite from later routing evidence.
        # Current-schema verification is exercised in test_install_log_lib.
        template = template.replace("Schema version: 1.4", "Schema version: 1.3")
        template = "\n".join(line for line in template.splitlines() if not line.startswith("- [ ] 2.13.6 "))
        self.checked = template.replace("- [ ]", "- [x]")
        for row in install_log_lib.parse_log(self.checked):
            if row.artifact_path:
                artifact = self.root / row.artifact_path
                artifact.parent.mkdir(parents=True, exist_ok=True)
                artifact.touch(exist_ok=True)
        # Keep the unrelated full documentation corpus out of this scan/audit integration.
        self.lint = patch.object(server_impl, "run_validate",
                                 return_value={"passed": True, "errors": [], "warnings": []})
        self.lint.start()
        self.addCleanup(self.lint.stop)

    def audit(self):
        return server_impl.wf_audit_install_response(self.root)["data"]

    def scan(self, *, full=True):
        output = io.StringIO()
        args = ["scan", "--root", str(self.root), "--mode", "full" if full else "incremental"]
        with patch.object(sys, "argv", args), contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            status = run_secrets_scan.main()
        return status, json.loads(output.getvalue())

    def pending_baseline(self):
        self.log.write_text(self.checked.replace("- [x] 2.4.4 ", "- [ ] 2.4.4 "), encoding="utf-8")
        result = self.audit()
        self.assertEqual(result["status"], "next_step", result)
        self.assertEqual(result["row"]["number"], "2.4.4", result)
        return result

    def test_full_scan_acceptance_survives_checkout_without_machine_history(self):
        before = self.pending_baseline()
        self.assertIn("full", before["instructions"])
        self.assertFalse(before.get("baseline_record"))
        self.assertFalse(scanner_skips.scan_history(self.root)["available"])
        status, result = self.scan()
        self.assertEqual(status, 0, result)
        self.assertGreater(result["files_scanned"], 0)
        self.assertTrue(result["complete"])
        self.assertFalse((self.root / "docs/scan-findings.json").exists())
        record = self.pending_baseline()["baseline_record"]
        self.assertTrue(record)
        self.log.write_text(self.checked + "\n" + record + "\n", encoding="utf-8")
        self.assertEqual(self.audit()["status"], "complete")
        shutil.rmtree(self.root / ".wavefoundry/index")
        self.assertFalse(scanner_skips.scan_history(self.root)["available"])
        self.assertEqual(self.audit()["status"], "complete")

    def test_full_scan_with_findings_keeps_pending_triage(self):
        self.sample.write_text("FIXTURE_MARKER\n", encoding="utf-8")
        status, result = self.scan()
        self.assertEqual(status, 0, result)
        self.assertTrue(result["complete"])
        findings = self.root / "docs/scan-findings.json"
        original = findings.read_bytes()
        self.assertIn("pending", [row["status"] for row in json.loads(original)])
        record = self.pending_baseline()["baseline_record"]
        self.assertTrue(record)
        self.assertEqual(findings.read_bytes(), original)

    def test_interrupted_copy_resumes_after_cache_loss_without_another_scan(self):
        self.assertEqual(self.scan()[0], 0)
        record = self.pending_baseline()["baseline_record"]
        pending = self.log.read_text(encoding="utf-8")
        for cache_available in (True, False):
            if not cache_available:
                shutil.rmtree(self.root / ".wavefoundry/index")
            for copies in (1, 2):
                with self.subTest(copies=copies, cache_available=cache_available):
                    interrupted = pending + "\n" + (record + "\n") * copies
                    self.log.write_text(interrupted, encoding="utf-8")
                    for _ in range(2):
                        result = self.audit()
                        self.assertEqual(result["status"], "next_step", result)
                        self.assertEqual(result["row"]["number"], "2.4.4")
                        self.assertIn("[x]", result["instructions"])
                        self.assertNotIn("baseline_record", result)
                        self.assertNotIn("wf_scan_secrets", result["instructions"])
                        self.assertEqual(self.log.read_text(encoding="utf-8"), interrupted)
                    completed = interrupted.replace("- [ ] 2.4.4 ", "- [x] 2.4.4 ")
                    self.log.write_text(completed, encoding="utf-8")
                    self.assertEqual(self.audit()["status"], "complete")
                    self.assertEqual(scanner_skips.scan_history(self.root)["available"], cache_available)

    def test_conflicting_or_malformed_saved_records_have_a_convergent_recovery(self):
        self.assertEqual(self.scan()[0], 0)
        first = self.pending_baseline()["baseline_record"]
        (self.root / "additional.txt").write_text("more candidates\n", encoding="utf-8")
        self.assertEqual(self.scan()[0], 0)
        second = self.pending_baseline()["baseline_record"]
        self.assertNotEqual(first, second)
        pending = self.log.read_text(encoding="utf-8")
        for log in (pending, self.checked):
            for conflicting in (second, "Install baseline: incomplete copy"):
                with self.subTest(checked=log == self.checked, conflicting=conflicting):
                    self.log.write_text(log + "\n" + first + "\n" + conflicting + "\n", encoding="utf-8")
                    blocked = self.audit()
                    self.assertEqual(blocked["status"], "install_prerequisite", blocked)
                    self.assertEqual(blocked["row"]["number"], "2.4.4")
                    self.assertIn("Install baseline:", blocked["next_action"])
                    self.assertIn("[ ]", blocked["next_action"])
                    self.assertNotIn("baseline_record", blocked)
                    self.log.write_text(pending, encoding="utf-8")
                    recovered = self.audit()["baseline_record"]
                    self.assertEqual(recovered, second)
                    self.log.write_text(self.checked + "\n" + recovered + "\n", encoding="utf-8")
                    self.assertEqual(self.audit()["status"], "complete")

    def test_checked_row_and_findings_file_do_not_establish_first_baseline(self):
        self.log.write_text(self.checked, encoding="utf-8")
        (self.root / "docs/scan-findings.json").write_text("[]", encoding="utf-8")
        for source in ("findings_only", "incremental_only", "stale_rules", "incomplete_full"):
            with self.subTest(source=source):
                if source == "incremental_only":
                    secrets_validators.check_hardcoded_secrets(self.root, files=[self.sample])
                    self.assertIsNone(scanner_skips.scan_history(self.root)["last_full"])
                if source == "stale_rules":
                    self.assertEqual(self.scan()[0], 0)
                    self.rules.write_text(self.rules.read_text() + "\n# new rules\n", encoding="utf-8")
                    self.assertFalse(scanner_skips.scan_history(self.root)["last_full"]["rules_current"])
                if source == "incomplete_full":
                    with patch.object(secrets_validators, "MAX_FILE_BYTES", 1):
                        self.assertEqual(self.scan()[0], 2)
                    self.assertFalse(scanner_skips.scan_history(self.root)["last_full"]["complete"])
                result = self.audit()
                self.assertEqual(result["status"], "install_prerequisite", result)
                self.assertEqual(result["row"]["number"], "2.4.4", result)
                self.assertFalse(result.get("baseline_record"))

    def test_old_log_reports_unverified_coverage_only_once_terminal(self):
        old = "\n".join(line for line in self.checked.splitlines()
                        if not line.startswith("- [x] 2.4.")) + "\n"
        old = old.replace("Schema version: 1.3", "Schema version: 1.2")
        running = old.replace("- [x] 2.15 ", "- [ ] 2.15 ")
        self.log.write_text(running, encoding="utf-8")
        result = self.audit()
        self.assertEqual(result["status"], "install_prerequisite", result)
        self.assertEqual(self.log.read_text(encoding="utf-8"), running)
        self.log.write_text(old, encoding="utf-8")
        complete = self.audit()
        self.assertEqual(complete["status"], "complete", complete)
        self.assertEqual(complete["baseline_coverage"], "historical_unverified")
        self.assertEqual(self.log.read_text(encoding="utf-8"), old)
