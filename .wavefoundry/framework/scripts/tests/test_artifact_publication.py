"""Publication and recovery on disposable repositories, below the MCP lock."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote, unquote

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import artifact_publication  # noqa: E402
import record_paths  # noqa: E402


ADR = """# <id>-adr — Checkout service

Owner: Engineering
Status: proposed
Last verified: 2026-12-22

## Context

Two storefronts calculate order totals differently.

## Decision

Both storefronts will submit carts to the checkout service.

## Consequences

Orders will use one pricing rule and depend on service availability.

## Alternatives Considered

A shared library would require coordinated client updates.
"""

TABLE = """| ADR | Title | Status |
|-----|-------|--------|
"""
# The live index has two historical owners of this ID and a link outside the table.
LEGACY_BULLET = "- [Index Build Source Races](1yj14-adr%20index-build-source-races.md) — retry.\n"
DECISIONS = """# Architecture Decision Records

Owner: Engineering
Status: active
Last verified: 2026-12-22

## Index

""" + TABLE + """| [12tm5-adr](12tm5-adr%20semver-versioning-contract.md) | Semver Versioning Contract | accepted |
| [12tm5-adr](12tm5-adr%20python-tool-environment.md) | Python Tool Environment | accepted |

""" + LEGACY_BULLET


class PublicationCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.write("docs/workflow-config.json",
                   '{"lifecycle_id_policy":{"epoch_utc":"2020-02-02T02:02:00Z","hour_offset":0}}')

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
        return path

    def snapshot(self):
        # Identity and mtime catch a replacement even if the bytes are identical.
        return {
            path.relative_to(self.root): (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
            for path in self.root.rglob("*") if path.is_file()
        }

    def publish(self, **overrides):
        args = dict(kind=self.kind, slug=self.slug, markdown=self.draft)
        return artifact_publication.publish(self.root, **(args | overrides))

    def refused(self, **overrides):
        before = self.snapshot()
        with self.assertRaises(ValueError) as caught:
            self.publish(**({"mode": "create"} | overrides))
        message = str(caught.exception)
        self.assertTrue(message)
        self.assertNotIn(str(self.root), message)
        self.assertNotIn("private-marker", message)
        self.assertEqual(self.snapshot(), before)

    def check_result(self, result, mode, created, updated, *, partial=False):
        self.assertEqual(result["mode"], mode)
        self.assertIs(result["created"], created)
        self.assertIs(result["index_updated"], updated)
        self.assertIs(result["partial"], partial)
        self.assertRegex(result["id"], rf"^[0-9a-z]{{5,6}}-{self.kind}$")
        page = self.folder / f"{result['id']} {self.slug}.md"
        self.assertEqual(result["path"], page.relative_to(self.root).as_posix())
        self.assertEqual(result["index_path"], self.index.relative_to(self.root).as_posix())
        self.assertEqual(result["link"], quote(page.relative_to(self.index.parent).as_posix()))
        self.assertEqual(self.index.parent / unquote(result["link"]), page)
        return page

    def check_preview(self):
        before = self.snapshot()
        for _ in range(2):
            preview = self.publish()
            self.assertFalse(self.check_result(preview, "dry_run", False, False).exists())
            self.assertEqual(self.snapshot(), before)
        return preview

    def check_repair(self, saved):
        page = self.check_result(saved, "create", True, False, partial=True)
        self.assertRegex(saved["error"], r"(?i)retry")
        self.assertNotIn("private-marker", saved["error"])
        self.assertNotIn(str(self.root), saved["error"])
        self.assertTrue(page.is_file())
        before = self.snapshot()
        preview = self.publish()
        self.assertEqual(self.check_result(preview, "dry_run", False, False), page)
        self.assertEqual(self.snapshot(), before)
        self.refused(markdown=self.draft.replace("Engineering", "Operations"))
        repair = self.publish(mode="create")
        self.assertEqual(self.check_result(repair, "create", False, True), page)
        self.assertEqual(self.snapshot()[Path(saved["path"])], before[Path(saved["path"])])
        self.assertEqual(self.index.read_bytes().count(saved["link"].encode()), 1)

        complete = self.snapshot()
        replay = self.publish(mode="create")
        self.assertEqual(self.check_result(replay, "create", False, False), page)
        self.assertEqual(self.snapshot(), complete)

    def check_interruption(self):
        original = self.index.read_bytes()
        with mock.patch.object(artifact_publication.contained_files,
                               "write_contained_bytes", side_effect=OSError) as write:
            saved = self.publish(mode="create")
        write.assert_called_once()
        self.assertEqual(self.index.read_bytes(), original)
        self.check_repair(saved)


class DecisionTests(PublicationCase):
    kind = "adr"
    slug = "checkout-service"
    draft = ADR

    def setUp(self):
        super().setUp()
        self.index = self.write("docs/architecture/decisions/README.md", DECISIONS)
        self.folder = self.index.parent

    def test_preview_and_publication_preserve_history_and_substitute_only_heading(self):
        self.draft += "\n## References\n\nThe request path is `/orders/<id>`.\n"
        self.check_preview()
        result = self.publish(mode="create")
        page = self.check_result(result, "create", True, True)
        expected = self.draft.replace("<id>-adr", result["id"], 1)
        self.assertEqual(page.read_bytes(), expected.encode())
        row = f"| [{result['id']}]({result['link']}) | Checkout service | proposed |\n"
        updated = self.index.read_bytes()
        self.assertEqual(updated.count(result["link"].encode()), 1)
        self.assertIn(row.encode() + b"\n" + LEGACY_BULLET.encode(), updated)
        self.assertEqual(updated.replace(row.encode(), b""), DECISIONS.encode())

    def test_index_failure_then_repair_and_replay(self):
        self.check_interruption()

    def test_crlf_index_and_page_retain_their_endings(self):
        self.index.write_bytes(DECISIONS.replace("\n", "\r\n").encode())
        result = self.publish(mode="create", markdown=ADR.replace("\n", "\r\n"))
        for key in ("path", "index_path"):
            data = (self.root / result[key]).read_bytes()
            self.assertIn(b"\r\n", data)
            self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def test_intervening_same_size_edit_survives_replacement_and_retry(self):
        edited = DECISIONS.replace("Engineering", "Development").encode()

        def intervene(stage):
            if stage == "publish":
                self.index.write_bytes(edited)

        with mock.patch.object(artifact_publication.contained_files, "_checkpoint", side_effect=intervene):
            saved = self.publish(mode="create")
        self.assertEqual(self.index.read_bytes(), edited)
        self.check_repair(saved)
        self.assertIn(b"Owner: Development", self.index.read_bytes())

    def test_invalid_arguments_do_not_publish_or_echo_input(self):
        for args in (
            {"mode": "private-marker"}, {"kind": "private-marker"},
            {"slug": "../private-marker"}, {"slug": "two--dashes"},
            {"slug": "abc\nprivate-marker"}, {"markdown": ""},
            {"markdown": ADR + "\ud800"},
        ):
            with self.subTest(args=args):
                self.refused(**args)

    def test_refuse_unfinished_or_unsafe_decisions(self):
        for old, new in (
            ("<id>-adr", "00001-adr"), ("Checkout service", "[Decision Title]"),
            ("Checkout service", "Checkout | private-marker"),
            ("Checkout service", "<b>private-marker</b>"),
            ("Engineering", ""), ("proposed", "proposed | accepted"),
            ("2026-12-22", "2026-02-30"), ("## Decision", "## Context"),
            ("Two storefronts calculate order totals differently.", ""),
            ("Both storefronts will submit carts to the checkout service.", "TODO"),
        ):
            with self.subTest(old=old, new=new):
                self.refused(markdown=ADR.replace(old, new))
        for section in ("Context", "Decision", "Consequences", "Alternatives Considered"):
            with self.subTest(section=section):
                self.refused(markdown=ADR.replace("## " + section, "## Other"))

    def test_missing_malformed_or_ambiguous_table(self):
        self.index.unlink()
        self.refused()
        for content in (
            DECISIONS.replace("## Index", "## History"),
            DECISIONS.replace(TABLE, ""), DECISIONS.replace("Title |", "Owner |"),
            DECISIONS + "\n" + TABLE, DECISIONS + "\n## Index\n\n" + TABLE,
        ):
            with self.subTest(content=content):
                self.index.write_bytes(content.encode())
                self.refused()

    def test_ambiguous_slug_even_with_identical_renderings(self):
        for identity in ("12345-adr", "12346-adr"):
            self.write(self.folder / f"{identity} {self.slug}.md", ADR.replace("<id>-adr", identity))
        self.refused()

    def test_recovery_refuses_duplicate_candidate_id_even_without_index_link(self):
        preview = self.check_preview()
        self.write(preview["path"], ADR.replace("<id>-adr", preview["id"]))
        self.write(self.folder / f"{preview['id']} other.md", "Historical page")
        self.refused()

    def test_draft_and_table_examples_are_not_live_sections(self):
        self.refused(markdown=ADR.replace("## Decision", "```md\n## Decision") + "\n```\n")
        self.index.write_bytes(("# Example\n\n```md\n" + DECISIONS + "```\n").encode())
        self.refused()

    def test_reject_unfinished_template_and_missing_owner(self):
        self.refused(markdown=ADR.replace("Engineering", "[owner]"))
        self.refused(markdown=ADR.replace("Orders will use one pricing rule and depend on service availability.",
                                         "**Positive:**\n- …\n\n**Negative / tradeoffs:**\n- …"))

    def test_conflicting_row_or_duplicate_link_blocks_replay(self):
        result = self.publish(mode="create")
        row = f"| [{result['id']}]({result['link']}) | Checkout service | proposed |\n"
        for conflict in (
            row + row, row.replace("proposed", "accepted"),
            row.replace(result["link"], result["link"].replace(self.slug, "different")),
            row.replace(f"[{result['id']}]", "[00001-adr]"),
        ):
            with self.subTest(conflict=conflict):
                self.index.write_bytes(DECISIONS.replace(TABLE, TABLE + conflict).encode())
                self.refused()

    def test_scan_errors_are_safe(self):
        for error in (
            PermissionError(str(self.root / "private-marker")),
            record_paths.RecordLayoutInvalid(["private-marker"]),
            record_paths.RecordRootUnreadable("unreadable", "docs", "private-marker"),
        ):
            with self.subTest(error=error), mock.patch.object(
                    artifact_publication.ids.record_paths, "_scandir", side_effect=error):
                self.refused()


CONTRACT = """# Checkout API

