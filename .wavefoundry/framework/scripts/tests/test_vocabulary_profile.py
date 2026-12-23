"""Vocabulary profile validation and the discovery diagnostic (wave 1z8mm, change 1z826).

AC-5: each validation rule refuses a profile violating it, with a diagnostic
naming the field.
AC-4: a waves root whose folders hold a record under another filename produces
the advisory ``record_file_not_found`` diagnostic from ``list_waves``,
``wf_current_wave`` and docs-lint; a root with no candidate folders produces none.
"""
from __future__ import annotations

import importlib.util
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import record_paths  # noqa: E402
import vocabulary_profile  # noqa: E402
from record_layout_support import (  # noqa: E402
    ProfileInvalid, apply_layout, apply_profile, copy_scripts_tree, patch_layout,
    shipped_default_profile, with_vocabulary,
)
from server_tools_support import _make_repo, load_server  # noqa: E402
import test_docs_lint as _docs_lint  # noqa: E402  (module import keeps its tests out of this module)
from wave_lint_lib.constants import SENSOR_POLARITY_REGISTRY  # noqa: E402
from wave_lint_lib.wave_validators import record_discovery_findings  # noqa: E402


# The configured record filename, and a name a record written under another
# profile could carry instead.
RECORD = vocabulary_profile.RECORD_FILENAME
OTHER_RECORD = "other-record.md"


def _errors(**overrides) -> list[str]:
    with patch.multiple(vocabulary_profile, **overrides):
        return vocabulary_profile.validation_errors()


