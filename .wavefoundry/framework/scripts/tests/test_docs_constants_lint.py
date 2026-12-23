"""Wave 1seax (1seau): docs-vs-code constants lint + scaffolding integrity."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_ROOT.parents[2]
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))
from framework_files import source_path  # wf_server-aware source locations (wave 1yzd0)

from wave_lint_lib.docs_constants_validators import (  # noqa: E402
    _claims,
    _module_constant,
    check_docs_constants,
    check_wave_scaffolding_integrity,
)
import public_contract  # noqa: E402


class PublicContractTests(unittest.TestCase):
    """AC-3: one source of truth, consumed by the handlers."""

    def test_indexer_cli_subset_derives_from_the_module(self):
        import importlib.util
        # AST-level: indexer.py must import CONTENT_CHOICES from public_contract,
        # not re-author the tuple.
        source = (SCRIPTS_ROOT / "indexer.py").read_text(encoding="utf-8")
        self.assertIn(
            "from public_contract import INDEXER_CLI_CONTENT_CHOICES as CONTENT_CHOICES",
            source,
        )

    def test_server_handler_consumes_the_module(self):
        source = source_path("index_handlers.py").read_text(encoding="utf-8")
        self.assertIn("from public_contract import INDEX_BUILD_CONTENT_VALUES", source)
        self.assertNotIn(
            'content not in {"docs", "code", "all", "graph", "map", "fts"}',
            source,
            "the hand-written vocabulary literal must not return",
        )

    def test_cli_subset_is_a_subset_of_the_public_surface(self):
        self.assertTrue(
            set(public_contract.INDEXER_CLI_CONTENT_CHOICES)
            < set(public_contract.INDEX_BUILD_CONTENT_VALUES)
        )

    def test_handlers_consume_the_vocabulary_aliases(self):
        """Operator-review repair (second pass): the emitting sites consume
        tuple-unpacked aliases of the canonical vocabularies. The first pin
        only rejected direct ``fallback_reason = "..."`` assignments and
        missed producer call arguments, comparisons, and failure_reason dict
        values (model_unavailable / index_missing drifted out of the tuple
        entirely). The repaired pin is indirection-proof: ZERO double-quoted
        occurrences of any canonical reason value anywhere in server_impl or index_handlers —
        every shape (assignment, call argument, comparison, dict value,
        docstring) must go through the aliases."""
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        index_source = source_path("index_handlers.py").read_text(encoding="utf-8")
        self.assertIn("_FRESHNESS_CURRENT, _FRESHNESS_STALE, _FRESHNESS_UNKNOWN = _INDEX_FRESHNESS_STATES", index_source)
        for required in (
            "_MODE_LEXICAL_FALLBACK, _MODE_LIVE_FALLBACK) = _SEARCH_MODES",
            "(_REASON_INDEX_NOT_READY, _REASON_STORE_ABSENT, _REASON_QUERY_FAILED,\n"
            " _REASON_MODEL_UNAVAILABLE, _REASON_INDEX_MISSING) = _LEXICAL_FALLBACK_REASONS",
        ):
            self.assertIn(required, source)
        source = source + "\n" + index_source
        import public_contract as pc
        for value in pc.LEXICAL_FALLBACK_REASONS:
            self.assertEqual(
                source.count(f'"{value}"'), 0,
                f"quoted fallback-reason value returned to server_impl: \"{value}\"",
            )
        for line in source.splitlines():
            stripped = line.strip()
            self.assertFalse(
                stripped.startswith('search_mode = "'),
                f"bare search_mode literal returned: {stripped}",
            )
            self.assertFalse(
                stripped.startswith('fallback_reason = "'),
                f"bare fallback_reason literal returned: {stripped}",
            )

    def test_lexical_fallback_reasons_cover_every_emitting_site(self):
        """The census that grew LEXICAL_FALLBACK_REASONS from 3 to 5: the
        operator review found model_unavailable and index_missing emitted as
        public fallback_reason values but absent from the canonical tuple."""
        import public_contract as pc
        self.assertEqual(
            pc.LEXICAL_FALLBACK_REASONS,
            ("index_not_ready", "store_absent", "query_failed",
             "model_unavailable", "index_missing"),
        )

    def test_search_modes_cover_every_emitting_site(self):
        """The census that grew SEARCH_MODES from 2 to 5: every mode alias in
        the canonical tuple is actually used, and no sixth mode hides."""
        import public_contract as pc
        self.assertEqual(
            pc.SEARCH_MODES,
            ("semantic", "exact", "hybrid", "lexical_fallback", "live_fallback"),
        )

    def test_ast_constant_extraction_matches_live_values(self):
        self.assertEqual(
            _module_constant("index_state_store.py", "STATE_STORE_SCHEMA_VERSION"),
            __import__("index_state_store").STATE_STORE_SCHEMA_VERSION,
        )


class DocsConstantsLintTests(unittest.TestCase):
    """Source opt-in catches drift; consumer repositories omit internal facts."""

    def _config(self, root: Path, docs_lint: object) -> None:
        path = root / "docs" / "workflow-config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"docs_lint": docs_lint}), encoding="utf-8")

    def _source(self, root: Path) -> None:
        self._config(root, {"framework_internal_constants": True})

    def _seed(self, root: Path, perf: str, rel: str) -> None:
        target = root / "docs" / "architecture" / "performance-budget.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(perf, encoding="utf-8")
        rel_doc = root / "docs" / "RELIABILITY.md"
        rel_doc.parent.mkdir(parents=True, exist_ok=True)
        rel_doc.write_text(rel, encoding="utf-8")

    def test_live_repo_docs_pass(self):
        self.assertEqual(check_docs_constants(REPO_ROOT), [])

    def test_seeded_wrong_model_name_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            live_perf = (REPO_ROOT / "docs" / "architecture" / "performance-budget.md").read_text(encoding="utf-8")
            live_rel = (REPO_ROOT / "docs" / "RELIABILITY.md").read_text(encoding="utf-8")
            drifted = live_perf.replace(
                "docs embedding model `Snowflake/snowflake-arctic-embed-s`",
                "docs embedding model `sentence-transformers/all-MiniLM-L6-v2`",
            )
            self.assertNotEqual(drifted, live_perf, "seed must actually drift")
            self._seed(root, drifted, live_rel)
            self._source(root)
            failures = check_docs_constants(root)
            self.assertTrue(any("docs embedding model" in f and "does not match" in f
                               for f in failures), failures)

    def test_dropped_claim_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            live_perf = (REPO_ROOT / "docs" / "architecture" / "performance-budget.md").read_text(encoding="utf-8")
            live_rel = (REPO_ROOT / "docs" / "RELIABILITY.md").read_text(encoding="utf-8")
            dropped = live_rel.replace("index_freshness states: `current/stale/unknown`", "")
            self._seed(root, live_perf, dropped)
            self._source(root)
            failures = check_docs_constants(root)
            self.assertTrue(any("index_freshness states" in f and "missing" in f
                               for f in failures), failures)

    def _live_docs(self) -> tuple[str, str]:
        perf = (REPO_ROOT / "docs" / "architecture" / "performance-budget.md").read_text(encoding="utf-8")
        rel = (REPO_ROOT / "docs" / "RELIABILITY.md").read_text(encoding="utf-8")
        return perf, rel

    def test_mismatched_claim_names_the_one_line_fix_and_fix_passes(self):
        """1uf66 mismatch branch: a GRAPH_BUILDER_VERSION bump over a stale doc
        claim (covers the no-snapshot, pre-existing-mismatch, absorbing-state,
        and non-upgrade-drift miss shapes, which all present as this doc state)
        produces a message naming file, line, both values, and the exact
        one-line fix; applying the stated fix verbatim passes the gate. The
        multiple-claims shape is the duplicate-claim subtest."""
        expected = _module_constant("graph_indexer.py", "GRAPH_BUILDER_VERSION")
        live_perf, live_rel = self._live_docs()
        drifted = live_rel.replace(
            f"graph builder version `{expected}`",
            "graph builder version `stale-claim`",
        )
        self.assertNotEqual(drifted, live_rel, "seed must actually drift")
        shapes = (
            ("stale-claim", drifted),
            ("duplicate-claim", drifted + "\ngraph builder version `stale-claim`\n"),
        )
        for shape, seeded in shapes:
            with self.subTest(shape=shape), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._seed(root, live_perf, seeded)
                self._source(root)
                failures = [
                    f for f in check_docs_constants(root)
                    if "graph builder version" in f
                ]
                self.assertEqual(len(failures), 1, failures)
                message = failures[0]
                located = re.match(r"ERROR: docs/RELIABILITY\.md:(\d+): ", message)
                self.assertIsNotNone(located, message)
                fix = re.search(
                    r"fix: change `([^`]*)` to `([^`]*)` on that line", message
                )
                self.assertIsNotNone(fix, message)
                self.assertEqual(fix.group(1), "stale-claim")
                self.assertEqual(fix.group(2), expected)
                # Apply the stated fix verbatim: on the named line, change the
                # current value to the expected value.
                doc = root / "docs" / "RELIABILITY.md"
                lines = doc.read_text(encoding="utf-8").splitlines(keepends=True)
                idx = int(located.group(1)) - 1
                self.assertIn(f"`{fix.group(1)}`", lines[idx], message)
                lines[idx] = lines[idx].replace(
                    f"`{fix.group(1)}`", f"`{fix.group(2)}`"
                )
                doc.write_text("".join(lines), encoding="utf-8")
                self.assertEqual(
                    [f for f in check_docs_constants(root)
                     if "graph builder version" in f],
                    [],
                )

    def test_dropped_claim_names_the_line_to_add_and_fix_passes(self):
        """1uf66 missing branch: a dropped graph-builder claim produces a
        message naming the expected value and the exact line to add; adding
        the stated line verbatim passes the gate."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = _module_constant("graph_indexer.py", "GRAPH_BUILDER_VERSION")
            live_perf, live_rel = self._live_docs()
            dropped = "\n".join(
                line for line in live_rel.splitlines()
                if "graph builder version" not in line
            ) + "\n"
            self.assertNotEqual(dropped, live_rel, "seed must actually drop the claim")
            self._seed(root, live_perf, dropped)
            self._source(root)
            failures = [
                f for f in check_docs_constants(root)
                if "graph builder version" in f
            ]
            self.assertEqual(len(failures), 1, failures)
            message = failures[0]
            self.assertIn(f"`{expected}`", message)
            self.assertIn("to docs/RELIABILITY.md", message)
            fix = re.search(r'fix: add a line containing "([^"]+)"', message)
            self.assertIsNotNone(fix, message)
            self.assertEqual(fix.group(1), f"graph builder version `{expected}`")
            # Apply the stated fix verbatim: add exactly the named line.
            doc = root / "docs" / "RELIABILITY.md"
            doc.write_text(
                doc.read_text(encoding="utf-8") + fix.group(1) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                [f for f in check_docs_constants(root)
                 if "graph builder version" in f],
                [],
            )

    def test_absent_docs_are_out_of_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(check_docs_constants(Path(tmp)), [])

    def test_all_nine_claims_are_source_only(self):
        claims = _claims()
        self.assertEqual(len(claims), 9)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, _, _, _ in claims:
                doc = root / rel
                doc.parent.mkdir(parents=True, exist_ok=True)
                doc.write_text("# Project-owned facts\n", encoding="utf-8")
            self.assertEqual(check_docs_constants(root), [])
            self._source(root)
            failures = check_docs_constants(root)
            self.assertEqual(len(failures), len(claims), failures)
            for _, label, _, _ in claims:
                self.assertTrue(any(label in failure for failure in failures), label)

    def test_all_nine_mismatched_claims_fail_in_source(self):
        claims = _claims()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._source(root)
            by_doc: dict[str, list[str]] = {}
            for rel, _, pattern, _ in claims:
                by_doc.setdefault(rel, []).append(
                    pattern.pattern.replace("([^`]+)", "stale-value")
                )
            for rel, lines in by_doc.items():
                doc = root / rel
                doc.parent.mkdir(parents=True, exist_ok=True)
                doc.write_text("\n".join(lines) + "\n", encoding="utf-8")
            failures = check_docs_constants(root)
            self.assertEqual(len(failures), len(claims), failures)
            self.assertTrue(all("does not match" in failure for failure in failures))

    def test_consumer_with_packaged_scripts_and_own_docs_is_exempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(
                root,
                "# Product performance budget\nOur docs embedding model `product-model`.\n",
                "# Product reliability\nindex_freshness states: `product-state`.\n",
            )
            spec = root / "docs/specs/mcp-tool-surface.md"
            spec.parent.mkdir(parents=True)
            spec.write_text("# Product MCP surface\n", encoding="utf-8")
            shipped = root / ".wavefoundry/framework/scripts/indexer.py"
            shipped.parent.mkdir(parents=True)
            shipped.write_text("DOCS_MODEL = 'packaged-model'\n", encoding="utf-8")
            self.assertEqual(check_docs_constants(root), [])
            self._config(root, {"framework_internal_constants": False})
            self.assertEqual(check_docs_constants(root), [])
            self._source(root)
            self.assertEqual(len(check_docs_constants(root)), len(_claims()))

    def test_canonical_constants_claim_activates_after_a_deferred_legacy_move(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._source(root)
            old, new = (root / path for path in ("docs/specs/mcp-tool-surface.md",
                                                 "docs/architecture/contracts/mcp-tool-surface.md"))
            for path in (old, new):
                path.parent.mkdir(parents=True)
                path.write_text("# Unrelated text", encoding="utf-8")
            issues = check_docs_constants(root)
            self.assertEqual(len(issues), 1)
            self.assertIn(old.relative_to(root).as_posix(), issues[0])
            old.unlink()
            issues = check_docs_constants(root)
            self.assertEqual(len(issues), 1)
            self.assertIn(new.relative_to(root).as_posix(), issues[0])

    def test_mcp_outcomes_follow_unique_contract_identity(self):
        for folder in ("docs/specs", "docs/architecture/contracts", "docs/architecture/contracts/sub"):
            for prefix in ("", "26abc-contract "):
                rel = f"{folder}/{prefix}mcp-tool-surface.md"
                with self.subTest(rel=rel), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    self._source(root)
                    doc = root / rel
                    doc.parent.mkdir(parents=True)
                    doc.write_text("configured_gates outcomes: `wrong`", encoding="utf-8")
                    issues = check_docs_constants(root)
                    self.assertEqual(len(issues), 1, issues)
                    self.assertIn(rel, issues[0])
                    self.assertIn("does not match", issues[0])
                    valid = "/".join(public_contract.CONFIGURED_GATE_OUTCOMES)
                    doc.write_text(f"configured_gates outcomes: `{valid}`", encoding="utf-8")
                    self.assertEqual(check_docs_constants(root), [])
                    conflict = doc.with_name("27def-contract mcp-tool-surface.md")
                    conflict.write_text("Other contract", encoding="utf-8")
                    issues = check_docs_constants(root)
                    self.assertTrue(any("ambiguous" in issue and rel in issue for issue in issues), issues)

    def test_contract_lookup_excludes_change_packages_and_refuses_linked_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._source(root)
            archived = root / "docs/specs/changes/one/26abc-contract mcp-tool-surface.md"
            archived.parent.mkdir(parents=True)
            archived.write_text("configured_gates outcomes: `wrong`", encoding="utf-8")
            self.assertEqual(check_docs_constants(root), [])
            page = root / "docs/specs/26abc-contract mcp-tool-surface.md"
            try:
                page.symlink_to(archived)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            self.assertIn("expected a regular MCP tool contract", " ".join(check_docs_constants(root)))

    def test_real_docs_lint_cli_respects_source_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, "# Product performance\n", "# Product reliability\n")
            spec = root / "docs/specs/mcp-tool-surface.md"
            spec.parent.mkdir(parents=True)
            spec.write_text("# Product MCP\n", encoding="utf-8")
            shipped = root / ".wavefoundry/framework/scripts/indexer.py"
            shipped.parent.mkdir(parents=True)
            shipped.write_text("DOCS_MODEL = 'packaged-model'\n", encoding="utf-8")
            command = [sys.executable, "-B", str(SCRIPTS_ROOT / "docs_lint.py")]
            env = {**os.environ, "PROJECT_ROOT": str(root)}
            consumer = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotIn("docs embedding model", consumer.stderr)
            self.assertNotIn("configured_gates outcomes", consumer.stderr)
            self._source(root)
            source = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(source.returncode, 0)
            self.assertIn("docs embedding model", source.stderr)
            self.assertIn("configured_gates outcomes", source.stderr)

    def test_invalid_config_fails_instead_of_disabling_source_check(self):
        cases = (
            ("string", '{"docs_lint": {"framework_internal_constants": "true"}}'),
            ("number", '{"docs_lint": {"framework_internal_constants": 1}}'),
            ("null", '{"docs_lint": {"framework_internal_constants": null}}'),
            ("section", '{"docs_lint": true}'),
            ("root", '[]'),
            ("malformed", '{'),
        )
        for name, raw in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / "docs/workflow-config.json"
                path.parent.mkdir(parents=True)
                path.write_text(raw, encoding="utf-8")
                failures = check_docs_constants(root)
                self.assertEqual(len(failures), 1, failures)
                self.assertIn("docs/workflow-config.json", failures[0])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs/workflow-config.json").mkdir(parents=True)
            self.assertIn("unreadable", check_docs_constants(root)[0])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "docs/workflow-config.json"
            path.parent.mkdir(parents=True)
            path.symlink_to(root / "missing-config.json")
            self.assertIn("unreadable", check_docs_constants(root)[0])

    def test_optional_changelog_claim_still_runs_for_consumer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [Unreleased]\n\n- `CHUNKER_VERSION` to 1\n",
                encoding="utf-8",
            )
            failures = check_docs_constants(root)
            self.assertEqual(len(failures), 1, failures)
            self.assertIn("CHUNKER_VERSION", failures[0])


