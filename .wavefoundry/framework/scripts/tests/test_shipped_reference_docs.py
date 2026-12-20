from __future__ import annotations

import re
import unittest
from pathlib import Path

from upstream_fixture_support import source_carriers, tool_contract_rel

# tests/ -> scripts/ -> framework/ -> .wavefoundry/ -> repo root
REPO_ROOT = Path(__file__).resolve().parents[4]

# Shipped framework template -> canonical project copy. Each pair must stay BYTE-IDENTICAL:
# the framework copy is what build_pack carries in the distribution zip and the install/upgrade
# seeds provision into target projects; the project copy is the canonical the self-host uses.
# (1p4dc for install-log-format; 1p455 for scan-findings-format. 1p591 consolidated the shipped
# templates: install-log-format under .wavefoundry/framework/install/ with the other install assets,
# scan-findings-format under .wavefoundry/framework/docs/ — see docs/references/install-assets.md.)
SHIPPED_TEMPLATE_PAIRS = {
    "install-log-format.md": (
        ".wavefoundry/framework/install/install-log-format.md",
        "docs/references/install-log-format.md",
    ),
    "scan-findings-format.md": (
        ".wavefoundry/framework/docs/scan-findings-format.md",
        "docs/references/scan-findings-format.md",
    ),
}


class ShippedReferenceDocParityTests(unittest.TestCase):
    """Wave 1p591: every reference doc shipped as a framework template must stay BYTE-IDENTICAL to
    its canonical project copy. If the two drift, every installed/upgraded target receives a stale
    schema. This guards the shipped-template <-> provisioned-canonical invariant documented in
    ``docs/references/install-assets.md`` — it is NOT accidental duplication."""

    def test_shipped_templates_are_byte_identical_to_canonical(self) -> None:
        for name, (shipped_rel, canonical_rel) in SHIPPED_TEMPLATE_PAIRS.items():
            with self.subTest(doc=name):
                shipped = REPO_ROOT / shipped_rel
                canonical = REPO_ROOT / canonical_rel
                self.assertTrue(shipped.is_file(), f"missing shipped template: {shipped_rel}")
                self.assertTrue(canonical.is_file(), f"missing canonical copy: {canonical_rel}")
                self.assertEqual(
                    shipped.read_bytes(),
                    canonical.read_bytes(),
                    f"{name}: the shipped framework template ({shipped_rel}) has drifted from the "
                    f"canonical copy ({canonical_rel}) — they must stay byte-identical so installed "
                    f"targets receive the current schema (see docs/references/install-assets.md).",
                )

    def test_install_log_format_names_the_checked_but_missing_fields_the_audit_emits(self) -> None:
        """Wave 1wybs (1wybr AC-4; delivery review DOCS-DEL-3): parity between the copies
        proves nothing about the content, so the field list is pinned against the producer."""
        shipped = (REPO_ROOT / ".wavefoundry/framework/install/install-log-format.md").read_text(encoding="utf-8")
        self.assertIn(
            '`{status: "checked_but_missing", phase, row, expected_artifact, all_missing, next_action, pending_lint}`',
            shipped,
        )
        self.assertIn("paths relative to the repository root", shipped)
        self.assertNotIn('"checked_but_missing", row, expected,', shipped)

    def test_all_provisioned_format_schemas_are_guarded(self) -> None:
        """Every canonical ``*-format.md`` under ``docs/references/`` is a provisioned schema and must
        have a parity pair — a new one without a guard would silently drift from its shipped template."""
        guarded = set(SHIPPED_TEMPLATE_PAIRS)
        for canonical in sorted((REPO_ROOT / "docs" / "references").glob("*-format.md")):
            with self.subTest(doc=canonical.name):
                self.assertIn(
                    canonical.name, guarded,
                    f"{canonical.name} is a provisioned *-format schema but has no parity pair in "
                    f"SHIPPED_TEMPLATE_PAIRS — add one so its shipped template cannot drift.",
                )


