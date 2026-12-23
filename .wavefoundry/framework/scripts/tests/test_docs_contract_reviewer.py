"""Conditional provisioning and first-use dispatch against the shipped role."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build_pack
from record_layout_support import waves_dir
import lifecycle_gate_support
import render_agent_surfaces as renderer
import review_policy as policy
import vocabulary_profile


LANE = "docs-contract-reviewer"
SEED = ".wavefoundry/framework/seeds/241-docs-contract-reviewer.prompt.md"
ROLE = "docs/agents/docs-contract-reviewer.md"


class DocsContractReviewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Exercise distribution membership, without writing release metadata.
        cls.archive = io.BytesIO()
        with zipfile.ZipFile(cls.archive, "w") as pack:
            for path, rel in build_pack.collect_files(SCRIPTS.parent):
                if rel.startswith(".wavefoundry/framework/seeds/"):
                    pack.write(path, rel)

    def project(self, config):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        with zipfile.ZipFile(self.archive) as pack:
            pack.extractall(root)
        index = root / "docs/architecture/contracts/index.md"
        index.parent.mkdir(parents=True)
        index.write_text("# Contracts\n", encoding="utf-8")
        config["wave_review"] = {"enabled": True, "delivery_mode": "targeted"}
        (root / "docs/workflow-config.json").write_text(json.dumps(config), encoding="utf-8")
        return root

    def rosters(self, root, *, requested=(), target="src/app.py"):
        config = json.loads((root / "docs/workflow-config.json").read_text(encoding="utf-8"))
        results = {
            phase: policy.select_required_review_lanes(
                requested_lanes=requested, project_lanes=policy.project_lanes_for_phase(config, phase),
                change_texts=(f"## Serialization Points\n\n- `{target}`\n",),
            )
            for phase in ("prepare", "close")
        }
        # Compare with the actual read-only Prepare computation. No event or
        # lifecycle operation runs, and no role becomes an input to selection.
        change = "26abc-enh checkout"
        state, errors = lifecycle_gate_support._prepare_policy_state(
            root, waves_dir(root) / "26def test" / vocabulary_profile.RECORD_FILENAME,
            "- Requested review lanes: " + ", ".join(requested), [change], {},
            change_text_overrides={change: f"## Serialization Points\n\n- `{target}`\n"},
            validated_records=[],
        )
        self.assertFalse(errors)
        self.assertEqual(state["required_lanes"], list(results["prepare"][0]))
        self.assertEqual(state["delivery_lanes"], list(results["close"][0]))
        self.assertEqual(state["reasons"], {k: list(v) for k, v in results["prepare"][1].items()})
        return results

    def test_render_and_upgrade_supply_only_configured_phases(self):
        for phase in ("prepare", "close", "both"):
            for upgrade in (False, True):
                with self.subTest(phase=phase, upgrade=upgrade):
                    config = ({"required_review_lanes": [LANE]} if phase == "both" else
                              {"phase_gates": {phase: {"required_lanes": [LANE]}}})
                    root = self.project(config)
                    before = self.rosters(root)
                    for name, (lanes, reasons) in before.items():
                        self.assertEqual(LANE in lanes, phase in (name, "both"))
                        if LANE in lanes:
                            self.assertEqual(reasons[LANE], ("required by project policy",))
                    render = renderer.render_agent_surfaces
                    self.assertIn(ROLE, render(root, upgrade_baselines=upgrade))
                    text = (root / ROLE).read_text(encoding="utf-8")
                    self.assertTrue(text.startswith((root / SEED).read_text(encoding="utf-8")))
                    for part in ("Role: docs-contract-reviewer", "Category: review", "## Tool posture",
                                 "counterexample", "public entry point", "controlling seed", "## Verdict",
                                 renderer.REVIEW_PROTOCOL_MARKER_BEGIN, renderer.REVIEW_PROTOCOL_MARKER_END):
                        self.assertEqual(text.count(part), 1, part)
                    self.assertEqual(self.rosters(root), before)
                    self.assertEqual(render(root, upgrade_baselines=upgrade), [])

    def test_later_selection_uses_installed_seed_without_writing(self):
        root = self.project({})
        options = ({}, {"requested": (LANE,)}, {"target": "docs/architecture/contracts/payments.md"})
        before = [self.rosters(root, **opts) for opts in options]
        renderer.render_agent_surfaces(root)
        self.assertEqual(before, [self.rosters(root, **opts) for opts in options])
        for i, result in enumerate(before):
            for lanes, reasons in result.values():
                self.assertEqual(LANE in lanes, i > 0)
                if i:
                    self.assertIn("requested" if i == 1 else "risk trigger", reasons[LANE][0])
        prompt = root / vocabulary_profile.prompt_doc("review-wave")
        self.assertIn(SEED, prompt.read_text(encoding="utf-8"))
        seed = root / SEED
        self.assertEqual(policy.docs_contract_brief(root), (SEED, seed.read_text(encoding="utf-8")))
        seed.write_text("# Pointer\nSee seed 050.\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "incomplete seed"):
            policy.docs_contract_brief(root)
        seed.unlink()
        with self.assertRaisesRegex(ValueError, "241-docs-contract-reviewer"):
            policy.docs_contract_brief(root)
        self.assertFalse((root / ROLE).exists())

    def test_existing_instructions_and_broken_markers(self):
        root = self.project({})
        role = root / ROLE
        role.parent.mkdir(parents=True)
        prefix = b"# Local\r\nCheck warehouse returns.  \r\n"
        suffix = b"\r\nKeep this.  \r\n"
        begin = renderer.REVIEW_PROTOCOL_MARKER_BEGIN.encode()
        end = renderer.REVIEW_PROTOCOL_MARKER_END.encode()
        role.write_bytes(prefix + begin + b"\r\nold\r\n" + end + suffix)
        renderer.render_agent_surfaces(root)
        self.assertEqual(role.read_bytes().partition(begin)[0], prefix)
        self.assertEqual(role.read_bytes().partition(end)[2], suffix)
        self.assertEqual(renderer.render_agent_surfaces(root), [])
        self.assertNotIn(LANE, self.rosters(root)["prepare"][0])
        source, instructions = policy.docs_contract_brief(root)
        self.assertEqual(source, ROLE)
        self.assertIn("Check warehouse returns.", instructions)
        role.write_bytes(prefix + begin + suffix)
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            renderer.render_agent_surfaces(root)
        self.assertIn("malformed executable-review-evidence", error.getvalue())
        self.assertEqual(role.read_bytes(), prefix + begin + suffix)
        with self.assertRaisesRegex(ValueError, "malformed"):
            policy.docs_contract_brief(root)

    def test_local_mapping_prevents_duplicate_and_conflict_blocks_dispatch(self):
        root = self.project({"required_review_lanes": [LANE]})
        local = "docs/agents/local.md"
        (root / local).parent.mkdir(parents=True)
        body = "Role: docs-contract-reviewer\nInspect refunds.\n"
        (root / local).write_text(body, encoding="utf-8")
        renderer.render_agent_surfaces(root)
        self.assertFalse((root / ROLE).exists())
        self.assertEqual(policy.docs_contract_brief(root), (local, body))
        (root / ROLE).write_text("Other instructions.\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "conflicting mappings"):
            policy.docs_contract_brief(root)

    def test_project_designation_prevents_provisioning_and_survives_upgrade(self):
        rel = "docs/reviews/project.md"
        for declaration in ("role", "catalog", "link", "reordered", "no_pipes"):
            with self.subTest(declaration=declaration):
                root = self.project({"required_review_lanes": [LANE]})
                path = root / rel
                path.parent.mkdir()
                body = "Check the card issuer’s error response.\r\n"
                if declaration == "role":
                    body = f"Role: {LANE}\r\n" + body
                else:
                    doc = "`docs/reviews/project.md`" if declaration == "catalog" else "[Local](../reviews/project.md)"
                    catalog = root / "docs/agents/README.md"
                    catalog.parent.mkdir()
                    table = f"| Role | Doc |\n| --- | --- |\n| {LANE} | {doc} |\n"
                    if declaration == "reordered":
                        table = f"| Doc | Role | Duty |\n| --- | --- | --- |\n| {doc} | {LANE} | Check |\n"
                    if declaration == "no_pipes":
                        table = "\n".join(row.strip("|") for row in table.splitlines())
                    catalog.write_text(table, encoding="utf-8")
                path.write_bytes(body.encode())
                self.assertEqual(policy.docs_contract_brief(root, designated=rel), (rel, body))
                for upgrade in (False, True):
                    renderer.render_agent_surfaces(root, upgrade_baselines=upgrade)
                    self.assertFalse((root / ROLE).exists())
                    self.assertEqual(path.read_bytes(), body.encode())
                    self.assertEqual(policy.docs_contract_brief(root), (rel, body))
                    self.assertEqual(policy.docs_contract_brief(root, designated=rel), (rel, body))

    def test_missing_catalog_designation_blocks_stock_fallback(self):
        root = self.project({"required_review_lanes": [LANE]})
        catalog = root / "docs/agents/README.md"
        catalog.parent.mkdir()
        catalog.write_text(f"| Role | Doc |\n| --- | --- |\n| {LANE} | `docs/reviews/missing.md` |\n",
                           encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as error:
            renderer.render_agent_surfaces(root)
        self.assertIn("docs/reviews/missing.md", error.getvalue())
        self.assertFalse((root / ROLE).exists())
        with self.assertRaisesRegex(ValueError, "cannot read docs/reviews/missing.md"):
            policy.docs_contract_brief(root)
        with self.assertRaisesRegex(ValueError, "conflicting mappings"):
            policy.docs_contract_brief(root, designated="docs/reviews/other.md")

    def test_canonical_catalog_entry_and_examples_allow_provisioning(self):
        root = self.project({"required_review_lanes": [LANE]})
        catalog = root / "docs/agents/README.md"
        catalog.parent.mkdir()
        catalog.write_text(
            f"| Role | Doc |\n| --- | --- |\n| {LANE} | `{ROLE}` |\n"
            f"<!--\n| {LANE} | `docs/reviews/example.md` |\n-->\n",
            encoding="utf-8",
        )
        example = root / "docs/reviews/example.md"
        example.parent.mkdir()
        example.write_text(f"Example\n\n```md\nRole: {LANE}\n```\n", encoding="utf-8")
        self.assertIn(ROLE, renderer.render_agent_surfaces(root))
        self.assertEqual(policy.docs_contract_brief(root)[0], ROLE)

    def test_dispatch_only_designation_outranks_only_the_generated_default(self):
        root = self.project({"required_review_lanes": [LANE]})
        rel = "docs/reviews/project.md"
        (root / rel).parent.mkdir()
        instructions = "Check the refund policy."
        (root / rel).write_text(instructions, encoding="utf-8")
        for upgrade in (False, True):
            renderer.render_agent_surfaces(root, upgrade_baselines=upgrade)
            self.assertEqual(policy.docs_contract_brief(root, designated=rel), (rel, instructions))
            self.assertEqual(policy.docs_contract_brief(root)[0], ROLE)
        with (root / ROLE).open("a", encoding="utf-8") as role:
            role.write("\nKeep this local check.\n")
        with self.assertRaisesRegex(ValueError, "conflicting mappings"):
            policy.docs_contract_brief(root, designated=rel)

    def test_designated_instructions_and_unusable_sources(self):
        root = self.project({"required_review_lanes": [LANE]})
        rel = "docs/reviews/project.md"
        path = root / rel
        path.parent.mkdir()
        body = "Check the card issuer’s error response."
        path.write_text(body, encoding="utf-8")
        self.assertEqual(policy.docs_contract_brief(root, designated=rel), (rel, body))
        self.assertIsNone(policy.configured_docs_contract_text(root, designated=rel))
        for invalid in ("", "Role: docs-contract-reviewer\nCategory: review\n",
                        "Role: docs-contract-reviewer\n<!--\nTODO\n-->\n",
                        "# Local\nCanonical framework source: `seed-050`."):
            path.write_text(invalid, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unusable"):
                policy.docs_contract_brief(root, designated=rel)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "cannot read docs/reviews/project.md"):
            policy.docs_contract_brief(root, designated=rel)
        self.assertFalse((root / ROLE).exists())

    def test_redirected_seed_refused_for_dispatch_and_provisioning(self):
        for parent in (False, True):
            with self.subTest(parent=parent):
                root = self.project({"required_review_lanes": [LANE]})
                seed = root / SEED
                link = seed.parent if parent else seed
                moved = link.rename(link.with_name("redirected"))
                try:
                    link.symlink_to(moved, target_is_directory=parent)
                except (OSError, NotImplementedError) as exc:
                    self.skipTest(f"Symlinks unavailable: {exc}")
                self.assertEqual(seed.read_bytes(), (SCRIPTS.parent / "seeds" / seed.name).read_bytes())
                with self.assertRaisesRegex(ValueError, "cannot read .*241-docs-contract-reviewer"):
                    policy.docs_contract_brief(root)
                with self.assertRaisesRegex(ValueError, "cannot read .*241-docs-contract-reviewer"):
                    policy.docs_contract_brief(root, designated="./" + SEED)
                with self.assertRaisesRegex(ValueError, "cannot read .*241-docs-contract-reviewer"):
                    policy.configured_docs_contract_text(root)
                if not parent:
                    with contextlib.redirect_stderr(io.StringIO()) as error:
                        renderer.render_agent_surfaces(root)
                    self.assertIn("241-docs-contract-reviewer", error.getvalue())
                self.assertFalse((root / ROLE).exists())

    def test_configured_missing_seed_never_installs_pointer(self):
        root = self.project({"required_review_lanes": [LANE]})
        (root / SEED).unlink()
        with contextlib.redirect_stderr(io.StringIO()) as error:
            renderer.render_agent_surfaces(root)
        self.assertIn("241-docs-contract-reviewer", error.getvalue())
        self.assertFalse((root / ROLE).exists())