class ChangelogConstantsTests(unittest.TestCase):
    """Wave 1wip2 (1wgwn): CHANGELOG version-constant claims. One claims
    engine, two homes: the docs gate checks the top section only while it is
    `## [Unreleased]`; build_pack checks the section being packed (covered in
    test_build_pack). Claims are optional-but-must-match; historical sections
    are never checked."""

    def setUp(self):
        import importlib
        import sys
        sys.path.insert(0, str(SCRIPTS_ROOT / "wave_lint_lib"))
        from wave_lint_lib import docs_constants_validators as dcv
        self.dcv = dcv

    def _live(self, name):
        rel, const = self.dcv._CHANGELOG_CONSTANT_SOURCES[name]
        return self.dcv._module_constant(rel, const)

    def test_live_repo_top_section_state_is_handled(self):
        # Whatever the current top-section state (dated post-release, or
        # Unreleased mid-cycle), the docs-gate home must report no failures
        # on the healthy tree. Today the top section is dated, which pins the
        # designed no-op state (the post-release deadlock the council found).
        self.assertEqual(
            self.dcv.check_changelog_unreleased_constants(REPO_ROOT), []
        )

    def test_dated_top_section_is_a_no_op_even_with_stale_claim(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [1.0.0] - 2026-01-01\n\n"
                "- `CHUNKER_VERSION` to 1 (stale but RELEASED history)\n",
                encoding="utf-8",
            )
            self.assertEqual(
                self.dcv.check_changelog_unreleased_constants(root), []
            )

    def test_unreleased_top_section_catches_stale_claim(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [Unreleased]\n\n"
                "- `CHUNKER_VERSION` to 1\n\n"
                "## [1.0.0] - 2026-01-01\n\n- `WALKER_VERSION` to 2 (historical)\n",
                encoding="utf-8",
            )
            failures = self.dcv.check_changelog_unreleased_constants(root)
            self.assertEqual(len(failures), 1, failures)
            self.assertIn("`CHUNKER_VERSION` claim `1`", failures[0])
            self.assertIn("fix: change `1` to", failures[0])

    def test_unreleased_top_section_with_matching_or_absent_claims_passes(self):
        import tempfile
        live = self._live("CHUNKER_VERSION")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [Unreleased]\n\n"
                f"- rechunk; `CHUNKER_VERSION` to {live}\n"
                "- a bullet with no constant claim at all\n",
                encoding="utf-8",
            )
            self.assertEqual(
                self.dcv.check_changelog_unreleased_constants(root), []
            )

    def test_shared_engine_catches_the_shipped_pm1l_phrasing(self):
        stale = (
            "- `WALKER_VERSION` moved to "
            + self._live("WALKER_VERSION")
            + " and\n  `CHUNKER_VERSION` to 34, so existing indexes converge."
        )
        failures = self.dcv.check_changelog_section_constants(stale, "ctx")
        self.assertEqual(len(failures), 1, failures)
        self.assertIn("`CHUNKER_VERSION` claim `34`", failures[0])

    def test_historical_quoted_phrasings_never_match(self):
        hist = (
            '`CHUNKER_VERSION` bumps from `"24"` to `"25"`; '
            "`CHUNKER_VERSION` is unchanged, so there is no re-chunk."
        )
        self.assertEqual(
            self.dcv.check_changelog_section_constants(hist, "ctx"), []
        )

    def test_check_docs_constants_carries_the_changelog_home(self):
        # The claims ride the existing entry point — no new gate surface.
        import inspect
        src = inspect.getsource(self.dcv.check_docs_constants)
        self.assertIn("check_changelog_unreleased_constants", src)