class ValidationTests(unittest.TestCase):
    def assertRefused(self, field: str, **overrides) -> None:
        errors = _errors(**overrides)
        self.assertTrue(errors, f"{overrides} was accepted")
        self.assertTrue(any(field in e for e in errors), f"{field} not named in {errors}")
        with patch.multiple(vocabulary_profile, **overrides):
            with self.assertRaisesRegex(vocabulary_profile.VocabularyProfileInvalid,
                                        rf"^vocabulary_profile_invalid: .*{field}"):
                vocabulary_profile.validate()

    def test_default_profile_is_valid(self) -> None:
        self.assertEqual(vocabulary_profile.validation_errors(), [])

    def test_roster_aliases_respect_the_archive_fields(self) -> None:
        fields = {name: getattr(vocabulary_profile, name) for name in vocabulary_profile.FIELD_NAMES}
        for item, heading, summary, expected in (
                ("Spec", "## Specs", "## Wave Summary", ("## Specs", "## Changes")),
                ("Spec", "## Specs", "## Changes", ("## Specs",)),
                ("Spec", "##  Specs ###", "## Changes ##", ("##  Specs ###",)),
                ("Wave", "## Waves", "## Set Summary", ("## Waves",))):
            with self.subTest(heading=heading, summary=summary), patch.object(
                    vocabulary_profile, "ARCHIVE_PROFILE",
                    dict(fields, ITEM_NAME=item, MEMBER_HEADING=heading, SUMMARY_HEADING=summary)):
                profile = vocabulary_profile.archive_profile()
                self.assertEqual(profile.member_headings(), expected)
                for candidate in ("## Specs", "## Changes", "## Waves"):
                    self.assertEqual(bool(re.fullmatch(profile.MEMBER_HEADING_RE, candidate)),
                                     candidate in expected)

    def test_empty_multiline_or_padded_values_are_refused(self) -> None:
        self.assertRefused("CONTAINER_NAME", CONTAINER_NAME="")
        self.assertRefused("ITEM_NAME_PLURAL", ITEM_NAME_PLURAL="   ")
        self.assertRefused("MEMBER_ID_LABEL", MEMBER_ID_LABEL="Item\nID")
        self.assertRefused("BACKREF_LABEL", BACKREF_LABEL=" Set")
        self.assertRefused("ID_KEY", ID_KEY=None)

    def test_title_must_be_level_one(self) -> None:
        self.assertRefused("RECORD_TITLE", RECORD_TITLE="## Set Record")
        self.assertRefused("RECORD_TITLE", RECORD_TITLE="Set Record")

    def test_summary_and_member_headings_must_be_level_two(self) -> None:
        self.assertRefused("SUMMARY_HEADING", SUMMARY_HEADING="# Set Summary")
        self.assertRefused("SUMMARY_HEADING", SUMMARY_HEADING="### Set Summary")
        self.assertRefused("MEMBER_HEADING", MEMBER_HEADING="Waves")

    def test_labels_refuse_colon_and_backtick(self) -> None:
        self.assertRefused("ID_KEY", ID_KEY="set-id:")
        self.assertRefused("MEMBER_ID_LABEL", MEMBER_ID_LABEL="Wave `ID`")
        self.assertRefused("MEMBER_STATUS_LABEL", MEMBER_STATUS_LABEL="Wave: Status")
        self.assertRefused("BACKREF_LABEL", BACKREF_LABEL="Set`")

    def test_record_filename_must_be_a_bare_markdown_name(self) -> None:
        self.assertRefused("RECORD_FILENAME", RECORD_FILENAME="records/set.md")
        self.assertRefused("RECORD_FILENAME", RECORD_FILENAME="set\\record.md")
        self.assertRefused("RECORD_FILENAME", RECORD_FILENAME="set.txt")

    def test_record_filename_must_not_be_reserved(self) -> None:
        for reserved in ("README.md", "plan-template.md"):
            self.assertRefused("RECORD_FILENAME", RECORD_FILENAME=reserved)

    def test_headings_must_differ(self) -> None:
        self.assertRefused("MEMBER_HEADING", SUMMARY_HEADING="## Waves", MEMBER_HEADING="## Waves")
        self.assertRefused("MEMBER_HEADING", SUMMARY_HEADING="##  Members ###", MEMBER_HEADING="## Members")

    def test_headings_must_not_collide_with_fixed_headings(self) -> None:
        self.assertRefused("MEMBER_HEADING", MEMBER_HEADING="## Progress Log")
        self.assertRefused("SUMMARY_HEADING", SUMMARY_HEADING="## Items")
        self.assertRefused("SUMMARY_HEADING", SUMMARY_HEADING="##  Items ##")

    def test_labels_must_not_collide_with_fixed_labels(self) -> None:
        self.assertRefused("MEMBER_STATUS_LABEL", MEMBER_STATUS_LABEL="Status")
        self.assertRefused("BACKREF_LABEL", BACKREF_LABEL="Depends On")
        self.assertRefused("MEMBER_ID_LABEL", MEMBER_ID_LABEL="Item ID")

    def test_previous_status_label_is_checked_as_derived(self) -> None:
        # The derived label is computed at import; a collision through it is
        # refused under its own name.
        self.assertRefused("PREVIOUS_STATUS_LABEL", PREVIOUS_STATUS_LABEL="Previous Item Status")

    def test_headings_must_not_prefix_each_other(self) -> None:
        # Readers test headings by substring (`MEMBER_HEADING in text`).
        self.assertRefused("MEMBER_HEADING", MEMBER_HEADING="## Set", SUMMARY_HEADING="## Set Summary")
        self.assertRefused("SUMMARY_HEADING", SUMMARY_HEADING="## Members Summary", MEMBER_HEADING="## Members")

    def test_headings_must_not_prefix_a_fixed_heading(self) -> None:
        self.assertRefused("MEMBER_HEADING", MEMBER_HEADING="## Progress")
        self.assertRefused("SUMMARY_HEADING", SUMMARY_HEADING="## Objectives")

    def test_labels_may_prefix_each_other(self) -> None:
        # Change 1z8os (AC-1): labels are written and read in colon form at the
        # start of a line, so `Wave:`, `Wave ID:` and `Wave Status:` are
        # distinct tokens (this test inverts test_labels_must_not_prefix_each_other).
        wave_set = dict(BACKREF_LABEL="Wave", MEMBER_ID_LABEL="Wave ID",
                        MEMBER_STATUS_LABEL="Wave Status", PREVIOUS_STATUS_LABEL="Previous Wave Status")
        self.assertEqual(_errors(**wave_set), [])
        with patch.multiple(vocabulary_profile, **wave_set):
            vocabulary_profile.validate()

    def test_archive_profile_accepts_the_prefix_label_set(self) -> None:
        # AC-1: ARCHIVE_PROFILE goes through the same validation.
        fields = {name: getattr(vocabulary_profile, name) for name in vocabulary_profile.FIELD_NAMES}
        fields.update(BACKREF_LABEL="Wave", MEMBER_ID_LABEL="Wave ID", MEMBER_STATUS_LABEL="Wave Status")
        self.assertEqual(vocabulary_profile.validation_errors(fields), [])
        with patch.object(vocabulary_profile, "ARCHIVE_PROFILE", fields):
            vocabulary_profile.validate()
        duplicate = dict(fields, BACKREF_LABEL="wave id")
        self.assertTrue(any("BACKREF_LABEL" in e and "MEMBER_ID_LABEL" in e
                            for e in vocabulary_profile.validation_errors(duplicate)))

    def test_labels_must_not_prefix_a_fixed_label(self) -> None:
        self.assertRefused("MEMBER_STATUS_LABEL", MEMBER_STATUS_LABEL="Stat",
                           PREVIOUS_STATUS_LABEL="Previous Stat")
        self.assertRefused("BACKREF_LABEL", BACKREF_LABEL="Depends On Set")

    def test_fixed_label_check_is_case_insensitive(self) -> None:
        # AC-3: `status:` is read case-insensitively (memory_backfill, the Stop
        # hook), so a case variant of a fixed label is refused.
        self.assertRefused("MEMBER_STATUS_LABEL", MEMBER_STATUS_LABEL="status",
                           PREVIOUS_STATUS_LABEL="Previous status")
        self.assertRefused("BACKREF_LABEL", BACKREF_LABEL="OWNER")
        self.assertRefused("MEMBER_STATUS_LABEL", MEMBER_STATUS_LABEL="stat",
                           PREVIOUS_STATUS_LABEL="Previous stat")

    def test_labels_must_differ_from_each_other(self) -> None:
        self.assertRefused("BACKREF_LABEL", BACKREF_LABEL=vocabulary_profile.MEMBER_ID_LABEL)
        self.assertRefused("ID_KEY", ID_KEY=vocabulary_profile.BACKREF_LABEL)

    def test_labels_differing_only_in_case_are_refused(self) -> None:
        # AC-3: duplicates are compared casefolded.
        self.assertRefused("BACKREF_LABEL", BACKREF_LABEL=vocabulary_profile.MEMBER_ID_LABEL.lower())
        self.assertRefused("ID_KEY", ID_KEY=vocabulary_profile.BACKREF_LABEL.upper())


