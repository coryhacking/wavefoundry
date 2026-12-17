"""Project opt-in and downstream workflow routing for the assessment pilot."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import render_agent_surfaces
import review_policy
import vocabulary_profile
from honest_account_hook import CONFIG_KEY
from wave_lint_lib.core_validators import check_workflow_config

KEY = "honest_account_check"
SEED = "180-implement-spec.prompt.md"


class CheckpointPilotTests(unittest.TestCase):
    def test_measurement_preserves_independent_first_observations(self):
        text = (SCRIPTS.parent / "seeds" / SEED).read_text(encoding="utf-8")
        pilot = " ".join(text.split("## Honest assessment pilot")[1].split("## Choose evidence")[0].split())
        self.assertLess(pilot.index("all independent first judgments"), pilot.index("wf action-record assessment-outcome"))
        for instruction in ("Skip read-only work", "same cycle for retries", "work_corrected",
                            "report_qualified", "gap_open", "unknown", "no_gap", "operator review"):
            self.assertIn(instruction, pilot)

    def assert_strict_opt_in(self, text):
        # Pin the complete condition. "true or 1" would pass a substring check.
        self.assertIn(
            f"only if `{KEY}` is the JSON boolean `true`. Otherwise skip the pilot",
            " ".join(text.split()),
        )

    def test_opt_in_is_optional_and_strictly_boolean(self):
        self.assertEqual(CONFIG_KEY, KEY)
        defaults = SCRIPTS.parent / "install/workflow-config.defaults.json"
        shipped = json.loads(defaults.read_text(encoding="utf-8"))
        self.assertIs(shipped.get(KEY, False), False)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "docs/workflow-config.json"
            config.parent.mkdir()
            config.write_text("{}", encoding="utf-8")
            self.assertFalse(any(KEY in msg for msg in check_workflow_config(root)))
            for value in [True, False, "false", "true", 1, 0, None, [], {}]:
                with self.subTest(value=value):
                    config.write_text(json.dumps({KEY: value}), encoding="utf-8")
                    errors = [msg for msg in check_workflow_config(root) if KEY in msg]
                    self.assertEqual(len(errors), 0 if isinstance(value, bool) else 1)

    def test_managed_handoffs_share_one_runtime_switch(self):
        phases = {
            vocabulary_profile.prompt_doc(name): phase
            for name, phase in (
                ("implement-wave", "Implementation"),
                ("review-wave", "Delivery review"),
                ("close-wave", "Whole-wave close"),
            )
        }
        skip = frozenset(set(review_policy.REVIEW_POLICY_SURFACE_BLOCKS) - phases.keys())
        render = render_agent_surfaces.reconcile_review_policy_surfaces
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in phases:
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# Local guidance\n", encoding="utf-8")
            self.assertEqual(set(render(root, skip_paths=skip)), set(phases))
            for rel, phase in phases.items():
                path = root / rel
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("# Local guidance\n"))
                self.assertEqual(text.count(KEY), 1)
                self.assert_strict_opt_in(text)
                self.assertIn("seed 180", text)
                self.assertIn(".wavefoundry/framework/seeds/180-*.prompt.md", text)
                self.assertIn("**Honest assessment pilot**", text)
                self.assertIn(f"**{phase}**", text)
                path.write_text(text.replace(KEY, "obsolete") + "Local suffix\n", encoding="utf-8")
            self.assertEqual(set(render(root, skip_paths=skip)), set(phases))
            for rel in phases:
                text = (root / rel).read_text(encoding="utf-8")
                self.assertEqual(text.count(KEY), 1)
                self.assertTrue(text.endswith("Local suffix\n"))
            self.assertEqual(render(root, skip_paths=skip), [])

    def test_bootstrap_guides_standalone_without_claiming_project_prose(self):
        seed = SCRIPTS.parent / "seeds/100-project-prompt-surface-bootstrap.prompt.md"
        instruction = next(
            line for line in seed.read_text(encoding="utf-8").splitlines()
            if line.strip().startswith("> After verification and before independent review")
        )
        self.assertIn("**Implementation** and **Report**", instruction)
        self.assert_strict_opt_in(instruction)
        self.assertNotIn(vocabulary_profile.prompt_doc("implement-change"),
                         review_policy.REVIEW_POLICY_SURFACE_BLOCKS)

    def test_pilot_keeps_the_first_observation_and_existing_authority(self):
        self.assertEqual(list((SCRIPTS.parent / "seeds").glob("180-*.prompt.md")),
                         [SCRIPTS.parent / "seeds" / SEED])
        seed = (SCRIPTS.parent / "seeds" / SEED).read_text(encoding="utf-8")
        self.assertIn("## Honest assessment pilot\n", seed)
        pilot = " ".join(seed.split("## Honest assessment pilot\n", 1)[1].split("\n## ", 1)[0].split())
        self.assertIn(f'"{KEY}": true', pilot)
        for rule in (
            "at each handoff", "non-boolean", "Enumerate required AC IDs",
            "before corrections", "all independent first judgments",
            "no repairs needed", "withheld verdict", "before the close mutation",
            "A poll or identical retry is not a new handoff.",
            "single-spec close", "already closed waves", "cannot authorize closure",
            "### Honest assessments", "do not publish pending ones",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, pilot)
