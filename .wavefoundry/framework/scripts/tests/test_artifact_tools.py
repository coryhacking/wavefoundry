"""Architecture publication through the registered FastMCP surface."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import unquote

from declaration_support import base_declaration
from server_tools_support import _make_repo, load_server


ADR = """# <id>-adr — Checkout service

Owner: Engineering
Status: proposed
Last verified: 2026-12-22

## Context

Clients repeat checkout requests after timeouts.

## Decision

Deduplicate each request by its checkout key.

## Consequences

The service keeps a durable record of completed requests.

## Alternatives Considered

Client-side retries alone can charge a customer twice.
"""
DECISIONS = "docs/architecture/decisions/README.md"
TABLE = """# Architecture Decision Records

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [12345-adr](12345-adr%20delivery.md) | Delivery | accepted |
"""
CONTRACT = """# Checkout API

Owner: Engineering
Status: active
Last verified: 2026-12-22

## Behavior

Repeating a checkout key returns the original order.

## Evidence

Source: src/checkout.py
Tests: tests/test_checkout.py
"""
CONTRACTS = "docs/architecture/contracts/index.md"
INDEX = """# Behavior contracts

- [Legacy API](https://example.org/legacy.md)

## Adding a contract
"""


class ArtifactToolTests(unittest.TestCase):
    def setUp(self):
        from mcp.server.fastmcp import FastMCP
        self.server = load_server()
        import artifact_publication

        self.publisher = artifact_publication
        self.enterContext(base_declaration())
        self.root = _make_repo(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve(),
                               {DECISIONS: TABLE, CONTRACTS: INDEX})
        self.handler = self.server.build_handler(self.root)
        self.addCleanup(self.handler.close)
        self.surface = FastMCP("architecture")
        self.server.register_mcp_surface(self.surface, lambda: self.handler)
        self.refresh = self.enterContext(patch.object(self.server, "_trigger_background_index_refresh_for_paths"))
        self.lint = self.enterContext(patch.object(self.server, "_run_post_write_lint", return_value={"clean": True}))

    def call(self, kind="adr", slug="checkout", markdown=ADR, **options):
        return asyncio.run(self.surface._tool_manager.call_tool(
            f"wf_new_{kind}", dict(slug=slug, markdown=markdown, **options)))

    def assert_refused(self, result, code):
        self.assertEqual(result["status"], "error", result)
        self.assertTrue(result["isError"])
        self.assertIn(code, [item["code"] for item in result["diagnostics"]], result)

    def assert_target(self, result, kind, index, slug="checkout"):
        data = result["data"]
        self.assertRegex(data["id"], rf"^[a-z0-9]+-{kind}$")
        self.assertEqual(data["index_path"], index)
        self.assertEqual(Path(data["path"]).name, f"{data['id']} {slug}.md")
        self.assertEqual(Path(index).parent / unquote(data["link"]), Path(data["path"]))
        self.assertIn("%20", data["link"])
        self.assertNotIn("spec_id", data)
        self.assertNotIn("change_id", data)
        return data

    def test_adr_preview_and_create(self):
        for _ in range(2):
            preview = self.call()
            self.assertEqual(preview["status"], "dry_run", preview)
            data = self.assert_target(preview, "adr", DECISIONS)
            self.assertEqual(data["mode"], "dry_run")
            self.assertFalse(data["created"] or data["index_updated"] or data["partial"])
            self.assertFalse((self.root / data["path"]).exists())
            self.assertEqual((self.root / DECISIONS).read_text(), TABLE)
        self.refresh.assert_not_called()
        self.lint.assert_not_called()
        result = self.call(mode="create")
        self.assertEqual(result["status"], "ok", result)
        data = self.assert_target(result, "adr", DECISIONS)
        self.assertEqual(data["mode"], "create")
        self.assertTrue(data["created"] and data["index_updated"])
        self.assertFalse(data["partial"])
        self.assertEqual((self.root / data["path"]).read_bytes(),
                         ADR.replace("<id>-adr", data["id"]).encode())
        row = f"| [{data['id']}]({data['link']}) | Checkout service | proposed |"
        self.assertEqual((self.root / DECISIONS).read_text(), TABLE + row + "\n")
        self.refresh.assert_called_once_with(self.root, [data["path"], DECISIONS])
        self.assertTrue(data["lint"]["clean"])

    def test_contract_preview_and_create(self):
        for _ in range(2):
            preview = self.call("contract", markdown=CONTRACT)
            self.assertEqual(preview["status"], "dry_run", preview)
            data = self.assert_target(preview, "contract", CONTRACTS)
            self.assertFalse(data["created"] or data["index_updated"] or data["partial"])
            self.assertFalse((self.root / data["path"]).exists())
            self.assertEqual((self.root / CONTRACTS).read_text(), INDEX)
        self.refresh.assert_not_called()
        for slug, options, index in (
            ("checkout", {}, CONTRACTS),
            ("billing", {"collection": "docs/architecture/contracts/payments"}, CONTRACTS),
            ("shipping", {"collection": "docs/specs/delivery"}, "docs/specs/index.md"),
        ):
            with self.subTest(index=index, slug=slug):
                if options:
                    (self.root / options["collection"]).mkdir(parents=True)
                if not (self.root / index).exists():
                    (self.root / index).write_text(INDEX)
                result = self.call("contract", slug, CONTRACT, mode="create", **options)
                self.assertEqual(result["status"], "ok", result)
                data = self.assert_target(result, "contract", index, slug)
                self.assertTrue(data["created"] and data["index_updated"])
                self.assertFalse(data["partial"])
                page = Path(data["path"])
                self.assertEqual(page.parent, Path(options.get("collection", "docs/architecture/contracts")))
                self.assertEqual((self.root / page).read_bytes(), CONTRACT.encode())
                content = (self.root / index).read_text()
                self.assertIn("https://example.org/legacy.md", content)
                self.assertEqual(content.count(data["link"]), 1)
                entry = f"- [{data['id']} · Checkout API]({data['link']})"
                self.assertLess(content.index(entry), content.index("## Adding a contract"))

    def test_contract_refuses_unsafe_collections_and_missing_evidence(self):
        for collection in ("docs", "docs/specs/changes/sample", "docs/architecture/contracts/.."):
            with self.subTest(collection=collection):
                self.assert_refused(self.call("contract", markdown=CONTRACT, mode="create",
                                              collection=collection), "invalid_arguments")
        self.assert_refused(self.call("contract", markdown=CONTRACT.split("Tests:")[0],
                                      mode="create"), "invalid_arguments")
        self.assertEqual((self.root / CONTRACTS).read_text(), INDEX)
        self.refresh.assert_not_called()

    def test_invalid_arguments_do_not_publish(self):
        for options in ({"mode": "apply"}, {"slug": "../escape"}, {"markdown": ""},
                        {"markdown": ADR.replace("proposed", "unknown")},
                        {"markdown": ADR.replace("Checkout service", "Bad | title")}):
            with self.subTest(options=options):
                self.assert_refused(self.call(**{"mode": "create", **options}), "invalid_arguments")
        index = self.root / DECISIONS
        self.assertEqual(index.read_text(), TABLE)
        index.write_text(TABLE * 2)
        self.assert_refused(self.call(mode="create"), "invalid_arguments")
        self.assertEqual(list(index.parent.iterdir()), [index])
        self.refresh.assert_not_called()

    def test_interrupted_index_repair_replay_and_conflict(self):
        self.check_repair("adr", ADR, DECISIONS)
        self.check_repair("contract", CONTRACT, CONTRACTS)

    def check_repair(self, kind, draft, index):
        def create(markdown=draft):
            return self.call(kind, markdown=markdown, mode="create")

        before = (self.root / index).read_bytes()
        self.refresh.side_effect = OSError("private detail")
        with patch.object(self.publisher.contained_files, "write_contained_bytes",
                          side_effect=PermissionError("private detail")):
            failed = create()
        self.refresh.side_effect = None
        self.assert_refused(failed, "artifact_publication_partial")
        data = self.assert_target(failed, kind, index)
        self.assertTrue(data["partial"] and data["created"])
        self.assertFalse(data["index_updated"])
        self.assertIn("retry", data["error"].lower())
        self.assertNotIn("private detail", json.dumps(failed))
        page = self.root / data["path"]
        original = page.read_bytes()
        self.assertEqual((self.root / index).read_bytes(), before)
        self.refresh.assert_called_once_with(self.root, [data["path"]])
        self.refresh.reset_mock()
        repaired = create()
        self.assertEqual(repaired["status"], "ok", repaired)
        fixed = repaired["data"]
        self.assertEqual(fixed["id"], data["id"])
        self.assertTrue(fixed["index_updated"])
        self.assertFalse(fixed["created"] or fixed["partial"])
        self.refresh.assert_called_once_with(self.root, [index])
        self.refresh.reset_mock()
        linked = (self.root / index).read_bytes()
        self.assertEqual(linked.count(data["link"].encode()), 1)
        replay = create()
        self.assertEqual(replay["status"], "ok", replay)
        self.assertEqual(replay["data"]["id"], data["id"])
        self.assertFalse(replay["data"]["created"] or replay["data"]["index_updated"])
        self.assert_refused(create(draft.replace("Checkout", "Changed")), "invalid_arguments")
        self.assert_refused(create(draft.replace("checkout key", "different key")), "invalid_arguments")
        self.assertEqual((self.root / index).read_bytes(), linked)
        self.assertEqual(page.read_bytes(), original)
        self.refresh.assert_not_called()

    def test_write_tier_and_upgrade_refusal(self):
        import mcp_tool_roster as roster

        checkpoint = self.root / self.server.publication_control.UPGRADE_CHECKPOINT_REL
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        checkpoint.write_text("{}")
        for kind, draft in (("adr", ADR), ("contract", CONTRACT)):
            name = f"wf_new_{kind}"
            self.assertEqual(roster.all_tool_tiers()[name], roster.TIER_WRITE)
            self.assertNotIn(name, roster.LOW_RISK_WRITE_TOOLS)
            self.assertNotIn(roster.MCP_RULE_PREFIX + name, roster.allow_rules())
            self.assertNotIn(name, self.server.mcp_tool_extensions.SPEC_TOOL_NAMES.values())
            self.assertFalse(self.surface._tool_manager._tools[name].annotations.readOnlyHint)
            self.assertIn(name, self.server._help_catalog()["core_tools"])
            with patch.object(self.publisher, "publish") as publish:
                for mode in ("dry_run", "create"):
                    self.assert_refused(self.call(kind, markdown=draft, mode=mode), "upgrade_in_progress")
                publish.assert_not_called()

    def architecture_snapshot(self):
        return {p: p.read_bytes() for p in (self.root / "docs/architecture").rglob("*.md")}

    def test_noncanonical_manual_link_refuses_retry(self):
        for kind, draft, index in (("adr", ADR, DECISIONS), ("contract", CONTRACT, CONTRACTS)):
            result = self.call(kind, markdown=draft, mode="create")
            self.assertEqual(result["status"], "ok", result)
            href = result["data"]["link"]
            path = self.root / index
            canonical = path.read_text()
            for alternate in (f"[Existing](<{href}>)", f"[Existing][old]\n\n[old]: {href}",
                              f"[Existing](<{unquote(href)}>)"):
                with self.subTest(kind=kind, alternate=alternate):
                    path.write_text((TABLE if kind == "adr" else INDEX) + "\n" + alternate + "\n")
                    before = self.architecture_snapshot()
                    self.assert_refused(self.call(kind, markdown=draft, mode="create"), "invalid_arguments")
                    self.assertEqual(before, self.architecture_snapshot())
            path.write_text(canonical)

    def test_scaffolding_is_not_evidence_or_a_decision(self):
        before = self.architecture_snapshot()
        behavior = "Repeating a checkout key returns the original order."
        for kind, draft in (
            ("adr", ADR.replace("Deduplicate each request by its checkout key.", "- TODO")),
            ("adr", ADR.replace("Deduplicate each request by its checkout key.", "1. TODO\n2. …")),
            ("adr", ADR.replace("Deduplicate each request by its checkout key.", "- 1. TODO")),
            ("contract", CONTRACT.replace(behavior, "* TBD")),
            ("contract", CONTRACT.replace(behavior, "1.")),
            ("contract", CONTRACT.replace(behavior, "1. …")),
            ("contract", CONTRACT.replace(behavior, "> - 1. …")),
            ("contract", CONTRACT.replace(behavior, """Use tables for: constants/limits, configuration keys, attribute keys, allowed values.
Use numbered lists for: ordered resolution chains, precedence rules.
Use code blocks for: signatures, patterns, format strings.
Use plain prose for: semantics, security guarantees, threat mitigations.""")),
            ("contract", CONTRACT.replace("src/checkout.py", "...")),
            ("contract", CONTRACT.replace("src/checkout.py", "<implementation path and entry point>")),
            ("contract", CONTRACT.replace("tests/test_checkout.py", "<test path and assertions>")),
        ):
            with self.subTest(kind=kind, draft=draft):
                self.assert_refused(self.call(kind, markdown=draft, mode="create"), "invalid_arguments")
                self.assertEqual(before, self.architecture_snapshot())

    def test_index_entry_cannot_be_inserted_inside_a_comment(self):
        for kind, draft, index in (("adr", ADR, DECISIONS), ("contract", CONTRACT, CONTRACTS)):
            with self.subTest(kind=kind):
                path = self.root / index
                original = path.read_text()
                marker = "accepted |" if kind == "adr" else "legacy.md)"
                path.write_text(original.replace(marker, marker + " <!-- note\ncontinued -->"))
                before = self.architecture_snapshot()
                self.assert_refused(self.call(kind, markdown=draft, mode="create"), "invalid_arguments")
                self.assertEqual(before, self.architecture_snapshot())
                path.write_text(original.replace(marker, marker + " <!-- note -->"))
                first = self.call(kind, markdown=draft, mode="create")
                self.assertEqual(first["status"], "ok", first)
                retry = self.call(kind, markdown=draft, mode="create")
                self.assertEqual(retry["status"], "ok", retry)
                self.assertFalse(retry["data"]["index_updated"])
                self.assertEqual(path.read_text().count(first["data"]["link"]), 1)

    def test_utf8_signature_does_not_hide_exclusions(self):
        (self.root / "mkdocs.yml").write_bytes(b"\xef\xbb\xbfexclude_docs: |\n  /architecture/**\n")
        before = self.architecture_snapshot()
        for kind, draft in (("adr", ADR), ("contract", CONTRACT)):
            with self.subTest(kind=kind):
                self.assert_refused(self.call(kind, markdown=draft, mode="create"), "invalid_arguments")
                self.assertEqual(before, self.architecture_snapshot())

    def test_scalar_exclusion_with_yaml_comment(self):
        before = self.architecture_snapshot()
        for kind, draft in (("adr", ADR), ("contract", CONTRACT)):
            for comment in ("  # private", ""):
                with self.subTest(kind=kind, comment=comment):
                    (self.root / "mkdocs.yml").write_text("exclude_docs: /architecture/*/*checkout.md" + comment + "\n")
                    self.assert_refused(self.call(kind, markdown=draft, mode="create"), "invalid_arguments")
                    self.assertEqual(before, self.architecture_snapshot())

    def test_redirected_contract_name_is_already_claimed(self):
        target = self.root / "original.md"
        target.write_text("Existing contract")
        for name in ("checkout.md", "123ab-contract checkout.md"):
            with self.subTest(name=name):
                link = (self.root / CONTRACTS).with_name(name)
                try:
                    link.symlink_to(target)
                except OSError as exc:
                    self.skipTest(str(exc))
                before = self.architecture_snapshot()
                self.assert_refused(self.call("contract", markdown=CONTRACT, mode="create"), "invalid_arguments")
                self.assertTrue(link.is_symlink())
                self.assertEqual(before, self.architecture_snapshot())
                link.unlink()

    def test_upgrade_started_after_dispatch_blocks_create(self):
        control = self.server.publication_control
        checkpoint = self.root / control.UPGRADE_CHECKPOINT_REL
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        acquire = self.server.project_state_publication_lock

        def upgrade_before_lock(*args, **kwargs):
            checkpoint.write_text('{"current_phase":"update_index"}')
            return acquire(*args, **kwargs)

        before = self.architecture_snapshot()
        with patch.object(self.server, "project_state_publication_lock", upgrade_before_lock):
            for kind, draft in (("adr", ADR), ("contract", CONTRACT)):
                with self.subTest(kind=kind):
                    checkpoint.unlink(missing_ok=True)
                    result = self.call(kind, markdown=draft, mode="create")
                    self.assertTrue(checkpoint.exists())
                    self.assert_refused(result, "upgrade_in_progress")
                    self.assertEqual(before, self.architecture_snapshot())

    def test_concurrent_adr_creates(self):
        self.check_concurrent_creates("adr", ADR, DECISIONS)

    def test_concurrent_contract_creates(self):
        self.check_concurrent_creates("contract", CONTRACT, CONTRACTS)

    def check_concurrent_creates(self, kind, draft, index):
        entered, release = threading.Event(), threading.Event()
        publish = self.publisher.publish

        def paused(root, kind, slug, markdown, **options):
            if options["mode"] == "create" and slug == "first":
                entered.set()
                self.assertTrue(release.wait(15))
            return publish(root, kind, slug, markdown, **options)

        with ThreadPoolExecutor(max_workers=1) as pool, patch.object(self.publisher, "publish", paused):
            pending = pool.submit(self.call, kind, "first", draft, mode="create")
            try:
                self.assertTrue(entered.wait(15))
                self.assertEqual(self.call(kind, "second", draft)["status"], "dry_run")
                self.assert_refused(self.call(kind, "second", draft, mode="create"),
                                    "lifecycle_mutation_locked")
            finally:
                release.set()
            first = pending.result()
        second = self.call(kind, "second", draft, mode="create")
        content = (self.root / index).read_text()
        for result, slug in ((first, "first"), (second, "second")):
            self.assertEqual(result["status"], "ok", result)
            data = self.assert_target(result, kind, index, slug)
            self.assertTrue((self.root / data["path"]).is_file())
            self.assertEqual(content.count(data["link"]), 1)
        self.assertNotEqual(first["data"]["id"], second["data"]["id"])

    def test_filesystem_error_hides_local_paths(self):
        with patch.object(self.publisher, "publish", side_effect=OSError(str(self.root))):
            result = self.call(mode="create")
        self.assert_refused(result, "artifact_publication_failed")
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_failed_search_refresh_preserves_publication_result(self):
        self.refresh.side_effect = OSError("offline")
        result = self.call(mode="create")
        self.assertEqual(result["status"], "ok", result)
        self.assertTrue(result["data"]["index_updated"])
        self.assertIn("index_refresh_failed", [d["code"] for d in result["diagnostics"]])
        with patch.object(self.publisher.contained_files, "write_contained_bytes", side_effect=OSError):
            partial = self.call(slug="another", mode="create")
        self.assert_refused(partial, "artifact_publication_partial")
        self.assertTrue(partial["data"]["created"])
        self.assertFalse(partial["data"]["index_updated"])