class RetirementProfileTests(unittest.TestCase):
    """Exercise import validation through the distribution profile loader."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.scripts = copy_scripts_tree(Path(tmp.name), with_support=False)

    def _load(self, **overrides):
        apply_profile(self.scripts, with_vocabulary(shipped_default_profile(), **overrides))
        spec = importlib.util.spec_from_file_location("scratch_profile", self.scripts / "vocabulary_profile.py")
        profile = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(profile)
        return profile

    def test_retirement_preserves_history_and_the_fixed_feat_remedy(self) -> None:
        shipped = self._load()
        self.assertEqual(shipped.EXTRA_RETIRED_CHANGE_KINDS, {})
        self.assertEqual(shipped.RETIRED_CHANGE_KINDS, ("feat",))
        feat = ("Change kind 'feat' is retired for new changes; existing 'feat' ids stay valid. "
                "Plan the work as one or more enhancement changes with kind 'enh' (wf_new_enhancement).")
        self.assertEqual(shipped.retired_kind_message("feat"), feat)
        extras = ["decision", "spike"]
        active = self._load(EXTRA_CHANGE_KINDS=extras)
        self.assertIn("decision", active.MINTABLE_CHANGE_KINDS)
        remedy = "Publish a new ADR with wf_new_adr."
        retired = self._load(EXTRA_CHANGE_KINDS=extras, EXTRA_RETIRED_CHANGE_KINDS={"decision": remedy})
        self.assertEqual(retired.CHANGE_KIND_RE, active.CHANGE_KIND_RE)
        self.assertIn("decision", retired.CHANGE_KINDS)
        self.assertEqual(retired.RETIRED_CHANGE_KINDS, ("feat", "decision"))
        self.assertEqual(retired.MINTABLE_CHANGE_KINDS, shipped.MINTABLE_CHANGE_KINDS + ("spike",))
        self.assertEqual(retired.retired_kind_message("feat"), feat)
        self.assertEqual(retired.retired_kind_message("decision"),
                         "Change kind 'decision' is retired for new changes; existing 'decision' ids stay valid. "
                         + remedy)

    def _assert_invalid(self, mapping) -> None:
        with self.assertRaisesRegex(ProfileInvalid, "vocabulary_profile_invalid: EXTRA_RETIRED_CHANGE_KINDS") as caught:
            self._load(EXTRA_CHANGE_KINDS=["decision"], EXTRA_RETIRED_CHANGE_KINDS=mapping)
        diagnostic = str(caught.exception).split("vocabulary_profile_invalid: ")[-1]
        self.assertTrue(diagnostic.isprintable())
        self.assertLessEqual(len(diagnostic), 200)

    def test_malformed_mappings_and_non_extra_keys_fail_on_import(self) -> None:
        for mapping in (None, [], "decision", {1: "Use wf_new_adr."},
                        {"spike": "Undeclared."}, {"feat": "Override."}, {"enh": "Retire."},
                        {"adr": "Reserved."}, {"arc": "Reserved."}, {"bad\nkey": "Invalid."}):
            with self.subTest(mapping=mapping):
                self._assert_invalid(mapping)

    def test_guidance_is_bounded_printable_text(self) -> None:
        limit = "é" * 200
        profile = self._load(EXTRA_CHANGE_KINDS=["decision"], EXTRA_RETIRED_CHANGE_KINDS={"decision": limit})
        self.assertTrue(profile.retired_kind_message("decision").endswith(limit))
        for remedy in (None, False, 42, [], {}, "", "  ", limit + "x", "a\nb", "a\rb", "a\tb",
                       "a\0b", "a\x1b[31m", "a\x7fb", "a\x85b", "a\u2028b", "a\u202eb"):
            with self.subTest(remedy=remedy):
                self._assert_invalid({"decision": remedy})


class DiscoveryDiagnosticTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _make_repo(Path(self.tmp.name))
        roots = record_paths.load_record_roots(self.root)
        self.waves, self.waves_rel = roots.waves, roots.waves_rel
        # The flat layout unless a test patches it: the nested cases say so.
        apply_layout(self, modules=(record_paths,), nested=False)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _folder(self, name: str, record: str) -> None:
        folder = self.waves / name
        folder.mkdir(parents=True)
        (folder / record).write_text("# Set Record\n\nset-id: `1abcd`\n", encoding="utf-8")

    def test_registered_advisory(self) -> None:
        self.assertEqual(SENSOR_POLARITY_REGISTRY["record_file_not_found"]["polarity"], "advisory")

    def test_fresh_install_is_silent(self) -> None:
        self.assertIsNone(record_paths.record_discovery_mismatch(self.root))
        self.waves.mkdir(parents=True)
        self.assertIsNone(record_paths.record_discovery_mismatch(self.root))
        self.assertEqual(record_discovery_findings(self.root), [])

    def test_matching_record_is_silent(self) -> None:
        self._folder("1abcd first", RECORD)
        self._folder("1abce second", OTHER_RECORD)
        self.assertIsNone(record_paths.record_discovery_mismatch(self.root))

    def test_other_record_filename_reports(self) -> None:
        self._folder("1abcd first", OTHER_RECORD)
        self._folder("1abce second", OTHER_RECORD)
        message = record_paths.record_discovery_mismatch(self.root)
        self.assertRegex(
            message, rf"^record_file_not_found: the waves root has 2 folder\(s\) but none holds `{re.escape(RECORD)}`")
        self.assertEqual(record_discovery_findings(self.root), [f"{self.waves_rel}/: {message}"])

    # Change 1z8ql: candidates without a (non-dot) file are ignored.
    def _fileless_shapes(self) -> None:
        (self.waves / "1abcd empty").mkdir(parents=True)
        (self.waves / "group-a" / "inner").mkdir(parents=True)
        (self.waves / "group-b").mkdir(parents=True)
        (self.waves / "group-b" / ".gitkeep").write_text("", encoding="utf-8")
        (self.waves / "group-b" / ".DS_Store").write_bytes(b"\0")

    def test_fileless_folders_are_silent_flat(self) -> None:
        self._fileless_shapes()
        self.assertIsNone(record_paths.record_discovery_mismatch(self.root))
        self.assertEqual(record_discovery_findings(self.root), [])

    def test_fileless_folders_are_silent_nested(self) -> None:
        self._fileless_shapes()
        with patch_layout(modules=(record_paths,), nested=True, max_depth=4):
            self.assertIsNone(record_paths.record_discovery_mismatch(self.root))

    def test_renamed_record_beside_fileless_folders_reports_only_counted_folders(self) -> None:
        self._fileless_shapes()
        self._folder("1abce renamed", OTHER_RECORD)
        message = record_paths.record_discovery_mismatch(self.root)
        self.assertRegex(message, r"^record_file_not_found: the waves root has 1 folder\(s\) ")

    def test_renamed_nested_leaf_under_fileless_group_reports(self) -> None:
        leaf = self.waves / "group" / "1abcd renamed"
        leaf.mkdir(parents=True)
        (leaf / OTHER_RECORD).write_text("# Set Record\n", encoding="utf-8")
        with patch_layout(modules=(record_paths,), nested=True, max_depth=4):
            message = record_paths.record_discovery_mismatch(self.root)
        self.assertRegex(message, r"^record_file_not_found: the waves root has 1 folder\(s\) ")
        # Flat layout never looks below the group, which holds no file: silent.
        self.assertIsNone(record_paths.record_discovery_mismatch(self.root))

    def test_unlistable_folder_counts_as_fileless(self) -> None:
        self._folder("1abcd renamed", OTHER_RECORD)
        leaf = (self.waves / "1abcd renamed").resolve()
        real_scandir = record_paths.os.scandir

        def scandir(path="."):
            # Only the leaf's own listing fails; the candidate walk (which may
            # list the waves root through os.scandir too) is left intact.
            if Path(path).resolve() == leaf:
                raise PermissionError("denied")
            return real_scandir(path)

        # Control: without the failure the renamed record is reported.
        self.assertIsNotNone(record_paths.record_discovery_mismatch(self.root))
        with patch.object(record_paths.os, "scandir", side_effect=scandir):
            self.assertEqual([d.name for d in record_paths.walk_wave_candidates(self.root)], ["1abcd renamed"])
            self.assertIsNone(record_paths.record_discovery_mismatch(self.root))

    def test_server_listing_and_current_wave_report(self) -> None:
        srv = load_server()
        self._folder("1abcd first", OTHER_RECORD)
        listed = srv.wf_list_waves_response(self.root)
        current = srv.wf_current_wave_response(self.root)
        for response in (listed, current):
            codes = [d.get("code") for d in response.get("diagnostics", [])]
            self.assertIn("record_file_not_found", codes, response)

    def test_server_is_silent_on_a_fresh_install(self) -> None:
        srv = load_server()
        for response in (srv.wf_list_waves_response(self.root), srv.wf_current_wave_response(self.root)):
            codes = [d.get("code") for d in response.get("diagnostics", [])]
            self.assertNotIn("record_file_not_found", codes, response)


class DiscoveryLintTests(unittest.TestCase):
    def setUp(self) -> None:
        self.helper = _docs_lint.DocsLintFixtureTests()

    def test_lint_warns_when_records_use_another_filename(self) -> None:
        root = self.helper.copy_fixture()
        try:
            waves_rel = record_paths.load_record_roots(root).waves_rel
            records = sorted(record_paths.load_record_roots(root).waves.rglob(RECORD))
            self.assertTrue(records, "fixture holds no container record")
            for record in records:
                record.rename(record.with_name(OTHER_RECORD))
            result = self.helper.run_docs_lint(root)
        finally:
            shutil.rmtree(root)
        self.assertRegex(
            result.stderr,
            rf"(?m)^WARNING: {re.escape(waves_rel)}/: record_file_not_found: .*advisory sensor `record_file_not_found`",
        )
        self.assertNotRegex(result.stderr, r"(?m)^ERROR: .*record_file_not_found")

    def test_lint_is_silent_on_the_fixture(self) -> None:
        root = self.helper.copy_fixture()
        try:
            result = self.helper.run_docs_lint(root)
        finally:
            shutil.rmtree(root)
        self.assertNotIn("record_file_not_found", result.stderr)


if __name__ == "__main__":
    unittest.main()