class FreshInstallReferenceCarrierTests(unittest.TestCase):
    """Wave 1viyu: shipped-reference inventory and framework README keep their install contracts."""

    def _read(self, rel: str) -> str:
        path = REPO_ROOT / rel
        self.assertTrue(path.is_file(), f"missing: {rel}")
        return path.read_text(encoding="utf-8")

    def test_install_asset_inventory_names_both_new_shipped_assets(self) -> None:
        inventory = self._read("docs/references/install-assets.md")
        self.assertIn(".wavefoundry/framework/install/plan-template.md", inventory)
        self.assertIn(".wavefoundry/framework/install/workflow-config.defaults.json", inventory)

    def test_framework_readme_has_no_retired_journal_seed_or_artifact_home(self) -> None:
        readme = self._read(".wavefoundry/framework/README.md")
        numbered = readme.split("## Numbered Overview Docs", 1)[1].split("## Seeding Overview", 1)[0]
        outputs = readme.split("## Minimal Required Repo-Local Outputs", 1)[1].split(
            "## Suggested Workflow Config Anchors", 1
        )[0]
        self.assertNotIn("006-agent-journal-system-overview.md", numbered)
        self.assertNotIn("docs/agents/journals/", outputs)

    def test_framework_readme_seed_filenames_all_ship(self) -> None:
        """Wave 1viyu (DC-DEL-1): every backticked ``NNN-*.md`` the framework README lists
        must exist under ``.wavefoundry/framework/seeds/`` (the line-133 fix missed
        ``130-agent-journal-bootstrap`` and ``210-agent-journal-distillation``, which the
        old assertion could not see because it matched one literal name)."""
        import re
        readme = self._read(".wavefoundry/framework/README.md")
        seeds_dir = REPO_ROOT / ".wavefoundry" / "framework" / "seeds"
        listed = sorted(set(re.findall(r"`(\d{3}-[a-z0-9-]+\.(?:prompt\.)?md)`", readme)))
        self.assertTrue(listed, "README lists no seed filenames; the regex or the README changed shape")
        missing = [name for name in listed if not (seeds_dir / name).is_file()]
        self.assertEqual(missing, [], f"framework README names seed files that do not ship: {missing}")

    def test_framework_readme_workflow_anchors_name_review_and_typed_memory(self) -> None:
        readme = self._read(".wavefoundry/framework/README.md")
        anchors = readme.split("## Suggested Workflow Config Anchors", 1)[1]
        self.assertIn("wave_review", anchors)
        self.assertRegex(anchors.lower(), r"typed[- ]memory")
        self.assertNotIn("journal root path", anchors.lower())


class ScanFindingsFormatReferenceSafetyTests(unittest.TestCase):
    """Wave 1p8o5 #3 / AC-3: seed-213 references `docs/references/scan-findings-format.md`. A consumer
    mirroring the seed must NOT hit a docs-lint broken-link error for that reference. Two independent
    guarantees keep it safe — this guard pins both so a future edit cannot silently break either:

      (a) Self-resolving in the link validator: every repo reference to the doc uses INLINE-CODE form
          (`` `...scan-findings-format.md` ``), which `wave_lint_lib.link_validators.check_markdown_links`
          strips before checking — it only flags `[text](href)` markdown links. So the reference can
          never trigger a broken-link error even if the file is somehow absent.
      (b) Availability: the doc IS provisioned/refreshed into a consumer's `docs/references/` — the
          install seed (012) provisions it from the shipped template and the upgrade seed (160)
          refreshes it from the same template (the byte-parity pair is guarded above)."""

    SEED_213 = ".wavefoundry/framework/seeds/213-security-reviewer.prompt.md"
    SEED_012 = ".wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md"
    SEED_160 = ".wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md"
    SHIPPED_TEMPLATE = ".wavefoundry/framework/docs/scan-findings-format.md"
    CANONICAL = "docs/references/scan-findings-format.md"

    # A markdown link whose href contains scan-findings-format.md — the form the link validator WOULD
    # flag if the target were missing. The reference must NEVER appear in this form.
    _MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\[\]]*\]\([^)]*scan-findings-format\.md[^)]*\)")

    def _read(self, rel: str) -> str:
        path = REPO_ROOT / rel
        self.assertTrue(path.is_file(), f"missing: {rel}")
        return path.read_text(encoding="utf-8")

    def test_seed_213_references_the_doc(self) -> None:
        # Sanity: the reference this guard protects actually exists in seed-213.
        self.assertIn("scan-findings-format.md", self._read(self.SEED_213))

    def test_no_markdown_link_form_anywhere_in_seeds_or_docs(self) -> None:
        # (a) No surface (seed, prompt, doc) may reference the doc as a `[text](href)` markdown link,
        # which the link validator would flag if the file were absent in a consumer. Inline-code only.
        offenders: list[str] = []
        for base in ("docs", ".wavefoundry/framework/seeds", ".wavefoundry/framework/docs"):
            for path in sorted((REPO_ROOT / base).rglob("*.md")):
                rel = path.relative_to(REPO_ROOT).as_posix()
                # Skip the wave/plan history that records this very change's prose.
                if rel.startswith("docs/waves/") or rel.startswith("docs/plans/"):
                    continue
                if self._MARKDOWN_LINK_RE.search(path.read_text(encoding="utf-8")):
                    offenders.append(rel)
        self.assertEqual(
            offenders, [],
            "scan-findings-format.md must be referenced as inline code, never a `[text](href)` "
            "markdown link the docs-lint link validator would flag in a consumer: " + ", ".join(offenders),
        )

    def test_link_validator_does_not_flag_inline_code_reference(self) -> None:
        # (a) Prove the safety mechanism directly: a doc that references the (absent) target via
        # inline code yields ZERO broken-link failures; the same reference as a markdown link DOES fail.
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "link_validators", REPO_ROOT / ".wavefoundry" / "framework" / "scripts" / "wave_lint_lib" / "link_validators.py"
        )
        # link_validators imports `.helpers` relatively — load the package context first.
        import sys
        scripts_dir = REPO_ROOT / ".wavefoundry" / "framework" / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from wave_lint_lib import link_validators  # noqa: E402

        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "docs" / "references").mkdir(parents=True)
            # NOTE: scan-findings-format.md intentionally absent in this temp repo.
            inline_doc = root / "docs" / "uses-inline.md"
            inline_doc.write_text(
                "See `docs/references/scan-findings-format.md` for the ledger format.\n",
                encoding="utf-8",
            )
            self.assertEqual(
                link_validators.check_markdown_links(root, inline_doc), [],
                "an inline-code reference must never be link-checked (it is self-resolving)",
            )
            link_doc = root / "docs" / "uses-link.md"
            link_doc.write_text(
                "See [the format](references/scan-findings-format.md).\n", encoding="utf-8"
            )
            self.assertTrue(
                link_validators.check_markdown_links(root, link_doc),
                "control: a markdown link to the absent target MUST flag — proves the guard is real",
            )

    def test_doc_is_provisioned_by_install_and_upgrade_seeds(self) -> None:
        # (b) Availability: the install seed provisions and the upgrade seed refreshes the canonical
        # from the shipped template, so a consumer's docs/references/ carries the file.
        install = self._read(self.SEED_012)
        self.assertIn("docs/references/scan-findings-format.md", install)
        self.assertIn(".wavefoundry/framework/docs/scan-findings-format.md", install)
        upgrade = self._read(self.SEED_160)
        self.assertIn("docs/references/scan-findings-format.md", upgrade)
        self.assertIn(".wavefoundry/framework/docs/scan-findings-format.md", upgrade)
        # And the shipped template (what build_pack carries) exists.
        self.assertTrue((REPO_ROOT / self.SHIPPED_TEMPLATE).is_file())