Owner: Engineering
Status: active
Last verified: 2026-12-22

## Behavior

Checkout rejects expired carts before charging the customer.

## Evidence

Source: src/checkout.py
Tests: tests/test_checkout.py
"""

CONTRACTS = "docs/architecture/contracts"
CONTRACT_INDEX = """# Behavior contracts

Owner: Engineering
Status: active
Last verified: 2026-12-22

- [Order history](orders.md) — legacy contract.
- [MCP tool surface (repository only)](https://example.org/docs/architecture/contracts/mcp-tool-surface.md)

## Adding a contract

Check the source and tests before publishing.
"""


class ContractTests(PublicationCase):
    kind = "contract"
    slug = "checkout-api"
    draft = CONTRACT

    def setUp(self):
        super().setUp()
        self.index = self.write(CONTRACTS + "/index.md", CONTRACT_INDEX)
        self.folder = self.index.parent
        self.write(CONTRACTS + "/orders.md", "# Order history\n")

    def publish(self, **overrides):
        if self.folder != self.root / CONTRACTS:
            overrides.setdefault("collection", self.folder.relative_to(self.root).as_posix())
        return super().publish(**overrides)

    def check_contract(self):
        before = self.snapshot()
        self.check_preview()
        result = self.publish(mode="create")
        page = self.check_result(result, "create", True, True)
        self.assertEqual(page.read_bytes(), CONTRACT.encode())
        bullet = f"- [{result['id']} · Checkout API]({result['link']})\n".encode()
        updated = self.index.read_bytes()
        self.assertEqual(updated.count(result["link"].encode()), 1)
        self.assertIn(bullet + b"\n## Adding a contract", updated)
        self.assertEqual(updated.replace(bullet, b""), CONTRACT_INDEX.encode())
        after = self.snapshot()
        for path, original in before.items():
            if self.root / path != self.index:
                self.assertEqual(after[path], original)

    def test_default_collection_preserves_legacy_links_and_techdocs_exclusions(self):
        self.write("mkdocs.yml", "docs_dir: docs\nexclude_docs: |\n  /architecture/contracts/mcp-tool-surface.md\n")
        self.check_contract()

    def test_nested_collection_uses_root_index(self):
        self.folder /= "payments/mobile"
        self.folder.mkdir(parents=True)
        self.check_contract()

    def test_nested_owner_without_root_index(self):
        self.index.unlink()
        self.index = self.write(CONTRACTS + "/payments/index.md", CONTRACT_INDEX)
        self.folder = self.index.parent
        self.check_contract()

    def test_legacy_root_owns_nested_collection(self):
        self.index = self.write("docs/specs/index.md", CONTRACT_INDEX)
        self.folder = self.index.parent / "payments"
        self.folder.mkdir()
        self.check_contract()

    def test_legacy_nested_index_owns_collection(self):
        self.index = self.write("docs/specs/payments/index.md", CONTRACT_INDEX)
        self.folder = self.index.parent
        self.check_contract()

    def test_failed_index_write_repairs_only_the_link(self):
        self.folder /= "payments"
        self.folder.mkdir()
        self.check_interruption()

    def test_orphan_matching_prediction_reuses_identity_without_rewriting(self):
        predicted = self.check_preview()
        page = self.write(predicted["path"], CONTRACT)
        before = self.snapshot()
        repair = self.publish(mode="create")
        self.assertEqual(self.check_result(repair, "create", False, True), page)
        self.assertEqual(self.snapshot()[Path(predicted["path"])], before[Path(predicted["path"])])
        self.assertEqual(self.index.read_bytes().count(predicted["link"].encode()), 1)

    def test_unfinished_behavior_evidence_and_unsafe_title(self):
        for old, new in (
            ("Checkout API", "[private-marker](bad)"), ("Checkout API", "Checkout\x00API"),
            ("Status: active", "Status: active\nStatus: proposed"),
            ("Checkout rejects expired carts before charging the customer.", "<!-- pending -->"),
            ("## Evidence", "## Notes"), ("Source: src/checkout.py", "Source: "),
            ("Tests: tests/test_checkout.py", ""), ("## Behavior", "## Notes"),
        ):
            with self.subTest(old=old, new=new):
                self.refused(markdown=CONTRACT.replace(old, new))

    def test_missing_ambiguous_or_hidden_index(self):
        self.folder /= "payments"
        nested = self.write(self.folder / "index.md", CONTRACT_INDEX)
        self.refused()
        nested.unlink()
        self.index.unlink()
        self.refused()
        for content in ("# Contracts\n", CONTRACT_INDEX + "\n## Adding a contract\n",
                        "# Contracts\n\n<!--\n## Adding a contract\n-->\n"):
            with self.subTest(content=content):
                self.index.write_bytes(content.encode())
                self.refused()

    def test_legacy_slug_and_other_collection_ownership_conflict(self):
        for relative in ("docs/specs/checkout-api.md", CONTRACTS + "/checkout-api.md",
                         "docs/specs/12345-contract checkout-api.md",
                         CONTRACTS + "/payments/12345-contract checkout-api.md"):
            with self.subTest(relative=relative):
                existing = self.write(relative, CONTRACT)
                self.refused()
                existing.unlink()

    def test_decline_placeholder_evidence_and_ambiguous_identity(self):
        self.refused(markdown=CONTRACT.replace("src/checkout.py", "TBD"))
        preview = self.check_preview()
        self.write(preview["path"], CONTRACT)
        self.write(f"docs/specs/{preview['id']} other.md", CONTRACT)
        self.refused()

    def test_legacy_link_claim_without_page_and_duplicate_link(self):
        marker = "## Adding a contract"
        for target in ("checkout-api.md", "https://example.org/contracts/checkout-api.md",
                       "payments/12345-contract%20checkout-api.md"):
            with self.subTest(target=target):
                entry = f"- [Existing contract]({target})\n\n"
                self.index.write_bytes(CONTRACT_INDEX.replace(marker, entry + marker).encode())
                self.refused()
        self.index.write_bytes(CONTRACT_INDEX.encode())
        result = self.publish(mode="create")
        with self.index.open("ab") as stream:
            stream.write(f"\n- [Second link]({result['link']})\n".encode())
        self.refused()

    def test_forbidden_or_missing_collection(self):
        for folder in ("docs/specs/changes", "docs/specs/changes/checkout", "docs/other",
                       "docs/architecture/contracts-copy"):
            self.write(folder + "/index.md", CONTRACT_INDEX)
        for collection in (
            "docs/specs/changes", "docs/specs/changes/checkout", "docs/other",
            "docs/architecture/contracts-copy", str(self.folder), CONTRACTS + "/../contracts",
            CONTRACTS + "/missing", CONTRACTS + "\\private-marker",
        ):
            with self.subTest(collection=collection):
                self.refused(collection=collection)
        self.assertFalse((self.folder / "missing").exists())

    def test_redirected_collection_and_index(self):
        other = self.root / "docs/other"
        other.mkdir()
        alias = self.folder / "redirect"
        try:
            alias.symlink_to(other, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.refused(collection=CONTRACTS + "/redirect")
        alias.unlink()
        self.index.unlink()
        self.index.symlink_to(self.write(other / "index.md", CONTRACT_INDEX))
        self.refused()

    def test_techdocs_excluded_index_or_page_blocks_preview_and_creation(self):
        for pattern in ("/architecture/contracts/index.md", "/architecture/contracts/*-contract checkout-api.md"):
            with self.subTest(pattern=pattern):
                self.write("mkdocs.yml", f"docs_dir: docs\nexclude_docs: |\n  {pattern}\n")
                self.refused(mode="dry_run")
                self.refused()


if __name__ == "__main__":
    unittest.main()