class ScaffoldingIntegrityTests(unittest.TestCase):
    """AC-5: fixtures are this session's actual defect shapes."""

    def _wave(self, root: Path, wave_id: str, status: str, signoff_line: str) -> Path:
        # The configured waves root and record vocabulary (the shipped
        # profile, or a profile's).
        import vocabulary_profile as vp
        from record_layout_support import RecordTreeBuilder

        d = RecordTreeBuilder(root).waves_dir / wave_id
        d.mkdir(parents=True, exist_ok=True)
        (d / vp.RECORD_FILENAME).write_text(
            f"{vp.RECORD_TITLE}\n\nStatus: {status}\n\n{vp.ID_KEY}: `{wave_id}`\n\n"
            f"## Review Evidence\n\n{signoff_line}\n",
            encoding="utf-8",
        )
        return d

    @staticmethod
    def _change_doc(directory: Path, change_id: str, wave_value: str) -> None:
        import vocabulary_profile as vp

        (directory / f"{change_id}.md").write_text(
            f"# T\n\n{vp.MEMBER_ID_LABEL}: `{change_id}`\n{vp.BACKREF_LABEL}: {wave_value}\n",
            encoding="utf-8",
        )

    def test_unbracketed_preapproval_signoff_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # The actual defect: the placeholder pasted WITHOUT its brackets,
            # which the close gate reads as a real approval.
            self._wave(root, "1x live", "active",
                       "- operator-signoff: approved when operator confirms closure")
            failures = check_wave_scaffolding_integrity(root)
            self.assertTrue(any("unbracketed pre-approval" in f for f in failures), failures)

    def test_bracketed_placeholder_and_real_approval_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._wave(root, "1x live", "active",
                       "- operator-signoff: <approved when operator confirms closure>")
            self._wave(root, "1y live", "active",
                       "- operator-signoff: approved")
            self.assertEqual(check_wave_scaffolding_integrity(root), [])

    def test_closed_waves_are_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._wave(root, "1x old", "closed",
                       "- operator-signoff: approved when operator confirms closure")
            self.assertEqual(check_wave_scaffolding_integrity(root), [])

    def test_admitted_doc_wave_tbd_and_mismatch_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = self._wave(root, "1x live", "active",
                           "- operator-signoff: <approved when operator confirms closure>")
            import vocabulary_profile as vp

            self._change_doc(d, "1abcd-enh thing", "TBD")
            self._change_doc(d, "1abce-enh other", "`1zzzz wrong-wave`")
            failures = check_wave_scaffolding_integrity(root)
            self.assertTrue(any(f"{vp.BACKREF_LABEL}: TBD" in f for f in failures), failures)
            self.assertTrue(any("does not match the containing" in f for f in failures), failures)

    def test_matching_wave_reference_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = self._wave(root, "1x live", "active",
                           "- operator-signoff: <approved when operator confirms closure>")
            self._change_doc(d, "1abcd-enh thing", "`1x live`")
            self.assertEqual(check_wave_scaffolding_integrity(root), [])

    def test_live_repo_is_clean(self):
        self.assertEqual(check_wave_scaffolding_integrity(REPO_ROOT), [])


if __name__ == "__main__":
    unittest.main()