class UpgradeMcpFirstGuidanceTests(unittest.TestCase):
    """Wave 1p7ww: the upgrade seed AND the rendered prompt must lead with the MCP-first
    `wf_upgrade()` directive while still carrying the labeled no-MCP `wf upgrade` fallback, and
    surface the minor-bump reconciliation callout. Both surfaces are parallel-maintained (the
    docs/prompts copy is the self-hosted surface, not a mechanical render of the seed), so this
    cross-checks they stay in parity on these directives."""

    SEED = ".wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md"
    PROMPT = "docs/prompts/upgrade-wavefoundry.prompt.md"

    def _read(self, rel: str) -> str:
        path = REPO_ROOT / rel
        self.assertTrue(path.is_file(), f"missing: {rel}")
        return path.read_text(encoding="utf-8")

    def test_seed_leads_with_mcp_first_directive(self) -> None:
        text = self._read(self.SEED)
        self.assertIn("MCP-first", text)
        self.assertIn("wf_upgrade()", text)
        self.assertIn("wf_upgrade_status", text)
        # The manual sequence is kept, labeled as the no-MCP CLI fallback (not deleted).
        self.assertIn("no-MCP", text)
        self.assertIn("wf upgrade", text)
        # Wave 1p8kz: the reconciliation callout runs on EVERY upgrade (no longer minor+-gated).
        self.assertIn("Reconciliation on every upgrade", text)
        self.assertIn("disposition_key", text)
        self.assertIn("v2:", text)
        self.assertIn("legacy-reclassification-required", text)
        self.assertIn("legacy-ambiguous", text)
        self.assertIn("never suppress", text)
        self.assertIn("historical-record", text)
        self.assertIn("docs/reconcile-dispositions.json", text)
        self.assertIn("docs/prompts/agents/interrogate-plan.prompt.md", text)

    def test_prompt_leads_with_mcp_first_directive(self) -> None:
        text = self._read(self.PROMPT)
        self.assertIn("MCP-first", text)
        self.assertIn("wf_upgrade()", text)
        self.assertIn("wf_upgrade_status", text)
        self.assertIn("no-MCP", text)
        self.assertIn("wf upgrade", text)
        # Wave 1p8et: the recommend-only prose callout became the actionable "Reconciliation scan".
        self.assertIn("Reconciliation scan", text)
        self.assertIn("disposition_key", text)
        self.assertIn("v2:", text)
        self.assertIn("legacy-reclassification-required", text)
        self.assertIn("legacy-ambiguous", text)
        self.assertIn("never suppress", text)
        self.assertIn("historical-record", text)
        self.assertIn("docs/reconcile-dispositions.json", text)
        self.assertIn("project-specific agents-layer prompt", text)

    def test_mcp_first_directive_leads_the_procedure(self) -> None:
        # AC-1: the MCP-first directive must LEAD the manual/CLI-fallback procedure in both surfaces.
        # Anchor on each surface's own "this is the fallback" label so the check is about the directive
        # heading the procedure, not about an incidental earlier `wf upgrade` mention in an overview.
        cases = {
            # In the seed, the relabeled procedure header marks where the fallback begins.
            self.SEED: "Execution flow (no-MCP CLI fallback",
            # In the prompt, the MCP-first lead sits at the top of "## Upgrade Steps", before the
            # versioning-contract / agent-safe-discovery procedure content.
            self.PROMPT: "**Versioning contract:**",
        }
        for rel, fallback_anchor in cases.items():
            with self.subTest(doc=rel):
                text = self._read(rel)
                mcp_pos = text.find("MCP-first")
                fallback_pos = text.find(fallback_anchor)
                self.assertGreater(mcp_pos, -1, f"{rel}: missing the MCP-first directive")
                self.assertGreater(fallback_pos, -1, f"{rel}: missing the fallback anchor {fallback_anchor!r}")
                self.assertLess(
                    mcp_pos, fallback_pos,
                    f"{rel}: the MCP-first directive must lead the manual/CLI-fallback procedure",
                )

    def test_tool_lists_and_spec_name_wf_upgrade_tools(self) -> None:
        # AC-2: the spec's Tool Index (the enforced tool inventory, change 237eh)
        # and the spec's detailed entries name both upgrade tools.
        spec = self._read(tool_contract_rel(REPO_ROOT))
        index = re.search(r"^### Tool Index\n(.*?)(?=^#)", spec, flags=re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(index, "MCP contract has no Tool Index")
        self.assertRegex(index.group(1), r"(?m)^\| `wf_upgrade` \|")
        self.assertRegex(index.group(1), r"(?m)^\| `wf_upgrade_status` \|")
        self.assertIn("wf_upgrade_status()", spec)

    def test_agents_md_points_at_the_tool_index_instead_of_listing_tools(self) -> None:
        # AC-4 (change 237eh): AGENTS.md carries no duplicate tool list; its MCP
        # Server section names the spec's Tool Index and wf_help.
        agents = self._read("AGENTS.md")
        self.assertNotIn("**Available tools:**", agents)
        mcp = re.search(r"^## MCP Server\n(.*?)(?=^## )", agents, flags=re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(mcp, "AGENTS.md has no ## MCP Server section")
        self.assertIn(f"`{tool_contract_rel(REPO_ROOT)}` § **Tool Index**", mcp.group(1))
        self.assertIn("`wf_help`", mcp.group(1))


class SetupRecoveryGuidanceTests(unittest.TestCase):
    HEADING = "**Setup on a new machine or after a pull**"

    def test_bootstrap_and_prompt_authors_route_to_phase_one_recovery(self):
        paths = (
            ".wavefoundry/framework/install/install-wavefoundry.template.md",
            ".wavefoundry/framework/seeds/010-install-wavefoundry.prompt.md",
            ".wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md",
        )
        for path in source_carriers(self, paths, root=REPO_ROOT):
            with self.subTest(path=path):
                body = (REPO_ROOT / path).read_text(encoding="utf-8")
                self.assertIn(f"seed 011’s {self.HEADING}", body)

    def test_agent_and_contributor_recovery_choices(self):
        paths = (
            ".wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md",
            ".wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md",
            ".wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md",
            "AGENTS.md",
            "docs/prompts/install-wavefoundry.prompt.md",
            "docs/prompts/upgrade-wavefoundry.prompt.md",
            "docs/contributing/build-and-verification.md",
        )
        canonical = None
        for path in source_carriers(self, paths, root=REPO_ROOT):
            with self.subTest(path=path):
                body = (REPO_ROOT / path).read_text(encoding="utf-8")
                _, heading, section = body.partition(self.HEADING)
                self.assertTrue(heading, "missing setup recovery instructions")
                guidance = " ".join(section.strip().split("\n\n", 1)[0].split())
                # Isolated phrase checks miss contradictory instructions appended
                # to a local copy of the phase-one recovery policy.
                if canonical is None:
                    canonical = guidance
                self.assertEqual(guidance, canonical)
                # Keep one independent expectation in case all copies drift together.
                steps = re.split(r"(?m)^- ", section.strip().split("\n\n", 1)[0])[1:]
                self.assertEqual(len(steps), 7)
                self.assertEqual(" ".join(steps[4].split()), (
                    "If the host supports escalation, ask for operator permission for the specific write or "
                    "network access needed. Retry the same command once only after approval. If escalation "
                    "is unavailable or declined, give the operator the exact command for an external terminal "
                    "outside the sandbox. Never change sandbox policy or grant access automatically."
                ))
                for phrase in (
                    "already initialized", "reuse", "read-only", "pending upgrade",
                    "setup-owned", "exact continuation", "blocked write", "network access",
                    "operator permission", "Never change sandbox policy",
                    "only after approval", "external terminal outside the sandbox",
                    "./.wavefoundry/bin/wf setup",
                    r".\.wavefoundry\bin\wf.cmd setup", "same command once", "--root",
                    "--full", "--background-code", "--install-host", "--model-bundle PATH",
                    "writable destination", "After setup succeeds, run `setup --check --json`",
                    "restart the host", "index_health()",
                ):
                    self.assertIn(phrase, guidance)
                self.assertFalse("fails specifically because a required model" in body,
                                 "obsolete network-only advice remains")

    def test_architecture_describes_warm_companion_verification(self):
        paths = ("docs/architecture/data-and-control-flow.md", "docs/architecture/cross-cutting-concerns.md")
        for path in source_carriers(self, paths, root=REPO_ROOT):
            with self.subTest(path=path):
                body = (REPO_ROOT / path).read_text(encoding="utf-8")
                self.assertIn("validates the embedded companion even on a cache hit", body)
                self.assertNotIn("streams the embedded companion only on a miss", body)
                self.assertNotIn("Unconsumed embedded bytes are not claimed verified", body)

    def test_combined_archive_validation_even_on_cache_hit(self):
        paths = (
            ".wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md",
            "docs/prompts/upgrade-wavefoundry.prompt.md",
            "docs/contributing/build-and-verification.md",
        )
        for path in source_carriers(self, paths, root=REPO_ROOT):
            with self.subTest(path=path):
                body = (REPO_ROOT / path).read_text(encoding="utf-8")
                for phrase in ("validate the embedded model bytes even when reusing a verified cache",
                               "contents against the installed model manifest"):
                    self.assertTrue(phrase in body, f"missing combined ZIP guidance: {phrase}")
                self.assertFalse("embedded bytes that are never consumed" in body,
                                 "obsolete cache-hit exemption remains")


class McpPythonLaunchGuidanceTests(unittest.TestCase):
    """Native Windows field reports showed agents copying a venv Python path into MCP config.

    The shipped guidance must keep MCP launch on the PATH `python3` command and Wavefoundry's
    `server.py`; the server handles tool-venv activation itself.
    """

    def _read(self, rel: str) -> str:
        path = REPO_ROOT / rel
        self.assertTrue(path.is_file(), f"missing: {rel}")
        return path.read_text(encoding="utf-8")

    def test_install_prompt_uses_path_python_not_tool_venv_python(self) -> None:
        text = self._read("docs/prompts/install-wavefoundry.prompt.md")
        self.assertIn('"command": "python3"', text)
        self.assertIn('command = "python3"', text)
        self.assertIn("<repo>/.wavefoundry/framework/scripts/server.py", text)
        self.assertIn("Do not point MCP config at `.wavefoundry/venv/Scripts/python.exe`", text)
        self.assertNotIn('"command": "/Users/coryhacking/.wavefoundry/venv/bin/python"', text)
        self.assertNotIn('command = "/Users/coryhacking/.wavefoundry/venv/bin/python"', text)

    def test_agent_guide_copy_ready_entry_uses_path_python(self) -> None:
        # Change 2136p: the copy-ready stdio entry left AGENTS.md for the install prompt's
        # Step 2, where test_install_prompt_uses_path_python_not_tool_venv_python already pins
        # both entry strings. The python3 rule sentence stays in AGENTS.md and stays pinned here.
        text = self._read("AGENTS.md")
        self.assertIn("do not point MCP config at `.wavefoundry/venv/Scripts/python.exe`", text)


def _extract_h2_section(path: Path, heading: str) -> str:
    """The `## <heading>` section through the line before the next `## `."""
    out: list[str] = []
    in_section = False
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.startswith("## "):
            if in_section:
                break
            in_section = line.rstrip() == heading
            if in_section:
                out.append(line)
            continue
        if in_section:
            out.append(line)
    return "".join(out)


class InvestigatorIndexScopeParityTests(unittest.TestCase):
    """Wave 1wip2 (1wgwn): the seed-211 Index Scope section and its
    hand-maintained mirror block in docs/agents/investigator.md must stay
    byte-identical. The 1wik9 delivery review (DOCS-DEL-1) proved the
    previously cited oracle (this module's PAIRS table) never guarded this
    pair, so mirror drift was invisible between manual byte-diffs.

    Cross-reference: a SECOND seed-211/investigator parity oracle already exists —
    InvestigatorCitationContractRenderTests in test_server_tools_lifecycle.py
    byte-guards the "Citation fields in `code_ask` response:" block. The two
    oracles deliberately guard disjoint regions; consolidation of oracle
    homes is a recorded non-goal of wave 1wip2."""

    SEED = REPO_ROOT / ".wavefoundry/framework/seeds/211-investigator.prompt.md"
    INVESTIGATOR = REPO_ROOT / "docs/agents/investigator.md"
    HEADING = "## Index Scope"

    def test_index_scope_sections_are_byte_identical(self):
        seed_section = _extract_h2_section(self.SEED, self.HEADING)
        investigator_section = _extract_h2_section(self.INVESTIGATOR, self.HEADING)
        self.assertTrue(seed_section.strip(),
                        "seed 211 must carry an Index Scope section")
        self.assertTrue(investigator_section.strip(),
                        "investigator.md must carry the Index Scope mirror")
        self.assertEqual(
            seed_section, investigator_section,
            "seed-211 Index Scope and its investigator.md mirror have drifted — "
            "edit both twins together (seed edits behind seed_edit_allowed)",
        )

    def test_each_twin_has_exactly_one_index_scope_heading(self):
        # The extraction is well-defined only while the heading is unique;
        # a duplicate heading would silently narrow the guarded region.
        for path in (self.SEED, self.INVESTIGATOR):
            count = sum(
                1 for line in path.read_text(encoding="utf-8").splitlines()
                if line.rstrip() == self.HEADING
            )
            self.assertEqual(count, 1, f"{path.name}: expected exactly one "
                             f"'{self.HEADING}' heading, found {count}")


class InvestigatorQuestionTypeContractParityTests(unittest.TestCase):
    """Wave 1seaw (1seas): pin the public code_ask intent contract across its
    canonical seed, rendered Investigator mirror, live MCP description, and reference
    documentation. This deliberately guards the enum, assessment's wider
    candidate window, and the type-agnostic agent graph semantics together."""

    SEED = REPO_ROOT / ".wavefoundry/framework/seeds/211-investigator.prompt.md"
    INVESTIGATOR = REPO_ROOT / "docs/agents/investigator.md"
    RUNTIME = REPO_ROOT / ".wavefoundry/framework/scripts/wf_server/server_impl.py"
    SPEC = REPO_ROOT / tool_contract_rel(REPO_ROOT)
    ARCHITECTURE = REPO_ROOT / "docs/architecture/search-architecture.md"
    HEADING = "## Question Classification"
    QUESTION_TYPES = (
        "navigational",
        "explanatory",
        "instructional",
        "artifact_anchored",
        "assessment",
    )

    @staticmethod
    def _squash(text: str) -> str:
        return " ".join(text.split())

    def _runtime_question_type_block(self) -> str:
        text = self.RUNTIME.read_text(encoding="utf-8")
        function_start = text.index("    def code_ask(question:")
        field_start = text.index("- question_type:", function_start)
        field_end = text.index("- second_hop_symbols:", field_start)
        return text[field_start:field_end]

    def test_question_classification_sections_are_byte_identical(self) -> None:
        seed_section = _extract_h2_section(self.SEED, self.HEADING)
        investigator_section = _extract_h2_section(self.INVESTIGATOR, self.HEADING)
        self.assertTrue(seed_section.strip(), "seed 211 must carry Question Classification")
        self.assertEqual(
            seed_section,
            investigator_section,
            "seed-211 Question Classification and investigator.md have drifted — edit the canonical "
            "seed and its hand-maintained mirror together",
        )

    def test_runtime_description_exposes_exact_five_value_enum(self) -> None:
        block = self._runtime_question_type_block()
        actual = tuple(re.findall(r'"([a-z][a-z_]*)"', block))
        self.assertEqual(actual, self.QUESTION_TYPES)

    def test_assessment_routing_and_graph_contract_match_all_carriers(self) -> None:
        carriers = {
            "seed-211": _extract_h2_section(self.SEED, self.HEADING),
            "investigator": _extract_h2_section(self.INVESTIGATOR, self.HEADING),
            "MCP spec": self.SPEC.read_text(encoding="utf-8"),
            "search architecture": self.ARCHITECTURE.read_text(encoding="utf-8"),
        }
        for label, text in carriers.items():
            with self.subTest(carrier=label):
                normalized = self._squash(text)
                positions = [normalized.index(f"`{value}`") for value in self.QUESTION_TYPES]
                self.assertEqual(positions, sorted(positions),
                                 f"{label}: public question types are not in canonical order")
                self.assertIn("VECTOR_TOP_K_EXPLANATORY", normalized)
                self.assertIn("50", normalized)
                self.assertIn("documentation", normalized.lower())
                self.assertIn("infrastructure", normalized.lower())
                self.assertIn("validation_required", normalized)
                self.assertIn("question-type agnostic", normalized.lower())
                self.assertIn("docs/reports/", normalized)
                self.assertIn("docs/waves/", normalized)
                self.assertIn("score-only", normalized.lower())
                self.assertIn("per-source floor", normalized.lower())
                self.assertIn("bounded derived", normalized.lower())
                self.assertIn("semantic/lexical", normalized.lower())
                self.assertIn("same reranker", normalized.lower())

    def test_runtime_description_matches_assessment_routing_contract(self) -> None:
        runtime = self.RUNTIME.read_text(encoding="utf-8")
        description_start = runtime.index("    def code_ask(question:")
        description_end = runtime.index('        bad = _ensure_no_extra_args("code_ask"', description_start)
        description = self._squash(runtime[description_start:description_end])
        self.assertIn("VECTOR_TOP_K_EXPLANATORY=50", description)
        self.assertIn("doc demotion", description)
        self.assertIn("infrastructure partition", description)
        self.assertIn("validation signal", description)
        self.assertIn("rather than question-type gated", description)
        # Cycle-2 reverification (DOCS-RV-1): the runtime description carries the same
        # `section` and pin-exception contract as the spec, not an older shape.
        self.assertIn("code symbol breadcrumb", description)
        self.assertIn("rows produced only by the BM25 pass omit the field", description)
        self.assertNotIn("code citations and lexical-only rows omit", description)
        self.assertIn("does not pin the file over reranked evidence", description)
        self.assertIn("with or without a leading article, still pins", description)
        spec = self._squash(self.SPEC.read_text(encoding="utf-8"))
        self.assertIn("does not pin the file over reranked evidence", spec)
        self.assertIn("with or without a leading article", spec)
        self.assertIn("still pins", spec)

    def test_low_information_prior_and_direct_artifact_exemption_are_documented(self) -> None:
        for path in (self.SEED, self.INVESTIGATOR, self.SPEC, self.ARCHITECTURE):
            with self.subTest(path=path.name):
                normalized = self._squash(path.read_text(encoding="utf-8")).lower()
                for artifact_class in ("ignore files", "lockfiles", "dependency manifests", "generated"):
                    self.assertIn(artifact_class, normalized)
                self.assertIn("never an exclusion", normalized)
                self.assertTrue(
                    "query names the artifact" in normalized
                    or "query directly names the artifact" in normalized,
                    f"{path.name}: direct-artifact exemption is not documented",
                )

    def test_direct_and_weak_artifact_routes_are_distinguished_everywhere(self) -> None:
        runtime = self.RUNTIME.read_text(encoding="utf-8")
        carriers = {
            "runtime": runtime[runtime.index("    def code_ask(question:"):],
            "seed-211": self.SEED.read_text(encoding="utf-8"),
            "investigator": self.INVESTIGATOR.read_text(encoding="utf-8"),
            "MCP spec": self.SPEC.read_text(encoding="utf-8"),
            "search architecture": self.ARCHITECTURE.read_text(encoding="utf-8"),
        }
        for label, text in carriers.items():
            with self.subTest(carrier=label):
                normalized = self._squash(text).lower()
                self.assertIn("direct file/path", normalized)
                self.assertIn("hybrid", normalized)
                self.assertIn("exact path/basename owner", normalized)
                self.assertIn("rank one", normalized)
                self.assertIn("weak generated-symbol/config/tool", normalized)
                self.assertIn("exact-first", normalized)

    def test_instructional_precedence_is_documented_across_contract_carriers(self) -> None:
        carriers = {
            "seed-211": _extract_h2_section(self.SEED, self.HEADING),
            "investigator": _extract_h2_section(self.INVESTIGATOR, self.HEADING),
            "MCP spec": self.SPEC.read_text(encoding="utf-8"),
            "search architecture": self.ARCHITECTURE.read_text(encoding="utf-8"),
        }
        for label, text in carriers.items():
            with self.subTest(carrier=label):
                normalized = self._squash(text).lower()
                self.assertIn("instructional phrases", normalized)
                self.assertIn("precedence over assessment nouns", normalized)


class ScriptedOrchestrationGuidanceTests(unittest.TestCase):
    """Wave 25a5t (spec 25a5s, AC-1 and AC-2)."""

    SEED = REPO_ROOT / ".wavefoundry/framework/seeds/180-implement-spec.prompt.md"
    GUIDE = REPO_ROOT / ".wavefoundry/framework/docs/task-model-guidance.md"
    LEAD = "- **Scripted orchestration.**"

    def _bullet(self):
        section = self.SEED.read_text("utf-8").split("## Host-neutral orchestration", 1)[1]
        section = section.split("For a consequential engineering decision", 1)[0]
        lines = [line for line in section.splitlines() if line.startswith(self.LEAD)]
        self.assertEqual(len(lines), 1)
        return lines[0]

    def test_bullet_states_each_rule(self):
        bullet = self._bullet().lower()
        for clause in (
            "unless the operator or the project",
            "not a default for every task",
            "size the run to the task",
            "timing-sensitive",
            "where the host lets the agent start it",
            "typed authoring and human view",
            "delegating code work to a subagent",
            "fixed tree",
            "did not return",
            "unfiltered",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, bullet)

    def test_bullet_names_no_host_or_product(self):
        bullet = self._bullet()
        for name in ("Claude", "Codex", "Cursor", "Copilot", "Workflow tool"):
            with self.subTest(name=name):
                self.assertNotIn(name, bullet)

    def test_model_guidance_covers_each_worker(self):
        self.assertIn("each worker in a scripted run", self.GUIDE.read_text("utf-8"))


class CoverageStatementGuidanceTests(unittest.TestCase):
    """Wave 2591h (spec 259ka, AC-1): universal claims in reports state their coverage."""

    SEED = REPO_ROOT / ".wavefoundry/framework/seeds/209-agent-harness-core.prompt.md"
    LEAD = "**Coverage behind universal claims in reports.**"

    def _paragraph(self):
        section = self.SEED.read_text("utf-8").split("## Code-Grounded Verification (All Phases)", 1)[1]
        section = section.split("\n## ", 1)[0]
        paragraphs = [p for p in section.split("\n\n") if p.startswith(self.LEAD)]
        self.assertEqual(len(paragraphs), 1)
        return paragraphs[0]

    def test_paragraph_states_the_rule(self):
        paragraph = self._paragraph()
        for clause in ("hand-back", "out of how many", "treats a bare universal claim"):
            with self.subTest(clause=clause):
                self.assertIn(clause, paragraph)

    def test_paragraph_names_no_host_or_product(self):
        paragraph = self._paragraph()
        for name in ("Claude", "Codex", "Cursor", "Copilot"):
            with self.subTest(name=name):
                self.assertNotIn(name, paragraph)


if __name__ == "__main__":
    unittest.main()


class ImplementationNarrationGuidanceTests(unittest.TestCase):
    """20bw2: source and existing managed carriers state the same routing rule."""

    def test_completion_routes_to_progress_log_in_all_live_guidance(self):
        import review_policy
        import vocabulary_profile
        sources = {
            path: (REPO_ROOT / path).read_text("utf-8")
            for path in (".wavefoundry/framework/seeds/180-implement-spec.prompt.md",
                         "docs/contributing/change-workflow.md",
                         "docs/architecture/data-and-control-flow.md")
        }
        for name in ("implement-wave", "review-wave"):
            path = vocabulary_profile.prompt_doc(name)
            sources[name] = review_policy.REVIEW_POLICY_SURFACE_BLOCKS[path]
            sources[path] = (REPO_ROOT / path).read_text("utf-8")
        for path, text in sources.items():
            with self.subTest(path=path):
                guidance = " ".join(text.split())
                self.assertNotIn("or existing session handoff", guidance)
                self.assertIn("completion notes in the canonical `## Progress Log`", guidance)
                self.assertIn("standalone `docs/agents/session-handoff.md`", guidance)
                self.assertIn("Leave the spec's `## Session Handoff` unchanged", guidance)

    def test_participant_instruction_keeps_narration_and_material_decisions_distinct(self):
        seed = (REPO_ROOT / ".wavefoundry/framework/seeds/180-implement-spec.prompt.md").read_text("utf-8")
        participant = seed.split("Participant responsibilities inside an active wave:")[1].split("Required tasks:")[0]
        self.assertNotIn("(Progress Logs, Decision Logs, the session handoff)", participant)
        self.assertIn("canonical `## Progress Log`", participant)
        self.assertIn("material decisions", participant)
        self.assertIn("Decision Log", participant)
        self.assertIn("owning digested section", participant)

    def test_local_managed_guidance_names_paired_examples_and_limit(self):
        import sys
        from unittest.mock import patch
        with patch.object(sys, "path", [str(REPO_ROOT / ".wavefoundry/framework/scripts"), *sys.path]):
            import review_policy
        import vocabulary_profile
        for name in ("implement-wave", "review-wave"):
            key = vocabulary_profile.prompt_doc(name)
            text = (REPO_ROOT / key).read_text("utf-8")
            begin, end = review_policy.REVIEW_POLICY_SURFACE_MARKER_BEGIN, review_policy.REVIEW_POLICY_SURFACE_MARKER_END
            region = text.split(begin)[1].split(end)[0].strip()
            self.assertEqual(region, review_policy.REVIEW_POLICY_SURFACE_BLOCKS[key])
            for phrase in ("Reran tests on Windows", "release artifact", "Decision Log", "re-Prepare", "semantic amendments"):
                self.assertIn(phrase, region)
