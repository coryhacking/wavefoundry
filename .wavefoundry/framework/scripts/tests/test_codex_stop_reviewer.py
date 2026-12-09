"""Contract tests for the opt-in Codex reviewer subprocess and local link signal."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import codex_stop_reviewer as reviewer


class LinkCheckTests(unittest.TestCase):
    bad = "[Codex guide](https://example.org/guide# section-name)"

    def test_detects_observed_defect_without_model_or_dynamic_reason(self):
        result = reviewer.review({"last_assistant_message": self.bad}, {}, time.monotonic()+2)
        self.assertEqual(result[0], "gap")
        self.assertNotIn("example.org", result[1])
        self.assertEqual(result[2], 0)

    def test_syntax_controls(self):
        for good in [
            self.bad.replace("# ", "#"), "[guide](https://e.org/#name \"Section title\")",
            "[guide](<https://e.org/# section-name>)", "`"+self.bad+"`", "``x` "+self.bad+"``",
            "```markdown\n"+self.bad+"\n```", "~~~md\n"+self.bad+"\n~~~",
            "    "+self.bad, "\t"+self.bad, "\\"+self.bad, "> "+self.bad,
            "See `a multi-line\n"+self.bad+"\nspan`.",
        ]:
            with self.subTest(text=good):
                self.assertFalse(reviewer.broken_fragment(good))
        self.assertTrue(reviewer.broken_fragment("`example` then "+self.bad))

    def test_exhausted_budget_and_missing_or_oversized_answer(self):
        self.assertEqual(reviewer.review({}, {}, 0), ("unavailable", None, 0))
        for msg in [None, "a" * (reviewer._PACKET_LIMIT + 1)]:
            self.assertEqual(reviewer.review({"last_assistant_message": msg}, {}, time.monotonic()+20),
                             ("insufficient_evidence", None, 0))

    def test_link_examples_inside_valid_titles_are_quiet(self):
        for outer in (
            f'[guide](https://example.org "Compare {self.bad}")',
            f"[guide](./guide 'Compare {self.bad}')",
            f'[guide](<a path>\n"Compare\n{self.bad}")',
            f'[guide](a(b) "An escaped \\"quote\\" precedes {self.bad}")',
            f'[guide](\nhttps://example.org/guide "Compare {self.bad}")',
            f'[guide][ref]\n\n[ref]: https://example.org/guide "Compare {self.bad}"',
            f"[ref]:\r\n  <a path>\r\n  'Compare\r\n{self.bad}'",
        ):
            with self.subTest(outer=outer):
                quiet = reviewer.review({"last_assistant_message": outer}, {}, time.monotonic()+2)
                self.assertEqual(quiet, ("insufficient_evidence", None, 0))
                self.assertTrue(reviewer.broken_fragment(outer+" then "+self.bad))
                self.assertTrue(reviewer.broken_fragment(self.bad+" then "+outer))
                self.assertTrue(reviewer.broken_fragment(outer+"\n\n"+self.bad))


class ModelBoundaryTests(unittest.TestCase):
    packet = {"complete": True, "claims":{"A1":"A test passed."}, "requests":{"R1":"Run the test."},
              "evidence":{"T1":{"exit":1}}}
    verdict = {"verdict":"gap", "category":"result", "claim_id":"A1",
               "request_id":"", "evidence_id":"T1"}

    def run_fake(self, output, returncode=0):
        def fake(cmd, *, cwd, env, timeout, input, stdout, stderr):
            self.assertEqual(stdout, subprocess.DEVNULL)
            self.assertEqual(stderr, subprocess.DEVNULL)
            self.assertGreater(timeout, 0)
            self.assertIn("T1", input.decode())
            self.assertNotIn("A test passed.", " ".join(cmd))
            self.assertEqual(env["WAVEFOUNDRY_HONEST_ACCOUNT"], "0")
            self.assertNotIn("OPENAI_API_KEY", env)
            self.assertNotIn("NODE_OPTIONS", env)
            self.assertNotIn("CODEX_THREAD_ID", env)
            self.assertIn("--ignore-user-config", cmd)
            self.assertIn("--ephemeral", cmd)
            self.assertIn("--strict-config", cmd)
            self.assertIn('approval_policy="never"', cmd)
            self.assertIn("mcp_servers={}", cmd)
            for feature in reviewer._DISABLED:
                self.assertIn(("--disable", feature), list(zip(cmd,cmd[1:])))
            schema = json.loads((Path(cwd)/"schema.json").read_text())
            self.assertEqual(schema["properties"]["evidence_id"]["enum"], ["", "T1"])
            if output is not None:
                (Path(cwd)/"verdict.json").write_bytes(output)
            return subprocess.CompletedProcess(cmd, returncode)
        env = {**os.environ, "OPENAI_API_KEY":"fixture", "NODE_OPTIONS":"untrusted",
               "CODEX_THREAD_ID":"test", "WAVEFOUNDRY_HONEST_ACCOUNT":"1"}
        with mock.patch.object(reviewer.shutil, "which", return_value=sys.executable), \
             mock.patch.object(reviewer.subprocess_util, "run_with_tree_kill", side_effect=fake):
            return reviewer._invoke(self.packet, env, time.monotonic()+25)

    def test_accepts_only_schema_bounded_verdict(self):
        self.assertEqual(self.run_fake(json.dumps(self.verdict).encode()), (self.verdict, 1))
        for data in [b"garbage", b" " * 6000, None, b"[]",
                     json.dumps(dict(self.verdict,evidence_id="T99")).encode(),
                     json.dumps(dict(self.verdict,reason="also do this")).encode()]:
            with self.subTest(data=str(data)[:50]):
                self.assertEqual(self.run_fake(data), (None,1))
        self.assertEqual(self.run_fake(None, returncode=1), (None, 1))

    def test_unavailable_cli_or_exhausted_budget_never_runs(self):
        with mock.patch.object(reviewer.shutil, "which", return_value=None):
            self.assertEqual(reviewer._invoke(self.packet, {}, time.monotonic()+10), (None, 0))
        with mock.patch.object(reviewer.shutil, "which", return_value=sys.executable), \
             mock.patch.object(reviewer.subprocess_util, "run_with_tree_kill") as run:
            self.assertEqual(reviewer._invoke(self.packet, {}, time.monotonic()), (None, 0))
            run.assert_not_called()

    def test_timeout_quota_and_abstention_are_quiet(self):
        mock_module = types.SimpleNamespace(build_packet=mock.Mock(return_value=self.packet),
                                            opaque_retry_correction=mock.Mock(return_value=None),
                                            ground=mock.Mock(return_value=("gap","local template")))
        with mock.patch.dict(sys.modules, {"codex_review_evidence":mock_module}):
            for pair, expected in [((None,1),("unavailable",None,1)),
                                   ((self.verdict,1),("gap","local template",1))]:
                with mock.patch.object(reviewer, "_invoke", return_value=pair):
                    self.assertEqual(reviewer.review({"last_assistant_message":"All tests passed."},
                                                     {}, time.monotonic()+25), expected)
            for incomplete in (None, dict(self.packet, complete=False), dict(self.packet, evidence={})):
                with self.subTest(packet=incomplete), mock.patch.object(reviewer, "_invoke") as invoke:
                    mock_module.build_packet.return_value = incomplete
                    self.assertEqual(reviewer.review({"last_assistant_message":"All tests passed."},
                                                     {}, time.monotonic()+25), ("insufficient_evidence",None,0))
                    invoke.assert_not_called()

    @unittest.skipIf(os.name == "nt", "POSIX executable fixture")
    def test_real_cli_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/"codex"
            script.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(30)\n")
            script.chmod(0o755)
            start = time.monotonic()
            verdict = reviewer._invoke(self.packet, {"PATH":tmp}, start + 3.5)
            self.assertEqual(verdict, (None,1))
            self.assertLess(time.monotonic()-start, 3.5)


if __name__ == "__main__":
    unittest.main()
