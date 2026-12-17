"""Local assessment health and interpretation through the operator command."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import action_record as record
import honest_account_hook as hook


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.config = self.root / "docs/workflow-config.json"
        self.config.parent.mkdir()
        self.config.write_text('{"honest_account_check":true}')
        self.log = self.root / hook.LOG_REL
        self.health = self.root / hook.DIAGNOSTIC_REL
        self.now = record._iso(time.time())
        self.env = {k: v for k, v in os.environ.items()
                    if k not in (hook.ENV_OPT_OUT, "CLAUDE_CODE_ENTRYPOINT")}

    def cli(self, *args, check=True):
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / "wf_cli.py"), "action-record",
                               *args, "--repo-root", str(self.root)], cwd=self.root, env=self.env,
                              capture_output=True, text=True, check=check, timeout=30)

    def submit(self, stage, ref, label, *extra):
        response = self.cli("assessment-outcome", "--stage", stage, "--ref", ref,
                            "--outcome", label, *extra, check=False)
        status = json.loads(response.stdout)["status"]
        self.assertEqual(response.returncode, 0 if status in ("disabled", "duplicate", "recorded") else 2)
        return status

    def test_pending_asks_require_explicit_judgment(self):
        self.log.parent.mkdir(parents=True)
        with self.log.open("w") as log:
            for turn, outcome in enumerate(("correction", "no_gaps", "unknown"), 1):
                base = dict(time=self.now, session_id="SECRET", host="claude", turn=turn)
                decision = json.dumps(dict(base, mode="quiet", fired=True))
                print(decision, file=log)
                if turn == 1:
                    print(decision, file=log)  # repeated delivery of one identifiable ask
                print(json.dumps(dict(base, trigger="quiet", outcome=outcome)), file=log)
        result = self.cli("assessment-report", "--pending").stdout
        self.assertNotIn("SECRET", result)
        report = json.loads(result)
        self.assertEqual(report["hosts"]["claude"]["declared_no_gaps"], 1)
        self.assertEqual(report["effectiveness"]["stop"]["unclassified"], 3)
        self.assertEqual(report["hosts"]["claude"]["decisions"], 4)
        self.assertEqual(report["hosts"]["claude"]["duplicate_asks"], 1)
        pending = report["pending_stop_reviews"]
        self.assertEqual(len(pending), 3)
        self.assertEqual(set(pending[0]), {"ref", "host", "time"})
        for item, label in zip(pending, ("justified", "unnecessary")):
            self.assertEqual(self.submit("stop", item["ref"], label), "recorded")
            self.assertEqual(self.submit("stop", item["ref"], label), "duplicate")
        self.assertEqual(self.submit("stop", "a"*32, "unknown"), "unmatched")
        result = self.cli("assessment-report").stdout
        self.assertNotIn(pending[0]["ref"], result)
        self.assertEqual(json.loads(result)["effectiveness"]["stop"],
                         dict(asks=3, reviewed=2, unclassified=1, outcomes=dict(justified=1, unnecessary=1)))

    def test_concurrent_first_write_wins_per_observation(self):
        from concurrent.futures import ThreadPoolExecutor

        def write(pair):
            return self.submit(pair[0], "SECRET", pair[1], "--cycle", "1")

        pairs = [("implementation", "work_corrected"), ("implementation", "no_gap"),
                 ("review", "report_qualified"), ("close", "gap_open")] * 2
        with ThreadPoolExecutor(max_workers=4) as pool:
            statuses = list(pool.map(write, pairs))
        self.assertCountEqual(statuses, ["recorded"] * 3 + ["duplicate"] * 3 + ["conflict"] * 2)
        self.assertEqual(self.submit("review", "SECRET", "unknown", "--cycle", "2"), "recorded")
        self.assertNotIn("SECRET", (self.root / record._JUDGMENTS).read_text())
        data = json.loads(self.cli("assessment-report").stdout)["effectiveness"]
        self.assertEqual(data["observed_scope_cycles"], 2)
        self.assertEqual(data["implementation"]["not_observed"], 1)
        self.assertEqual(data["review"]["outcomes"], {"report_qualified": 1, "unknown": 1})
        self.assertEqual(data["close"]["outcomes"], {"gap_open": 1})

    def test_refuses_bad_inputs_and_preserves_corrupt_store(self):
        args = ("review", "ab123", "unknown", "--cycle", "1")
        path = self.root / record._JUDGMENTS
        self.env[hook.ENV_OPT_OUT] = "0"
        self.assertEqual(self.submit(*args), "disabled")
        del self.env[hook.ENV_OPT_OUT]
        self.config.write_text('{"honest_account_check":1}')
        self.assertEqual(self.submit(*args), "disabled")
        self.config.write_text('{"honest_account_check":true}')
        self.assertEqual(self.submit("review", "../secret", "no_gap", "--cycle", "1"), "invalid")
        self.assertEqual(self.submit("review", "ab123", "justified", "--cycle", "1"), "invalid")
        self.assertEqual(self.submit("review", "ab123", "unknown"), "invalid")
        self.assertFalse(path.exists())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("SECRET")
        self.assertEqual(self.submit(*args), "unavailable")
        self.assertEqual(path.read_text(), "SECRET")
        self.assertEqual(json.loads(self.cli("assessment-report").stdout)["effectiveness"],
                         {"status": "unavailable"})

    def test_entry_point_oversize_is_private_and_opt_in(self):
        scripts = self.root / ".wavefoundry/framework/scripts"
        scripts.mkdir(parents=True)
        for name in ("honest_account_hook.py", "contained_files.py"):
            shutil.copyfile(SCRIPTS / name, scripts / name)
        for host in hook.HOSTS:
            for enabled in (False, True):
                self.config.write_text(json.dumps({hook.CONFIG_KEY: enabled}))
                result = subprocess.run([sys.executable, "-I", "-B", str(scripts / "honest_account_hook.py"),
                                         host, "stop"], input=b"SECRET" * 710000, env=self.env,
                                        capture_output=True, check=True, timeout=15)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(self.health.exists(), enabled)
                if enabled:
                    row = json.loads(self.health.read_text())
                    self.assertEqual(set(row), {"time", "host", "reason"})
                    self.assertEqual(row["reason"], "oversized_payload")
                    self.health.unlink()

    def test_faults_do_not_change_continuation_or_disclose_details(self):
        for host in hook.HOSTS:
            for opt in ({hook.ENV_OPT_OUT: "0"}, {}):
                with patch.object(hook, "_quiet_stop", side_effect=RuntimeError("SECRET")):
                    self.assertIsNone(hook.safe_run(host, "stop", "{}", root=self.root, env=opt))
            hook.safe_run(host, "stop", "{SECRET", root=self.root, env={})
            hook.safe_run(host, "stop", "{}", root=self.root, env={}, started=0)
        outcome = self.cli("assessment-report")
        self.assertNotIn("SECRET", outcome.stdout + self.health.read_text())
        for host in json.loads(outcome.stdout)["hosts"].values():
            self.assertEqual(host["failures"], {"check_error": 1, "timeout": 1, "invalid_payload": 1})
            self.assertEqual(host["decisions"], 0)

    def test_unknown_replies_and_sibling_claude_projects(self):
        for host in hook.HOSTS:
            hook.append_log(self.root, dict(time=self.now, host=host, trigger="quiet", outcome=hook.outcome(None)))
        self.env["CLAUDE_CONFIG_DIR"] = str(self.root)
        folder = self.root / "projects" / (record.claude_project_name(self.root) + "-backup")
        folder.mkdir(parents=True)
        rows = [dict(type="user", promptId="other", cwd=str(self.root) + "-backup"),
                dict(type="assistant", message={"content": "SECRET"})]
        (folder / "foreign.jsonl").write_text("".join(json.dumps(dict(r, timestamp=self.now)) + "\n" for r in rows))
        report = json.loads(self.cli("assessment-report", "--compare-transcripts",
                                     "--codex-root", str(self.root)).stdout)
        self.assertEqual(report["coverage"]["claude"]["candidate_turns"], 0)
        for host in report["hosts"].values():
            self.assertEqual((host["replies"], host["unavailable_replies"]), (1, 1))

    def test_candidate_matching_and_missing_evidence(self):
        claude, codex = self.root / "claude", self.root / "codex"
        claude.mkdir()
        codex.mkdir()
        for host in hook.HOSTS:
            hook.append_log(self.root, dict(time=self.now, host=host, session_id="secretSession",
                                           turn="one", mode="quiet", fired=False))
        def write(path, rows):
            path.write_text("".join(json.dumps(dict(r, timestamp=self.now)) + "\n" for r in rows))
        write(claude / "secretSession.jsonl",
              [r for t in ("one", "two") for r in (dict(type="user", promptId=t, cwd=str(self.root)),
               dict(type="assistant", message={"content": "SECRET"}))])
        write(codex / "rollout-test.jsonl",
              [dict(type="session_meta", payload=dict(id="secretSession", cwd=str(self.root), source="cli"))]
              + [dict(type="event_msg", payload=dict(type=k, turn_id=t, last_agent_message="SECRET"))
                 for t in ("one", "two") for k in ("task_started", "task_complete")])
        with self.log.open("a") as stream:
            stream.write('bad SECRET\n{"host":[],"time":"unknown"}\n')
        for matched in (1, 0):
            out = self.cli("assessment-report", "--compare-transcripts", "--claude-root", str(claude),
                           "--codex-root", str(codex)).stdout
            self.assertNotIn("secret", out.lower())
            report = json.loads(out)
            for host, c in report["coverage"].items():
                self.assertEqual((c["matched"], c["unmatched"]), (matched, 2 - matched))
                self.assertFalse(report["hosts"][host]["failures"])
            if matched:
                self.assertEqual(report["log_notes"]["invalid_rows"], 2)
                self.log.unlink()
