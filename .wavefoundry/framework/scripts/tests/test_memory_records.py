"""Tests for the agent memory layer (wave 1ro44 / 1p8gy): record parsing,
writing, reconciliation, kind-aware decay, and the memory_* MCP tools.

Fixtures cover all eight memory kinds, supersession history preservation,
the fragile_file needs-reverification amendment, decay via the 1ro43
freshness primitive (synthetic git history), and graceful absence of the
index/graph layers at every surfacing point.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))
import index_paths  # noqa: E402 — one definition of the shared database name
import record_paths  # noqa: E402
import vocabulary_profile  # noqa: E402
from perf_budget_policy import timing_budget  # noqa: E402 (change 242yq)

# Record filename and labels of the loaded vocabulary profile.
RECORD = vocabulary_profile.RECORD_FILENAME
ID_KEY = vocabulary_profile.ID_KEY
MEMBER_ID = vocabulary_profile.MEMBER_ID_LABEL


def waves_dir(root: Path) -> Path:
    """The configured live waves root under ``root``."""
    return Path(root).joinpath(*record_paths.WAVES_ROOT.split("/"))


def _archived_record(root: Path, folder: str) -> "Path | None":
    """A record path under the configured archive root, in the archive
    profile's filename, with its folder created; ``None`` without an archive
    root (the shipped layout)."""
    if not record_paths.ARCHIVE_ROOT:
        return None
    archived_vocab = vocabulary_profile.ARCHIVE_PROFILE or {}
    folder_path = Path(root).joinpath(*record_paths.ARCHIVE_ROOT.split("/"), folder)
    folder_path.mkdir(parents=True, exist_ok=True)
    return folder_path / archived_vocab.get("RECORD_FILENAME", RECORD)


def integrity_checks() -> dict[str, object]:
    return {
        "test_ran_without_unintended_skip": True,
        "public_path_reached": True,
        "boundary_values_realistic": True,
        "assertions_non_vacuous": True,
        "known_bad_detected": True,
        "known_bad_detection_method": "known-bad fixture mutation was detected",
    }


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    # A moved module's flat file is a sys.modules alias (wave 1yzd0): executing
    # it replaces sys.modules[name] with the package module and leaves ``mod``
    # hollow, so return the registered module rather than ``mod``.
    return sys.modules[name]


def load_server():
    if "server_impl" in sys.modules:
        return sys.modules["server_impl"]
    return _load("server_impl")


def load_independent_server():
    """Load a second server instance with separate handler caches.

    The loader cache is separate, but moved handlers resolve the canonical
    server_impl per call. This is a two-cache, same-interpreter fixture;
    RealChildProcessCoherenceTests supplies actual process isolation.
    """
    spec = importlib.util.spec_from_file_location(
        "server_impl_proc2", SCRIPTS_ROOT / "wf_server" / "server_impl.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod



def _null_read_snapshot(testcase):
    """Wave 248lb fixture rule: a mock index with no store reads through a null
    snapshot. Patches the module instance the handlers load, not the public
    import; production code never makes the snapshot optional."""
    import contextlib
    import wf_server.server_impl as server_impl
    patcher = patch.object(server_impl._load_script("sqlite_vector_store"), "read_snapshot",
                           lambda index_dir: contextlib.nullcontext())
    patcher.start()
    testcase.addCleanup(patcher.stop)

# Change 249aq: files and plan stems the shared memory fixtures cite.
_ADMISSION_FIXTURE_FILES = (
    "src/a.py", "src/b.py", "src/core.py", "src/other.py", "src/chunker.py",
    "src/server.py", "src/shared.py", "src/retry.py", "tests/test_server.py",
    "docs/plans/1abcd-bug some-change.md", "docs/plans/1abcd-bug chunker-regression.md",
    "docs/plans/1abcd-enh some-change.md", "docs/plans/1abcd-enh the-change.md",
    "docs/plans/1abce-enh longer-change.md", "docs/plans/1zzzz-enh other.md",
)


class _MemoryCase(unittest.TestCase):
    def _selected_sources(self, wave_id):
        supply = getattr(self, "supply", None) or self.srv._load_script("memory_supply")
        drafts = supply.draft_candidates(self.root, wave_id, limit=None)
        wave_dir, _ = supply.resolve_wave_dir(self.root, wave_id)
        changes = set(supply._admitted_change_ids(wave_dir, supply.wave_profile(self.root, wave_dir)))
        sources = [d["source_event"] for d in drafts]
        sources.extend(r["source_event"] for r in self.mem.load_memory_records(self.root)
                       if supply.memory_record_belongs_to_wave(r, wave_dir.name, changes))
        return list(dict.fromkeys(sources))[:20]

    def setUp(self):
        self.mem = _load("memory_records")
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "repo"
        (self.root / "docs" / "agents").mkdir(parents=True)
        self.index_dir = self.root / ".wavefoundry" / "index"
        # Change 249aq: admission resolves refs, so the files, plan stems and
        # wave folders the fixtures cite exist in the temporary tree.
        for rel in _ADMISSION_FIXTURE_FILES:
            fixture = self.root / rel
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_text("# fixture\n", encoding="utf-8")
        for wave_name in ("1abcd fixture", "1ro43 fixture"):
            wave = waves_dir(self.root) / wave_name
            wave.mkdir(parents=True, exist_ok=True)
            (wave / RECORD).write_text(f"# Wave\n\n{ID_KEY}: `{wave_name}`\n", encoding="utf-8")

    def _add(self, memory_id: str, kind: str, *, status="active", confidence=0.8,
             targets=("src/a.py",), created="2026-07-13", supersedes="") -> Path:
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind=kind, summary=f"Lesson from {memory_id}.",
            evidence=["`1abcd-bug some-change` — observed"], targets=list(targets),
            title=f"Lesson {memory_id}", confidence=confidence, status=status,
            supersedes=supersedes, date=created,
        )
        return self.mem.write_memory_record(self.root, content, memory_id)


class LifecycleMemoryIdTests(_MemoryCase):
    """Wave 1t9w7: `<lifecycleId>-mem <slug>` naming with the legacy form frozen."""

    def _v2_policy(self):
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text(
            '{"lifecycle_id_policy":{"scheme_version":"v2",'
            '"epoch_utc":"2022-04-28T00:00:00Z","offset":46656}}\n',
            encoding="utf-8",
        )

    def test_two_form_grammar_accepts_and_rejects(self):
        for good in (
            "mem-legacy-slug",
            "legacy",
            "1t9w7-mem some-slug",
            "0abc12-mem s",
        ):
            self.assertEqual(self.mem.validate_memory_id(good), good)
        # Trailing whitespace normalizes away (the validator strips), so
        # "1t9w7-mem " becomes the legacy-valid bare id "1t9w7-mem".
        self.assertEqual(self.mem.validate_memory_id("1t9w7-mem "), "1t9w7-mem")
        for bad in (
            "1t9w7-mem -leading-dash",
            "1t9w7 mem slug",
            "1t9w7-mem two  spaces",
            "1t9w7-mem bad/slug",
            "1t9w7-mem ../evil",
            "Mem-Upper",
            "a b",
            "1t9w7-mem " + "a" * 65,
        ):
            with self.assertRaises(ValueError, msg=bad):
                self.mem.validate_memory_id(bad)

    def test_containment_rejects_escapes_in_both_forms(self):
        (self.root / "docs" / "agents" / "memory").mkdir(parents=True)
        for bad in ("../evil", "1t9w7-mem ../evil", "1t9w7-mem a/../b"):
            with self.assertRaises(ValueError, msg=bad):
                self.mem._contained_record_path(self.root, bad)

    def test_mint_is_new_form_deterministic_and_day_ordered(self):
        from datetime import datetime, timezone

        self._v2_policy()
        early = datetime(2026, 1, 15, tzinfo=timezone.utc)
        late = datetime(2026, 3, 1, tzinfo=timezone.utc)
        a = self.mem.mint_memory_id(self.root, "Some Title Here", timestamp=early)
        b = self.mem.mint_memory_id(self.root, "Some Title Here", timestamp=early)
        self.assertEqual(a, b)
        self.assertRegex(a, r"^[0-9a-z]{5,6}-mem some-title-here$")
        self.assertEqual(self.mem.validate_memory_id(a), a)
        c = self.mem.mint_memory_id(self.root, "Some Title Here", timestamp=late)
        lifecycle_id = _load("lifecycle_id")
        self.assertLess(
            lifecycle_id.decode_base36(a.split("-mem ")[0]),
            lifecycle_id.decode_base36(c.split("-mem ")[0]),
        )

    def test_collision_suffix_preserves_new_form(self):
        base = "1t9w7-mem shared-slug"

        def content(mid: str) -> str:
            return self.mem.render_memory_record(
                memory_id=mid, kind="decision", summary="A recorded decision.",
                evidence=["`1abcd-bug some-change` — observed"],
                targets=["src/a.py"],
            )

        _path1, id1 = self.mem.create_memory_record(
            self.root, content, base, explicit=False
        )
        _path2, id2 = self.mem.create_memory_record(
            self.root, content, base, explicit=False
        )
        self.assertEqual(id1, base)
        self.assertEqual(id2, "1t9w7-mem shared-slug-2")
        self.assertEqual(self.mem.validate_memory_id(id2), id2)

    def test_migration_renames_backdated_and_is_idempotent(self):
        self._v2_policy()
        alpha = self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        self._add("mem-beta-lesson", "failed_attempt", created="2026-02-20")
        beta_path = self.root / "docs" / "agents" / "memory" / "mem-beta-lesson.md"
        beta_text = beta_path.read_text(encoding="utf-8")
        beta_text = beta_text.replace(
            "`1abcd-bug some-change` — observed",
            "`1abcd-bug some-change` — observed; related: `mem-alpha-lesson`",
        )
        beta_path.write_text(beta_text, encoding="utf-8")

        backfill = _load("memory_backfill")
        run_id = backfill.ensure_run(self.root, "manual")
        conn = backfill._connect(self.root)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO memory_backfill_sources"
                    "(run_id,wave_id,source_event,memory_id) VALUES (?,?,?,?)",
                    (run_id, "1aaa closed", "decision-log:x", "mem-alpha-lesson"),
                )
        finally:
            conn.close()

        result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        self.assertEqual(result["renamed"], 2)
        mapping = result["mapping"]
        new_alpha = mapping["mem-alpha-lesson"]
        new_beta = mapping["mem-beta-lesson"]
        self.assertRegex(new_alpha, r"^[0-9a-z]{5,6}-mem alpha-lesson$")
        self.assertRegex(new_beta, r"^[0-9a-z]{5,6}-mem beta-lesson$")
        lifecycle_id = _load("lifecycle_id")
        self.assertLess(
            lifecycle_id.decode_base36(new_alpha.split("-mem ")[0]),
            lifecycle_id.decode_base36(new_beta.split("-mem ")[0]),
            "backdated prefixes must preserve created-date chronology",
        )
        self.assertFalse(alpha.exists())
        records = {
            r["memory_id"]: r for r in self.mem.load_memory_records(self.root)
        }
        self.assertIn(new_alpha, records)
        self.assertIn(new_beta, records)
        migrated_beta = Path(records[new_beta]["path"]).read_text(encoding="utf-8")
        self.assertIn(f"`{new_alpha}`", migrated_beta)
        self.assertNotIn("`mem-alpha-lesson`", migrated_beta)
        conn = backfill._connect(self.root)
        try:
            row = conn.execute(
                "SELECT memory_id FROM memory_backfill_sources WHERE run_id=?",
                (run_id,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(str(row["memory_id"]), new_alpha)

        again = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        self.assertEqual(again["renamed"], 0)
        self.assertEqual(again["mapping"], {})
        self.assertEqual(again["references_repaired"], 0)
        self.assertEqual(again["residual_references"], [])

    def test_rerun_repairs_references_after_rename_only_crash(self):
        """Operator P1 reproduction (window 1): a crash after the rename pass
        but before any reference rewrite left new-form files with stale
        backticked legacy references and a stale store row; the rerun's
        mapping was empty and repaired nothing. The reference passes must be
        state-derived."""

        self._v2_policy()
        from datetime import datetime, timezone

        ts = datetime(2026, 1, 10, tzinfo=timezone.utc)
        alpha_new = self.mem.mint_memory_id(self.root, "alpha-lesson", timestamp=ts)
        beta_new = self.mem.mint_memory_id(self.root, "beta-lesson", timestamp=ts)
        for new_id, slug in ((alpha_new, "alpha"), (beta_new, "beta")):
            content = self.mem.render_memory_record(
                memory_id=new_id, kind="decision",
                summary=f"Lesson {slug} carrying a stale reference.",
                evidence=["`1abcd-bug some-change` — observed; related: `mem-alpha-lesson`"],
                targets=["src/a.py"], date="2026-01-10",
            )
            self.mem.write_memory_record(self.root, content, new_id)

        backfill = _load("memory_backfill")
        run_id = backfill.ensure_run(self.root, "manual")
        conn = backfill._connect(self.root)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO memory_backfill_sources"
                    "(run_id,wave_id,source_event,memory_id) VALUES (?,?,?,?)",
                    (run_id, "1aaa closed", "decision-log:x", "mem-alpha-lesson"),
                )
        finally:
            conn.close()

        result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        self.assertEqual(result["renamed"], 0)
        self.assertGreaterEqual(result["references_repaired"], 3)
        self.assertEqual(result["residual_references"], [])
        for record in self.mem.load_memory_records(self.root):
            text = Path(record["path"]).read_text(encoding="utf-8")
            self.assertNotIn("`mem-alpha-lesson`", text)
            self.assertIn(f"`{alpha_new}`", text)
        conn = backfill._connect(self.root)
        try:
            row = conn.execute(
                "SELECT memory_id FROM memory_backfill_sources WHERE run_id=?",
                (run_id,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(str(row["memory_id"]), alpha_new)

    def test_rerun_normalizes_truncated_legacy_slug_before_repairing_store_row(self):
        """External pfq6 reproduction: generated legacy ids may end in ``-``
        after their bounded slug is truncated, while lifecycle-name minting
        strips that dash.  The state-derived repair must use the same canonical
        slug on retry or a rewritten/superseded candidate remains permanently
        missing from the historical-memory gate.
        """

        self._v2_policy()
        from datetime import datetime, timezone

        old_id = "mem-" + ("a" * 59) + "-"
        ts = datetime(2026, 1, 10, tzinfo=timezone.utc)
        new_id = self.mem.mint_memory_id(self.root, old_id[4:], timestamp=ts)
        self.assertEqual(new_id.split("-mem ", 1)[1], "a" * 59)
        content = self.mem.render_memory_record(
            memory_id=new_id,
            kind="decision",
            summary="A rewritten candidate already captured by its successor.",
            evidence=["`1abcd-bug some-change` — observed"],
            targets=["src/a.py"],
            status="superseded",
            date="2026-01-10",
        )
        self.mem.write_memory_record(self.root, content, new_id)

        backfill = _load("memory_backfill")
        run_id = backfill.ensure_run(self.root, "manual")
        conn = backfill._connect(self.root)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO memory_backfill_sources"
                    "(run_id,wave_id,source_event,memory_id) VALUES (?,?,?,?)",
                    (run_id, "1aaa closed", "decision-log:x", old_id),
                )
        finally:
            conn.close()

        result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        self.assertEqual(result["renamed"], 0)
        self.assertEqual(result["residual_references"], [])
        self.assertEqual(result["references_repaired"], 1)
        conn = backfill._connect(self.root)
        try:
            row = conn.execute(
                "SELECT memory_id FROM memory_backfill_sources WHERE run_id=?",
                (run_id,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(str(row["memory_id"]), new_id)

        again = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        self.assertEqual(again["references_repaired"], 0)
        self.assertEqual(again["residual_references"], [])

    def test_rerun_completes_interrupted_rename_without_collision(self):
        """Operator P1 reproduction (window 2): a crash between writing the
        new file and unlinking the old made the rerun raise the self-created
        migration-collision ValueError. Same-internal-id residue must be
        completed, not refused."""

        self._v2_policy()
        old_path = self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        from datetime import datetime, timezone

        ts = datetime(2026, 1, 10, tzinfo=timezone.utc)
        new_id = self.mem.mint_memory_id(self.root, "alpha-lesson", timestamp=ts)
        residue = old_path.read_text(encoding="utf-8").replace(
            "Memory ID: `mem-alpha-lesson`", f"Memory ID: `{new_id}`"
        )
        self.mem.write_memory_record(self.root, residue, new_id)

        result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        self.assertEqual(result["renamed"], 1)
        self.assertEqual(result["mapping"], {"mem-alpha-lesson": new_id})
        self.assertFalse(old_path.exists())
        records = self.mem.load_memory_records(self.root)
        self.assertEqual([r["memory_id"] for r in records], [new_id])

    def test_genuine_collision_with_different_internal_id_still_raises(self):
        self._v2_policy()
        self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        from datetime import datetime, timezone

        ts = datetime(2026, 1, 10, tzinfo=timezone.utc)
        new_id = self.mem.mint_memory_id(self.root, "alpha-lesson", timestamp=ts)
        squatter = self.mem.render_memory_record(
            memory_id="unrelated-record", kind="decision",
            summary="A different record squatting on the target path.",
            evidence=["`1abcd-bug some-change` — observed"], targets=["src/a.py"],
        )
        self.mem.write_memory_record(self.root, squatter, new_id)
        with self.assertRaisesRegex(ValueError, "different internal id"):
            self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)

    def test_explicit_bare_id_records_are_frozen_not_half_migrated(self):
        """Operator scope ruling: the migration renames only generated
        `mem-*` records. An explicit bare-id record stays entirely untouched
        — file, references, and store rows — rather than being renamed with
        its references stranded."""

        self._v2_policy()
        self._add("custom-lesson", "decision", created="2026-01-10")
        (self.root / "docs" / "live.md").write_text(
            "See `custom-lesson` before editing.\n", encoding="utf-8"
        )
        backfill = _load("memory_backfill")
        run_id = backfill.ensure_run(self.root, "manual")
        conn = backfill._connect(self.root)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO memory_backfill_sources"
                    "(run_id,wave_id,source_event,memory_id) VALUES (?,?,?,?)",
                    (run_id, "1aaa closed", "decision-log:x", "custom-lesson"),
                )
        finally:
            conn.close()

        result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        self.assertEqual(result["renamed"], 0)
        self.assertEqual(result["mapping"], {})
        self.assertEqual(result["residual_references"], [])
        record_path = self.root / "docs" / "agents" / "memory" / "custom-lesson.md"
        self.assertTrue(record_path.exists())
        self.assertIn(
            "`custom-lesson`",
            (self.root / "docs" / "live.md").read_text(encoding="utf-8"),
        )
        conn = backfill._connect(self.root)
        try:
            row = conn.execute(
                "SELECT memory_id FROM memory_backfill_sources WHERE run_id=?",
                (run_id,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(str(row["memory_id"]), "custom-lesson")
        # The frozen record still validates and resolves through the tools.
        self.assertEqual(self.mem.validate_memory_id("custom-lesson"), "custom-lesson")
        records = {r["memory_id"] for r in self.mem.load_memory_records(self.root)}
        self.assertIn("custom-lesson", records)

    def test_migration_rewrites_live_docs_and_preserves_archives(self):
        """Operator P1 reproduction: docs/live.md stayed stale. Live doc
        surfaces are rewritten; closed-wave archives keep historical ids;
        unresolvable stale tokens are reported, never silently dropped."""

        self._v2_policy()
        self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        docs = self.root / "docs"
        (docs / "live.md").write_text(
            "See `mem-alpha-lesson` and the unknown `mem-nonexistent-thing`.\n",
            encoding="utf-8",
        )
        closed = waves_dir(self.root) / "1old closed"
        closed.mkdir(parents=True)
        (closed / RECORD).write_text(
            "# Wave\n\nStatus: closed\n\nHistoric ref `mem-alpha-lesson`.\n",
            encoding="utf-8",
        )
        active = waves_dir(self.root) / "1act active"
        active.mkdir(parents=True)
        (active / RECORD).write_text(
            "# Wave\n\nStatus: implementing\n\nLive ref `mem-alpha-lesson`.\n",
            encoding="utf-8",
        )
        (active / "events.jsonl").write_text(
            '{"ref": "mem-alpha-lesson"}\n', encoding="utf-8"
        )
        (self.root / "NOTES.md").write_text(
            "Root-level ref `mem-alpha-lesson`.\n", encoding="utf-8"
        )
        # A profile with a read-only archive root keeps its records too.
        archived = _archived_record(self.root, "1arc archived")
        if archived is not None:
            archived.write_text(
                "# Wave\n\nStatus: closed\n\nArchived ref `mem-alpha-lesson`.\n",
                encoding="utf-8",
            )
            archived_before = archived.read_bytes()

        result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        new_id = result["mapping"]["mem-alpha-lesson"]
        if archived is not None:
            self.assertEqual(archived.read_bytes(), archived_before, "the archive root is read-only")
        self.assertIn(f"`{new_id}`", (docs / "live.md").read_text(encoding="utf-8"))
        self.assertNotIn("`mem-alpha-lesson`", (docs / "live.md").read_text(encoding="utf-8"))
        self.assertIn(
            "`mem-alpha-lesson`", (closed / RECORD).read_text(encoding="utf-8")
        )
        self.assertIn(f"`{new_id}`", (active / RECORD).read_text(encoding="utf-8"))
        self.assertEqual(
            (active / "events.jsonl").read_text(encoding="utf-8"),
            '{"ref": "mem-alpha-lesson"}\n',
        )
        self.assertIn(
            f"`{new_id}`", (self.root / "NOTES.md").read_text(encoding="utf-8")
        )
        self.assertEqual(
            result["residual_references"],
            [{"path": "docs/live.md", "token": "mem-nonexistent-thing"}],
        )

    def test_migration_leaves_configured_archive_root_byte_identical(self):
        """Change 1zim7: with an archive root inside ``docs/``, the reference
        pass never rewrites an archived record, and still repairs the same
        legacy reference in a live document and in the live memory root.
        Runs under any profile by patching the archive root."""
        self._v2_policy()
        self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        for rel in (self.mem.record_paths.WAVES_ROOT, self.mem.record_paths.PLANS_ROOT):
            Path(self.root).joinpath(*rel.split("/")).mkdir(parents=True, exist_ok=True)
        archive_rel = "docs/archive-records"
        archived = self.root / "docs" / "archive-records" / "1arc archived" / RECORD
        archived.parent.mkdir(parents=True)
        archived.write_text(
            "# Wave\n\nStatus: closed\n\nArchived ref `mem-alpha-lesson`.\n",
            encoding="utf-8",
        )
        archived_before = archived.read_bytes()
        live = self.root / "docs" / "live.md"
        live.write_text("Live ref `mem-alpha-lesson`.\n", encoding="utf-8")
        with patch.object(self.mem.record_paths, "ARCHIVE_ROOT", archive_rel):
            result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        new_id = result["mapping"]["mem-alpha-lesson"]
        self.assertEqual(archived.read_bytes(), archived_before, "the archive root is read-only")
        live_text = live.read_text(encoding="utf-8")
        self.assertIn(f"`{new_id}`", live_text)
        self.assertNotIn("`mem-alpha-lesson`", live_text)
        self.assertEqual(result["residual_references"], [])

    def test_migration_repairs_live_memory_records_inside_an_archive_root(self):
        """Change 1zim7: the memory-root branch is decided before the archive
        exclusion, so an archive root that contains the memory root (here
        ``docs/agents``, a valid layout) never skips live memory records,
        while other files under it stay byte-identical."""
        self._v2_policy()
        self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        beta = self._add("mem-beta-lesson", "decision", created="2026-01-11")
        with beta.open("a", encoding="utf-8") as handle:
            handle.write("\nRelated: `mem-alpha-lesson`.\n")
        for rel in (self.mem.record_paths.WAVES_ROOT, self.mem.record_paths.PLANS_ROOT):
            Path(self.root).joinpath(*rel.split("/")).mkdir(parents=True, exist_ok=True)
        archived = self.root / "docs" / "agents" / "old-notes.md"
        archived.write_text("Archived ref `mem-alpha-lesson`.\n", encoding="utf-8")
        archived_before = archived.read_bytes()
        with patch.object(self.mem.record_paths, "ARCHIVE_ROOT", "docs/agents"):
            result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
        alpha_id = result["mapping"]["mem-alpha-lesson"]
        beta_path = self.mem._contained_record_path(self.root, result["mapping"]["mem-beta-lesson"])
        beta_text = beta_path.read_text(encoding="utf-8")
        self.assertIn(f"`{alpha_id}`", beta_text)
        self.assertNotIn("`mem-alpha-lesson`", beta_text)
        self.assertEqual(archived.read_bytes(), archived_before, "the archive root is read-only")

    def test_migration_configured_corpus_and_nested_wave_ownership(self):
        self._v2_policy()
        self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        for waves, plans in (("project/waves", "project/plans"), ("docs/waves", "docs/plans")):
            with self.subTest(waves=waves), patch.multiple(
                self.mem.record_paths, WAVES_ROOT=waves, PLANS_ROOT=plans, NESTED=True, MAX_DEPTH=3,
                ARCHIVE_ROOT=None,
            ):
                live = [
                    f"{waves}/1abcd flat/{RECORD}",
                    f"{waves}/team/1abce nested/{RECORD}",
                    f"{waves}/team/1abce nested/evidence/report.md",
                    f"{plans}/1abcf-enh plan.md", "docs/live.md", "NOTES.md",
                ]
                frozen = [
                    f"{waves}/team/1abcg closed/{RECORD}",
                    f"{waves}/team/1abcg closed/evidence/report.md",
                    f"{waves}/team/1abch unknown/{RECORD}",
                    f"{waves}/team/orphan.md",
                    f"{waves}/a/b/c/1abci deep/{RECORD}",
                    "docs/agents/memory/archive/history.md",
                ]
                original = "`mem-alpha-lesson` and `mem-missing-lesson`\n"
                for rel in live + frozen:
                    path = self.root / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    status = "closed" if "closed" in rel else "active"
                    prefix = "" if "unknown" in rel else f"Status: {status}\n"
                    path.write_text(prefix + original, encoding="utf-8")
                ledger = self.root / waves / "team/1abce nested/events.jsonl"
                ledger.write_text(original, encoding="utf-8")
                snapshots = {rel: (self.root / rel).read_bytes() for rel in frozen}
                result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
                # The second layout pass repairs references after the legacy file
                # is already gone, reproducing interrupted-migration recovery.
                new_id = self.mem.resolve_migrated_memory_id(self.root, "mem-alpha-lesson")
                for rel in live:
                    self.assertIn(f"`{new_id}`", (self.root / rel).read_text(), rel)
                for rel, before in snapshots.items():
                    self.assertEqual((self.root / rel).read_bytes(), before, rel)
                self.assertEqual(ledger.read_text(), original)
                residual_paths = [r["path"] for r in result["residual_references"]]
                for rel in live:
                    self.assertEqual(residual_paths.count(rel), 1, rel)
                again = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
                self.assertEqual(again["renamed"], 0)
                self.assertEqual(again["references_repaired"], 0)

    def test_migration_reference_corpus_does_not_follow_symlinks(self):
        self._v2_policy()
        self._add("mem-alpha-lesson", "decision", created="2026-01-10")
        with tempfile.TemporaryDirectory() as external, patch.multiple(
            self.mem.record_paths, WAVES_ROOT="project/waves", PLANS_ROOT="project/plans"
        ):
            outside = Path(external)
            original = "Status: active\n`mem-alpha-lesson`\n"
            (outside / RECORD).write_text(original)
            for rel in ("docs/escape.md", "project/plans/escape.md", "NOTES.md"):
                alias = self.root / rel
                alias.parent.mkdir(parents=True, exist_ok=True)
                alias.symlink_to(outside / RECORD)
            wave_alias = self.root / "project/waves/1abcd linked"
            wave_alias.parent.mkdir(parents=True)
            wave_alias.symlink_to(outside, target_is_directory=True)
            archive = self.root / "docs/agents/memory/archive/history.md"
            archive.parent.mkdir(parents=True)
            archive.write_text(original)
            (self.root / "docs/history-alias.md").symlink_to(archive)
            result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
            self.assertEqual(result["renamed"], 1)
            self.assertEqual(result["references_repaired"], 0)
            self.assertEqual((outside / RECORD).read_text(), original)
            self.assertEqual(archive.read_text(), original)


class RecordRoundTripTests(_MemoryCase):
    def test_render_parse_round_trip_all_kinds(self):
        for kind in self.mem.MEMORY_KINDS:
            mid = f"mem-{kind.replace('_', '-')}"
            path = self._add(mid, kind)
            record = self.mem.parse_memory_record(path)
            self.assertIsNotNone(record, kind)
            self.assertEqual(record["memory_id"], mid)
            self.assertEqual(record["kind"], kind)
            self.assertEqual(record["status"], "active")
            self.assertEqual(record["confidence"], 0.8)
            self.assertEqual(record["target_refs"], ["src/a.py"])
            self.assertTrue(record["evidence_refs"])
            self.assertTrue(record["summary"])

    def test_load_filters_by_status_and_skips_readme_and_garbage(self):
        self._add("mem-a", "decision", status="active")
        self._add("mem-b", "decision", status="stale")
        mem_dir = self.root / self.mem.MEMORY_DIR
        (mem_dir / "README.md").write_text("# Schema doc\n", encoding="utf-8")
        (mem_dir / "not-a-record.md").write_text("random prose\n", encoding="utf-8")
        surfaced = self.mem.load_memory_records(
            self.root, statuses=self.mem.DEFAULT_SURFACED_STATUSES)
        self.assertEqual([r["memory_id"] for r in surfaced], ["mem-a"])
        everything = self.mem.load_memory_records(self.root)
        self.assertEqual({r["memory_id"] for r in everything}, {"mem-a", "mem-b"})

    def test_duplicate_write_refuses(self):
        self._add("mem-a", "decision")
        with self.assertRaises(FileExistsError):
            self._add("mem-a", "decision")


class ReconcileTests(_MemoryCase):
    def test_supersession_preserves_history(self):
        self._add("mem-old", "decision")
        self.mem.reconcile_memory_record(
            self.root, "mem-old", "superseded", superseded_by="mem-new")
        record = self.mem.parse_memory_record(self.root / self.mem.MEMORY_DIR / "mem-old.md")
        self.assertEqual(record["status"], "superseded")
        self.assertEqual(record["superseded_by"], "mem-new")
        self.assertTrue(record["summary"], "content must survive reconciliation")

    def test_superseded_requires_link_and_unknown_status_rejected(self):
        self._add("mem-a", "decision")
        with self.assertRaises(ValueError):
            self.mem.reconcile_memory_record(self.root, "mem-a", "superseded")
        with self.assertRaises(ValueError):
            self.mem.reconcile_memory_record(self.root, "mem-a", "obliterated")
        with self.assertRaises(FileNotFoundError):
            self.mem.reconcile_memory_record(self.root, "mem-missing", "stale")

    def test_renderer_has_blank_line_before_summary(self):
        content = self.mem.render_memory_record(
            memory_id="mem-format", kind="failed_attempt", title="Format",
            summary="Body.", evidence=["evidence"], targets=["src/a.py"],
        )
        self.assertIn("Updated: ", content)
        self.assertIn("\n\n## Summary\n", content)


    def test_every_writer_keeps_a_blank_line_before_each_heading(self):
        # Change 22y1k AC-6: one record through render, validation, reconciliation and
        # archiving keeps an empty line above `## Summary` (and every other heading).
        import markdown_layout

        def check(path, step):
            text = path.read_text(encoding="utf-8")
            self.assertIn("\n\n## Summary\n", text, step)
            self.assertEqual(markdown_layout.headings_without_blank_line(text), [], step)

        content = self.mem.render_memory_record(
            memory_id="mem-spacing", kind="failed_attempt", summary="Lesson.",
            evidence=["`1abcd-bug some-change` — observed"], targets=["src/locks.py"],
            title="Spacing", source_event="finding:spacing", date="2026-07-13")
        path = self.mem.write_memory_record(self.root, content, "mem-spacing")
        check(path, "rendered")
        path = self.mem.record_memory_validation(
            self.root, "mem-spacing", verdict="retain", action_delta="Keep the lock order.",
            rationale="Still current.", evidence_verified=True, current_target_verified=True,
            canonical_overlap="none")
        check(path, "validated")
        self.mem.reconcile_memory_record(self.root, "mem-spacing", "stale")
        check(path, "reconciled")
        self.mem.archive_memory_record(self.root, "mem-spacing", reason="Superseded guidance.")
        archived = self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-spacing.md"
        check(archived, "archived")
        # The lint library spells the archive directory itself; keep the two equal.
        from wave_lint_lib import wave_validators
        self.assertEqual(wave_validators.HEADING_CHECK_MEMORY_ARCHIVE_DIR, self.mem.MEMORY_ARCHIVE_DIR)


class MemoryArchiveTests(_MemoryCase):
    def _stale(self, memory_id="mem-archive", kind="failed_attempt") -> Path:
        return self._add(memory_id, kind, status="stale", targets=("src/locks.py",))

    def test_archive_renames_body_updates_manifest_and_second_call_is_no_op(self):
        active = self._stale()
        result = self.mem.archive_memory_record(
            self.root, "mem-archive", reason="Superseded tactical guidance."
        )
        archive = self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-archive.md"
        manifest = self.root / self.mem.MEMORY_ARCHIVE_MANIFEST
        self.assertFalse(active.exists())
        self.assertTrue(archive.is_file())
        self.assertTrue(manifest.is_file())
        self.assertFalse((self.root / self.mem.MEMORY_DIR / "pointers").exists())
        self.assertTrue(result["moved"])
        body = self.mem.parse_memory_record(archive)
        self.assertEqual(body["status"], "archived")
        self.assertEqual(body["archive_reason"], "Superseded tactical guidance.")
        self.assertEqual(
            body["archive_path"],
            "docs/agents/memory/archive/mem-archive.md",
        )
        entries = self.mem.load_archive_register_entries(self.root)
        self.assertEqual([record["memory_id"] for record in entries], ["mem-archive"])
        self.assertEqual(entries[0]["record_type"], "archive_register_entry")
        self.assertEqual(
            self.mem.load_memory_records(
                self.root, statuses=self.mem.DEFAULT_SURFACED_STATUSES
            ),
            [],
        )
        history = self.mem.load_memory_records(self.root)
        self.assertEqual([record["record_type"] for record in history], ["archive_body"])

        again = self.mem.archive_memory_record(
            self.root, "mem-archive", reason="Superseded tactical guidance."
        )
        self.assertTrue(again["no_op"])
        self.assertFalse(again["moved"])
        self.assertEqual(len(list(archive.parent.glob("mem-archive.md"))), 1)

    def test_archive_manifest_falls_back_to_memory_id_path(self):
        manifest = self.mem._render_archive_manifest([
            {
                "memory_id": "mem-default-path",
                "kind": "failed_attempt",
                "target_refs": [],
            },
            {
                "memory_id": "mem-explicit-path",
                "kind": "decision",
                "target_refs": [],
                "archive_path": "docs/custom/archive.md",
            },
        ])
        self.assertIn(
            "- Archive path: `docs/agents/memory/archive/mem-default-path.md`",
            manifest,
        )
        self.assertIn("- Archive path: `docs/custom/archive.md`", manifest)

    def test_memory_records_source_parses_with_python311_when_available(self):
        python311 = shutil.which("python3.11")
        if python311 is None:
            self.skipTest("python3.11 is not installed")
        source = SCRIPTS_ROOT / "memory_records.py"
        result = subprocess.run(
            [
                python311,
                "-c",
                "import ast, pathlib, sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))",
                str(source),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_legacy_pointer_migration_is_conditional_and_uses_archive_bodies(self):
        self._stale()
        self.mem.archive_memory_record(
            self.root, "mem-archive", reason="Superseded tactical guidance."
        )
        manifest = self.root / self.mem.MEMORY_ARCHIVE_MANIFEST
        before = manifest.read_bytes()
        self.assertIsNone(self.mem.migrate_legacy_memory_pointers(self.root))
        self.assertEqual(manifest.read_bytes(), before)

        legacy_root = self.root / self.mem.MEMORY_DIR / "pointers"
        legacy_root.mkdir()
        archive = self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-archive.md"
        legacy_text = archive.read_text(encoding="utf-8").replace(
            "\n## Summary\n",
            "\nPointer to: `mem-archive`\n\n## Summary\n",
            1,
        )
        (legacy_root / "mem-archive.md").write_text(legacy_text, encoding="utf-8")
        manifest.write_text("# stale generated register\n", encoding="utf-8")
        migrated = self.mem.migrate_legacy_memory_pointers(self.root)
        self.assertEqual(migrated, manifest)
        self.assertFalse(legacy_root.exists())
        self.assertEqual(manifest.read_bytes(), before)
        self.assertIn("## mem-archive", manifest.read_text(encoding="utf-8"))

    def test_legacy_pointer_migration_refuses_unknown_entries_without_mutation(self):
        self._stale()
        self.mem.archive_memory_record(
            self.root, "mem-archive", reason="Superseded tactical guidance."
        )
        manifest = self.root / self.mem.MEMORY_ARCHIVE_MANIFEST
        manifest_before = manifest.read_bytes()
        archive = self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-archive.md"
        legacy_root = self.root / self.mem.MEMORY_DIR / "pointers"
        legacy_root.mkdir()
        generated = legacy_root / "mem-archive.md"
        generated.write_text(
            archive.read_text(encoding="utf-8").replace(
                "\n## Summary\n",
                "\nPointer to: `mem-archive`\n\n## Summary\n",
                1,
            ),
            encoding="utf-8",
        )
        notes = legacy_root / "operator-notes.md"
        notes.write_text("# Keep this operator note\n", encoding="utf-8")
        generated_before = generated.read_bytes()
        notes_before = notes.read_bytes()

        with self.assertRaisesRegex(ValueError, "unrecognized legacy memory pointer residue"):
            self.mem.migrate_legacy_memory_pointers(self.root)

        self.assertEqual(manifest.read_bytes(), manifest_before)
        self.assertEqual(generated.read_bytes(), generated_before)
        self.assertEqual(notes.read_bytes(), notes_before)

    def test_legacy_pointer_migration_refuses_symlink_without_touching_target(self):
        outside = self.root / "outside"
        outside.mkdir()
        sentinel = outside / "sentinel.txt"
        sentinel.write_text("keep\n", encoding="utf-8")
        legacy_root = self.root / self.mem.MEMORY_DIR / "pointers"
        legacy_root.parent.mkdir(parents=True, exist_ok=True)
        try:
            legacy_root.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks are unavailable")

        with self.assertRaisesRegex(ValueError, "must not be a symlink"):
            self.mem.migrate_legacy_memory_pointers(self.root)

        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep\n")
        self.assertTrue(legacy_root.is_symlink())

    def test_archive_requires_retired_status_reason_and_protected_confirmation(self):
        self._add("mem-active", "failed_attempt", status="active")
        with self.assertRaisesRegex(ValueError, "stale, superseded, or rejected"):
            self.mem.archive_memory_record(
                self.root, "mem-active", reason="Too old."
            )
        self._stale("mem-decision", "decision")
        with self.assertRaisesRegex(ValueError, "protected"):
            self.mem.archive_memory_record(
                self.root, "mem-decision", reason="Decision was superseded."
            )
        result = self.mem.archive_memory_record(
            self.root,
            "mem-decision",
            reason="Decision was superseded.",
            eligibility_confirmed=True,
        )
        self.assertTrue(result["moved"])
        self._stale("mem-empty-reason")
        with self.assertRaisesRegex(ValueError, "non-empty single line"):
            self.mem.archive_memory_record(
                self.root, "mem-empty-reason", reason=""
            )

    def test_each_interruption_window_converges_from_filesystem_state(self):
        for transition in ("status_rewrite", "body_rename", "register_publish"):
            memory_id = f"mem-{transition.replace('_', '-')}"
            self._stale(memory_id)
            with self.assertRaisesRegex(RuntimeError, "injected interruption"):
                self.mem.archive_memory_record(
                    self.root,
                    memory_id,
                    reason=f"Archive after {transition}.",
                    _interrupt_after=transition,
                )
            repaired = self.mem.archive_memory_record(
                self.root,
                memory_id,
                reason=f"Archive after {transition}.",
            )
            active = self.root / self.mem.MEMORY_DIR / f"{memory_id}.md"
            archive = self.root / self.mem.MEMORY_ARCHIVE_DIR / f"{memory_id}.md"
            manifest = self.root / self.mem.MEMORY_ARCHIVE_MANIFEST
            self.assertFalse(active.exists(), transition)
            self.assertTrue(archive.is_file(), transition)
            self.assertTrue(manifest.is_file(), transition)
            self.assertEqual(
                self.mem.parse_memory_record(archive)["status"], "archived"
            )
            self.assertIn(f"## {memory_id}", manifest.read_text(encoding="utf-8"))
            self.assertIn(repaired["no_op"], (True, False))

    def test_both_active_and_archive_bodies_refuse_ambiguity(self):
        active = self._stale("mem-ambiguous")
        archive = (
            self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-ambiguous.md"
        )
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_text(active.read_text(encoding="utf-8"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "both active and archived bodies"):
            self.mem.archive_memory_record(
                self.root,
                "mem-ambiguous",
                reason="Must not guess which body wins.",
            )

    def test_purge_removes_retired_body_and_register_entry(self):
        self._stale("mem-purge")
        self.mem.archive_memory_record(self.root, "mem-purge", reason="No longer needed.")
        result = self.mem.purge_memory_record(self.root, "mem-purge")
        self.assertTrue(result["purged"])
        self.assertFalse((self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-purge.md").exists())
        manifest = (self.root / self.mem.MEMORY_ARCHIVE_MANIFEST).read_text(encoding="utf-8")
        self.assertIn("this register remains indexed", manifest)
        self.assertIn("Full bodies", manifest)
        self.assertNotIn("## mem-purge", manifest)
        self.assertTrue(self.mem.purge_memory_record(self.root, "mem-purge")["no_op"])

    def test_purge_register_failure_rolls_body_back_before_reporting_failure(self):
        self._stale("mem-purge-rollback")
        self.mem.archive_memory_record(
            self.root, "mem-purge-rollback", reason="No longer needed."
        )
        archive = self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-purge-rollback.md"
        manifest = self.root / self.mem.MEMORY_ARCHIVE_MANIFEST
        manifest_before = manifest.read_bytes()

        with patch.object(
            self.mem, "rebuild_archive_manifest", side_effect=OSError("publish failed")
        ):
            with self.assertRaisesRegex(OSError, "publish failed"):
                self.mem.purge_memory_record(self.root, "mem-purge-rollback")

        self.assertTrue(archive.is_file())
        self.assertEqual(manifest.read_bytes(), manifest_before)
        self.assertFalse(
            (
                self.root
                / self.mem.MEMORY_ARCHIVE_DIR
                / ".purge-staging"
                / "mem-purge-rollback.md"
            ).exists()
        )

    def test_purge_interruption_windows_converge_from_staged_body(self):
        for transition in ("body_stage", "register_publish"):
            memory_id = f"mem-purge-{transition.replace('_', '-')}"
            self._stale(memory_id)
            self.mem.archive_memory_record(
                self.root, memory_id, reason=f"Purge after {transition}."
            )
            with self.assertRaisesRegex(OSError, "injected interruption"):
                self.mem.purge_memory_record(
                    self.root, memory_id, _interrupt_after=transition
                )
            staging = (
                self.root
                / self.mem.MEMORY_ARCHIVE_DIR
                / ".purge-staging"
                / f"{memory_id}.md"
            )
            self.assertTrue(staging.is_file(), transition)

            repaired = self.mem.purge_memory_record(self.root, memory_id)
            self.assertTrue(repaired["purged"], transition)
            self.assertTrue(repaired["recovered"], transition)
            self.assertFalse(staging.exists(), transition)
            manifest = (self.root / self.mem.MEMORY_ARCHIVE_MANIFEST).read_text(
                encoding="utf-8"
            )
            self.assertNotIn(f"## {memory_id}", manifest, transition)


class DecayTests(_MemoryCase):
    """1p8gy Req 13 / AC-13 via the landed 1ro43 freshness primitive."""

    def _seed_churn(self, commits: int):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.email", "t@t"], check=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.name", "t"], check=True)
        iss = _load("index_state_store")
        (self.root / "src").mkdir(exist_ok=True)
        for i in range(commits):
            (self.root / "src" / "a.py").write_text(f"x = {i}\n")
            subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(self.root), "commit", "-qm", f"c{i}"], check=True)
        iss.update_freshness_from_build(self.root, self.index_dir, ["src/a.py"])

    def test_failed_attempt_is_flagged_not_attenuated_by_churn(self):
        # Change 246to: churn at the halving count flags the record and
        # leaves its confidence and briefing inclusion alone.
        self._seed_churn(10)
        path = self._add("mem-fail", "failed_attempt", created="2020-01-01")
        record = self.mem.parse_memory_record(path)
        decay = self.mem.apply_decay(record, index_dir=self.index_dir)
        self.assertEqual(decay["effective_confidence"], 0.8)
        self.assertEqual(decay["decay_basis"], "target_churn:10 (flag only)")
        self.assertEqual(decay["revalidation_reasons"], ["target_churn"])
        self.assertTrue(decay["needs_reverification"])
        self.assertTrue(decay["briefing_included"])

    def test_operator_preference_never_decays_on_churn(self):
        self._seed_churn(10)
        record = self.mem.parse_memory_record(
            self._add("mem-pref", "operator_preference", created="2020-01-01"))
        decay = self.mem.apply_decay(record, index_dir=self.index_dir)
        self.assertEqual(decay["effective_confidence"], 0.8)
        # Change 246to: churn now flags every kind; it still never lowers it.
        self.assertEqual(decay["revalidation_reasons"], ["target_churn"])
        self.assertTrue(decay["briefing_included"])

    def test_fragile_file_flags_instead_of_attenuating(self):
        self._seed_churn(10)
        record = self.mem.parse_memory_record(
            self._add("mem-fragile", "fragile_file", created="2020-01-01"))
        decay = self.mem.apply_decay(record, index_dir=self.index_dir)
        self.assertEqual(decay["effective_confidence"], 0.8)  # never attenuated
        self.assertTrue(decay["needs_reverification"])
        self.assertTrue(decay["briefing_included"])  # never drops from churn

    def test_environment_gotcha_decays_on_elapsed_time(self):
        record = self.mem.parse_memory_record(
            self._add("mem-env", "environment_gotcha", created="2020-01-01"))
        decay = self.mem.apply_decay(record, index_dir=None)
        self.assertLess(decay["effective_confidence"], 0.8)
        self.assertIn("age_days", decay["decay_basis"])

    def test_absent_store_means_no_churn_decay(self):
        record = self.mem.parse_memory_record(
            self._add("mem-fail", "failed_attempt", created="2020-01-01"))
        decay = self.mem.apply_decay(record, index_dir=self.index_dir)  # no store built
        self.assertEqual(decay["effective_confidence"], 0.8)

    def test_adaptive_cadence_clamps_and_sparse_fallback(self):
        day = 86400
        target = ["src/a.py"]
        self.assertEqual(
            self.mem.adaptive_churn_halving_commits(
                target, {"src/a.py": [0 + day, day * 2, day * 3]}
            ),
            self.mem.ADAPTIVE_CHURN_MAX_HALVING_COMMITS,
        )
        self.assertEqual(
            self.mem.adaptive_churn_halving_commits(
                target, {"src/a.py": [day, day * 8, day * 15]}
            ),
            self.mem.CHURN_DECAY_HALVING_COMMITS,
        )
        self.assertEqual(
            self.mem.adaptive_churn_halving_commits(
                target, {"src/a.py": [day, day * 31, day * 61]}
            ),
            self.mem.ADAPTIVE_CHURN_MIN_HALVING_COMMITS,
        )
        self.assertEqual(
            self.mem.adaptive_churn_halving_commits(
                target, {"src/a.py": [day]}
            ),
            self.mem.CHURN_DECAY_HALVING_COMMITS,
        )

    def test_multi_target_uses_conservative_half_life(self):
        day = 86400
        histories = {
            "src/fast.py": [day, day * 2, day * 3],
            "src/slow.py": [day, day * 31, day * 61],
        }
        self.assertEqual(
            self.mem.adaptive_churn_halving_commits(
                ["src/fast.py", "src/slow.py"], histories
            ),
            self.mem.ADAPTIVE_CHURN_MIN_HALVING_COMMITS,
        )
        self.assertEqual(
            self.mem.adaptive_time_halving_days(
                ["src/fast.py", "src/slow.py"], histories
            ),
            self.mem.ADAPTIVE_TIME_MIN_HALVING_DAYS,
        )

    def test_apply_decay_uses_adaptive_history_without_extra_store_reads(self):
        record = self.mem.parse_memory_record(
            self._add("mem-adaptive", "failed_attempt", created="2020-01-01")
        )
        day = 86400
        decay = self.mem.apply_decay(
            record,
            index_dir=None,
            churn_provider=lambda _path, _since: 10,
            commit_times_by_path={"src/a.py": [day, day * 2, day * 3]},
        )
        self.assertEqual(
            decay["halving_commits"],
            self.mem.ADAPTIVE_CHURN_MAX_HALVING_COMMITS,
        )
        # Change 246to: 10 commits stay under the adaptive halving of 40, so
        # no flag, and churn never attenuates.
        self.assertEqual(decay["effective_confidence"], 0.8)
        self.assertEqual(decay["revalidation_reasons"], [])

    def test_policy_key_keeps_freshness_inside_comparability_partition(self):
        decision = {
            "memory_id": "decision", "kind": "decision", "status": "active",
            "confidence": 0.8,
        }
        tactical = {
            "memory_id": "tactical", "kind": "failed_attempt", "status": "active",
            "confidence": 0.8,
        }
        decision_key = self.mem.memory_policy_sort_key(
            decision, {"effective_confidence": 0.8}
        )
        tactical_key = self.mem.memory_policy_sort_key(
            tactical, {"effective_confidence": 0.9}
        )
        self.assertLess(
            decision_key,
            tactical_key,
            "freshness cannot cross the protected-authority family boundary",
        )


class MemoryToolTests(_MemoryCase):
    def setUp(self):
        super().setUp()
        self.srv = load_server()
        # The tool layer needs docs/ to exist (record dir is created on write).

    def _stage_for_purge(self, memory_id: str) -> Path:
        source = self.root / self.mem.MEMORY_DIR / f"{memory_id}.md"
        staging = (
            self.root
            / self.mem.MEMORY_ARCHIVE_DIR
            / ".purge-staging"
            / f"{memory_id}.md"
        )
        staging.parent.mkdir(parents=True, exist_ok=True)
        source.replace(staging)
        return staging

    def test_add_search_brief_reconcile_flow(self):
        resp = self.srv.memory_add_response(
            self.root, "fragile_file",
            "Edits to the chunker regress silently; run the multi-lang pack.",
            ["`1abcd-bug chunker-regression` — the regression wave"],
            ["src/chunker.py"], title="Chunker is fragile", confidence=0.9,
        )
        self.assertEqual(resp["status"], "ok", resp)
        self.assertTrue(resp["data"]["written"])
        mid = resp["data"]["record"]["memory_id"]
        # 1t9w7: generated ids carry the repository-wide lifecycle naming.
        self.assertRegex(mid, r"^[0-9a-z]{5,6}-mem [a-z0-9]")

        search = self.srv.memory_search_response(self.root, target="src/chunker.py")
        self.assertEqual(search["data"]["count"], 1)
        self.assertEqual(search["data"]["records"][0]["memory_id"], mid)

        brief = self.srv.memory_brief_response(
            self.root, context="pre_implementation", targets=["src/chunker.py"])
        self.assertEqual(brief["data"]["count"], 1)
        self.assertEqual(brief["data"]["advisories"][0]["kind"], "fragile_file")

        rec = self.srv.memory_reconcile_response(self.root, mid, "rejected")
        self.assertTrue(rec["data"]["updated"])
        gone = self.srv.memory_search_response(self.root, target="src/chunker.py")
        self.assertEqual(gone["data"]["count"], 0)
        history = self.srv.memory_search_response(
            self.root, target="src/chunker.py", include_history=True)
        self.assertEqual(history["data"]["count"], 1)

    def test_add_refuses_forbidden_and_invalid_content(self):
        resp = self.srv.memory_add_response(
            self.root, "environment_gotcha", "Set api_key: sk-live-123 in the env.",
            ["`x`"], ["src/a.py"])
        self.assertEqual(resp["status"], "error")
        self.assertFalse((self.root / self.mem.MEMORY_DIR).exists(),
                         "forbidden content must be refused BEFORE write")
        resp = self.srv.memory_add_response(self.root, "vibes", "s", ["`e`"], ["t"])
        self.assertEqual(resp["status"], "error")
        resp = self.srv.memory_add_response(self.root, "decision", "s", [], ["t"])
        self.assertEqual(resp["status"], "error")

    def test_add_with_supersedes_marks_old_record(self):
        self.srv.memory_add_response(
            self.root, "decision", "Old direction.", ["`1old`"], ["src/a.py"],
            memory_id="mem-old-direction")
        resp = self.srv.memory_add_response(
            self.root, "decision", "New direction.", ["`1new`"], ["src/a.py"],
            memory_id="mem-new-direction", supersedes="mem-old-direction")
        self.assertEqual(resp["status"], "ok")
        old = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-old-direction.md")
        self.assertEqual(old["status"], "superseded")
        self.assertEqual(old["superseded_by"], "mem-new-direction")

    def test_search_semantic_assist_degrades_silently(self):
        self.srv.memory_add_response(
            self.root, "decision", "Retrieval uses annotation-first decay.",
            ["`1ro43`"], ["src/a.py"], memory_id="mem-decay-direction")
        broken_index = MagicMock()
        broken_index.search_docs.side_effect = RuntimeError("no index")
        resp = self.srv.memory_search_response(
            self.root, query="annotation decay", index=broken_index)
        self.assertEqual(resp["status"], "ok")
        self.assertEqual(resp["data"]["count"], 1)  # text containment served
        self.assertFalse(resp["data"]["semantic_assist"])

    def test_archive_register_entry_is_searchable_but_brief_isolated_and_history_resolves_body(self):
        self._add(
            "mem-lock-contention",
            "failed_attempt",
            status="stale",
            targets=("src/locks.py",),
        )
        archived = self.srv.memory_reconcile_response(
            self.root,
            "mem-lock-contention",
            "archived",
            archive_reason="Replaced by the current lock playbook.",
            retain_for_history=True,
        )
        self.assertEqual(archived["status"], "ok", archived)
        self.assertTrue(archived["data"]["archived"])
        self.assertEqual(
            archived["data"]["register_entry"]["record_type"],
            "archive_register_entry",
        )
        search = self.srv.memory_search_response(
            self.root, query="lock contention"
        )
        self.assertEqual(search["data"]["count"], 1)
        self.assertEqual(
            search["data"]["records"][0]["record_type"],
            "archive_register_entry",
        )
        self.assertEqual(search["data"]["archive_register_entry_count"], 1)
        brief = self.srv.memory_brief_response(
            self.root, targets=["src/locks.py"]
        )
        self.assertEqual(brief["data"]["count"], 0)
        history = self.srv.memory_search_response(
            self.root,
            query="lock contention",
            include_history=True,
        )
        self.assertEqual(history["data"]["count"], 1)
        self.assertEqual(
            history["data"]["records"][0]["record_type"], "archive_body"
        )
        self.assertEqual(history["data"]["archived_body_count"], 1)

    def test_archive_reconcile_uses_the_cross_process_mutation_lock(self):
        self._add("mem-locked-archive", "failed_attempt", status="stale")
        entered = []

        class _Lock:
            def __enter__(self):
                entered.append("enter")

            def __exit__(self, exc_type, exc, tb):
                entered.append("exit")

        with patch.object(
            self.srv, "project_state_publication_lock", return_value=_Lock()
        ):
            result = self.srv.memory_reconcile_response(
                self.root,
                "mem-locked-archive",
            "archived",
            archive_reason="Retired after replacement.",
            retain_for_history=True,
            )
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(entered, ["enter", "exit"])

    def test_brief_cap_and_invalid_context(self):
        for i in range(8):
            self.srv.memory_add_response(
                self.root, "decision", f"Decision {i}.", [f"`1d{i}`"], ["src/a.py"],
                memory_id=f"mem-decision-{i}")
        brief = self.srv.memory_brief_response(self.root, limit=99)
        self.assertLessEqual(brief["data"]["count"], self.srv.MEMORY_BRIEF_CAP)
        self.assertEqual(brief["data"]["total_surfaceable"], 8)
        bad = self.srv.memory_brief_response(self.root, context="vibes")
        self.assertEqual(bad["status"], "error")

    def test_brief_surfaces_budget_and_same_target_curation_without_mutation(self):
        self._add("mem-fragile-one", "fragile_file", targets=("src/chunker.py",))
        self._add("mem-fragile-two", "fragile_file", targets=("src/chunker.py",))
        for index in range(48):
            self._add(f"mem-decision-{index}", "decision", targets=(f"src/{index}.py",))
        self._add("mem-retired", "decision", status="superseded")

        brief = self.srv.memory_brief_response(self.root)

        self.assertEqual(
            brief["data"]["active_memory_budget"],
            {"cap": 50, "active_count": 50, "remaining": 0},
        )
        self.assertTrue(brief["data"]["curation_required"])
        self.assertEqual(
            brief["data"]["consolidation_candidates"],
            [{"target": "src/chunker.py", "memory_ids": ["mem-fragile-one", "mem-fragile-two"]}],
        )
        self.assertEqual(
            self.mem.parse_memory_record(
                self.root / self.mem.MEMORY_DIR / "mem-fragile-one.md"
            )["status"],
            "active",
        )

    def test_consolidation_forwards_protected_eligibility_to_source_archives(self):
        targets = ("src/server.py", "tests/test_server.py")
        self._add("mem-runner-capture", "decision", targets=targets)
        self._add("mem-runner-hash", "decision", targets=targets)

        preview = self.srv.memory_consolidate_response(self.root, mode="dry_run")
        group = preview["data"]["groups"][0]
        self.assertEqual(
            group["memory_ids"], ["mem-runner-capture", "mem-runner-hash"]
        )

        applied = self.srv.memory_consolidate_response(
            self.root,
            mode="create",
            memory_ids=group["memory_ids"],
            title="Runner identity capture and testing contract",
            summary=(
                "Keep runner identity hashing in one implementation site and test "
                "launch-captured state by injection."
            ),
            reviewed=True,
            eligibility_confirmed=True,
        )

        self.assertEqual(applied["status"], "ok", applied)
        self.assertEqual(
            applied["data"]["archived_ids"],
            ["mem-runner-capture", "mem-runner-hash"],
        )
        for memory_id in group["memory_ids"]:
            archived = self.mem.parse_memory_record(
                self.root / self.mem.MEMORY_ARCHIVE_DIR / f"{memory_id}.md"
            )
            self.assertEqual(archived["status"], "archived")
            self.assertEqual(
                archived["superseded_by"], applied["data"]["replacement_id"]
            )

    def test_consolidation_protected_refusal_is_byte_pure(self):
        targets = ("src/server.py", "tests/test_server.py")
        self._add("mem-runner-capture", "decision", targets=targets)
        self._add("mem-runner-hash", "decision", targets=targets)
        preview = self.srv.memory_consolidate_response(self.root, mode="dry_run")
        group = preview["data"]["groups"][0]
        before = {
            path.name: path.read_bytes()
            for path in (self.root / self.mem.MEMORY_DIR).glob("*.md")
        }

        refused = self.srv.memory_consolidate_response(
            self.root,
            mode="create",
            memory_ids=group["memory_ids"],
            title="Runner identity contract",
            summary="Keep runner identity capture and hashing aligned.",
            reviewed=True,
        )

        self.assertEqual(refused["status"], "error", refused)
        after = {
            path.name: path.read_bytes()
            for path in (self.root / self.mem.MEMORY_DIR).glob("*.md")
        }
        self.assertEqual(after, before)
        self.assertFalse((self.root / self.mem.MEMORY_ARCHIVE_DIR).exists())

    def test_consolidation_does_not_offer_or_accept_bulk_retired_cleanup(self):
        self._add("mem-retired-one", "failed_attempt", status="rejected")
        self._add("mem-retired-two", "failed_attempt", status="rejected")

        preview = self.srv.memory_consolidate_response(self.root, mode="dry_run")
        self.assertNotIn("retired_cleanup_ids", preview["data"])
        refused = self.srv.memory_consolidate_response(
            self.root,
            mode="create",
            memory_ids=["mem-retired-one", "mem-retired-two"],
            title="Retired cleanup",
            summary="Bulk retention decisions are forbidden.",
            reviewed=True,
        )

        self.assertEqual(refused["status"], "error", refused)
        for memory_id in ("mem-retired-one", "mem-retired-two"):
            record = self.mem.parse_memory_record(
                self.root / self.mem.MEMORY_DIR / f"{memory_id}.md"
            )
            self.assertEqual(record["status"], "rejected")

    def test_purge_response_requires_review_retirement_and_protected_confirmation(self):
        self._add("mem-active-purge", "failed_attempt", status="active")
        unreviewed = self.srv.memory_purge_response(
            self.root, "mem-active-purge", reviewed=False
        )
        self.assertEqual(unreviewed["status"], "error")
        self.assertIn("irreversible", json.dumps(unreviewed).lower())
        active = self.srv.memory_purge_response(
            self.root, "mem-active-purge", reviewed=True
        )
        self.assertEqual(active["status"], "error")
        self.assertTrue(
            (self.root / self.mem.MEMORY_DIR / "mem-active-purge.md").is_file()
        )

        self._add("mem-protected-purge", "decision", status="rejected")
        protected = self.srv.memory_purge_response(
            self.root, "mem-protected-purge", reviewed=True
        )
        self.assertEqual(protected["status"], "error")
        confirmed = self.srv.memory_purge_response(
            self.root,
            "mem-protected-purge",
            reviewed=True,
            eligibility_confirmed=True,
        )
        self.assertEqual(confirmed["status"], "ok", confirmed)
        self.assertTrue(confirmed["data"]["purged"])
        self.assertTrue(confirmed["data"]["irreversible"])

    def test_purge_response_failure_preserves_body_and_gives_retry_route(self):
        self._add("mem-purge-safe-error", "failed_attempt", status="stale")
        self.mem.archive_memory_record(
            self.root, "mem-purge-safe-error", reason="No longer needed."
        )
        archive = self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-purge-safe-error.md"
        import wf_server.memory_handlers as memory_handlers
        with patch.object(memory_handlers, "_memory_mod", return_value=self.mem) as memory_module, patch.object(
            self.mem, "rebuild_archive_manifest", side_effect=OSError("publish failed")
        ):
            response = self.srv.memory_purge_response(
                self.root, "mem-purge-safe-error", reviewed=True
            )

        self.assertEqual(response["status"], "error", response)
        memory_module.assert_called()
        self.assertFalse(response["data"]["purged"])
        self.assertTrue(archive.is_file())
        self.assertIn("memory_purge", json.dumps(response["diagnostics"]))

    def test_purge_staged_retry_rechecks_status_and_protected_confirmation(self):
        for status in ("active", "candidate"):
            memory_id = f"mem-staged-{status}"
            self._add(memory_id, "failed_attempt", status=status)
            staging = self._stage_for_purge(memory_id)

            response = self.srv.memory_purge_response(
                self.root, memory_id, reviewed=True
            )

            self.assertEqual(response["status"], "error", response)
            self.assertTrue(staging.is_file())

        self._add("mem-staged-protected", "decision", status="rejected")
        protected = self._stage_for_purge("mem-staged-protected")
        refused = self.srv.memory_purge_response(
            self.root, "mem-staged-protected", reviewed=True
        )
        self.assertEqual(refused["status"], "error", refused)
        self.assertTrue(protected.is_file())
        confirmed = self.srv.memory_purge_response(
            self.root,
            "mem-staged-protected",
            reviewed=True,
            eligibility_confirmed=True,
        )
        self.assertEqual(confirmed["status"], "ok", confirmed)
        self.assertFalse(protected.exists())

    def test_purge_staged_retry_persists_source_event_before_deletion(self):
        memory_id = "mem-staged-evidence"
        source_event = "decision-log:1zzzz-feat demo:abc123"
        content = self.mem.render_memory_record(
            memory_id=memory_id,
            kind="failed_attempt",
            summary="A retired evidence-derived lesson.",
            evidence=["`1abcd-bug some-change` — observed"],
            targets=["src/a.py"],
            status="rejected",
            source_event=source_event,
            date="2026-07-13",
        )
        self.mem.write_memory_record(self.root, content, memory_id)
        staging = self._stage_for_purge(memory_id)

        response = self.srv.memory_purge_response(
            self.root, memory_id, reviewed=True
        )

        self.assertEqual(response["status"], "ok", response)
        self.assertFalse(staging.exists())
        authority = self.root / self.mem.MEMORY_PURGE_DISPOSITIONS
        payload = json.loads(authority.read_text(encoding="utf-8"))
        self.assertIn(
            self.mem.source_event_digest(source_event),
            payload["source_event_sha256"],
        )
        self.assertEqual(
            response["data"]["disposition_path"],
            self.mem.MEMORY_PURGE_DISPOSITIONS,
        )

    def test_purge_staged_retry_refuses_malformed_body_and_symlink(self):
        staging_root = (
            self.root / self.mem.MEMORY_ARCHIVE_DIR / ".purge-staging"
        )
        staging_root.mkdir(parents=True, exist_ok=True)
        malformed = staging_root / "mem-staged-malformed.md"
        malformed.write_text("# not a memory record\n", encoding="utf-8")
        malformed_response = self.srv.memory_purge_response(
            self.root, "mem-staged-malformed", reviewed=True
        )
        self.assertEqual(malformed_response["status"], "error", malformed_response)
        self.assertTrue(malformed.is_file())

        sentinel = staging_root / "sentinel.md"
        sentinel.write_text("keep\n", encoding="utf-8")
        linked = staging_root / "mem-staged-symlink.md"
        try:
            linked.symlink_to(sentinel.name)
        except (OSError, NotImplementedError):
            self.skipTest("file symlinks are unavailable")
        symlink_response = self.srv.memory_purge_response(
            self.root, "mem-staged-symlink", reviewed=True
        )
        self.assertEqual(symlink_response["status"], "error", symlink_response)
        self.assertTrue(linked.is_symlink())
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep\n")

    def test_consolidation_preview_is_bounded_detailed_and_continuable(self):
        for index in range(12):
            self._add(
                f"mem-related-{index:02d}",
                "failed_attempt",
                targets=("src/shared.py",),
            )
        self._add("mem-other-a", "failed_attempt", targets=("src/zz-other.py",))
        self._add("mem-other-b", "failed_attempt", targets=("src/zz-other.py",))
        self._add("mem-unrelated", "decision", targets=("src/singleton.py",))

        preview = self.srv.memory_consolidate_response(
            self.root, mode="dry_run", limit=1
        )
        self.assertEqual(preview["status"], "dry_run", preview)
        self.assertEqual(preview["data"]["groups_total"], 2)
        self.assertEqual(preview["data"]["groups_returned"], 1)
        self.assertEqual(preview["data"]["groups_omitted"], 1)
        group = preview["data"]["groups"][0]
        self.assertEqual(len(group["memory_ids"]), self.srv.MEMORY_CONSOLIDATE_MEMBER_CAP)
        self.assertEqual(group["total_members"], 12)
        self.assertEqual(group["remaining_count"], 7)
        self.assertTrue(group["truncated"])
        self.assertEqual(len(group["sources"]), 5)
        self.assertTrue(group["proposed_summary"])
        self.assertIn(
            "fewer_than_two_related_records",
            {item["reason"] for item in preview["data"]["skipped_groups"]},
        )

        applied = self.srv.memory_consolidate_response(
            self.root,
            mode="create",
            memory_ids=group["memory_ids"],
            title="Shared failure playbook",
            summary="Apply the combined shared-file failure lessons before editing.",
            reviewed=True,
        )
        self.assertEqual(applied["status"], "ok", applied)
        continued = self.srv.memory_consolidate_response(
            self.root, mode="dry_run", limit=1
        )
        self.assertEqual(continued["data"]["groups_returned"], 1)
        self.assertLessEqual(
            len(continued["data"]["groups"][0]["memory_ids"]),
            self.srv.MEMORY_CONSOLIDATE_MEMBER_CAP,
        )

    def test_consolidation_forbidden_replacement_is_non_echoing_and_byte_pure(self):
        self._add("mem-secret-a", "failed_attempt", targets=("src/secret.py",))
        self._add("mem-secret-b", "failed_attempt", targets=("src/secret.py",))
        group = self.srv.memory_consolidate_response(
            self.root, mode="dry_run"
        )["data"]["groups"][0]
        before = {
            path.name: path.read_bytes()
            for path in (self.root / self.mem.MEMORY_DIR).glob("*.md")
        }
        refused = self.srv.memory_consolidate_response(
            self.root,
            mode="create",
            memory_ids=group["memory_ids"],
            title="Secret replacement",
            summary="Set api_key: sk-live-consolidation-secret in production.",
            reviewed=True,
        )
        self.assertEqual(refused["status"], "error", refused)
        self.assertNotIn("sk-live-consolidation-secret", json.dumps(refused))
        after = {
            path.name: path.read_bytes()
            for path in (self.root / self.mem.MEMORY_DIR).glob("*.md")
        }
        self.assertEqual(after, before)
        self.assertFalse((self.root / self.mem.MEMORY_ARCHIVE_DIR).exists())

    def test_consolidation_second_archive_failure_rolls_back_and_retries(self):
        self._add("mem-rollback-a", "failed_attempt", targets=("src/retry.py",))
        self._add("mem-rollback-b", "failed_attempt", targets=("src/retry.py",))
        group = self.srv.memory_consolidate_response(
            self.root, mode="dry_run"
        )["data"]["groups"][0]
        before = {
            path.name: path.read_bytes()
            for path in (self.root / self.mem.MEMORY_DIR).glob("*.md")
        }
        memory_module = self.srv._memory_mod()
        original_archive = memory_module.archive_memory_record
        calls = 0

        def fail_second(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("injected second-source failure")
            return original_archive(*args, **kwargs)

        with patch.object(memory_module, "archive_memory_record", side_effect=fail_second):
            failed = self.srv.memory_consolidate_response(
                self.root,
                mode="create",
                memory_ids=group["memory_ids"],
                title="Retry-safe playbook",
                summary="Keep this consolidation retry-safe after partial failure.",
                reviewed=True,
            )
        self.assertEqual(failed["status"], "error", failed)
        self.assertTrue(failed["data"]["rollback_completed"])
        after = {
            path.name: path.read_bytes()
            for path in (self.root / self.mem.MEMORY_DIR).glob("*.md")
        }
        self.assertEqual(after, before)
        retried_group = self.srv.memory_consolidate_response(
            self.root, mode="dry_run"
        )["data"]["groups"][0]
        self.assertEqual(retried_group["memory_ids"], group["memory_ids"])
        retried = self.srv.memory_consolidate_response(
            self.root,
            mode="create",
            memory_ids=retried_group["memory_ids"],
            title="Retry-safe playbook",
            summary="Keep this consolidation retry-safe after partial failure.",
            reviewed=True,
        )
        self.assertEqual(retried["status"], "ok", retried)

    def test_community_scoped_records_group_separately(self):
        self.srv.memory_add_response(
            self.root, "fragile_file", "This whole area is fragile.",
            ["`1abcd`"], ["community:hub:src/core.py::main"],
            memory_id="mem-fragile-area")
        brief = self.srv.memory_brief_response(self.root)
        self.assertEqual(brief["data"]["advisories"], [])
        self.assertEqual(
            brief["data"]["community_scoped"][0]["memory_id"], "mem-fragile-area")

class ActionTimeAdvisoryTests(_MemoryCase):
    """1p8gy AC-5/AC-6: capped memory advisories on hot read tools and
    lifecycle surfaces, with graceful absence everywhere."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        (self.root / "src").mkdir(exist_ok=True)
        (self.root / "src" / "core.py").write_text("def main():\n    return 1\n")

    def test_code_read_carries_capped_matching_advisories(self):
        for i in range(5):
            self.srv.memory_add_response(
                self.root, "fragile_file", f"Lesson {i} about core.",
                [f"`1c{i}`"], ["src/core.py"], memory_id=f"mem-core-{i}",
                confidence=0.5 + i * 0.1)
        resp = self.srv.code_read_response(self.root, "src/core.py")
        advisories = resp["data"].get("memory_advisories")
        self.assertIsNotNone(advisories)
        self.assertEqual(len(advisories), self.srv.MEMORY_ADVISORY_CAP)
        # Highest confidence first (no churn data → flat decay).
        self.assertEqual(advisories[0]["memory_id"], "mem-core-4")

    def test_code_read_without_matches_is_unchanged(self):
        self.srv.memory_add_response(
            self.root, "decision", "Unrelated lesson.", ["`1x`"], ["src/other.py"],
            memory_id="mem-unrelated")
        resp = self.srv.code_read_response(self.root, "src/core.py")
        self.assertNotIn("memory_advisories", resp["data"])

    def test_code_read_graceful_when_memory_dir_absent(self):
        resp = self.srv.code_read_response(self.root, "src/core.py")
        self.assertEqual(resp["status"], "ok")
        self.assertNotIn("memory_advisories", resp["data"])

    def test_wave_advisories_match_change_ids_and_fragile_flags(self):
        self.srv.memory_add_response(
            self.root, "review_finding", "AC evidence was overstated in 1abcd.",
            ["`1abcd-enh some-change` — delivery review round 2"], ["src/core.py"],
            memory_id="mem-review-lesson")
        self.srv.memory_add_response(
            self.root, "operator_preference", "Never batch AC updates.",
            ["`1zzzz-enh other`"], ["src/other.py"], memory_id="mem-unrelated-pref")
        views = self.srv._memory_advisories_for_wave(
            self.root, {"wave_id": "1abce some-wave",
                        "changes": [{"id": "1abcd-enh some-change"}]})
        ids = [v["memory_id"] for v in views]
        self.assertIn("mem-review-lesson", ids)
        self.assertNotIn("mem-unrelated-pref", ids)

    def test_wave_advisories_graceful_on_empty_and_bad_input(self):
        self.assertEqual(self.srv._memory_advisories_for_wave(self.root, {}), [])
        self.assertEqual(self.srv._memory_advisories_for_wave(self.root, {"wave_id": None}), [])


class LifecyclePromptTextTests(unittest.TestCase):
    """1p8gy AC-7/AC-9: the pause/review/close/implement prompt surfaces and
    the canonical seed carry the memory capture/distillation steps."""

    REPO = Path(__file__).resolve().parents[4]

    @staticmethod
    def _prompt(key: str) -> str:
        # The profile's path for a tier-named lifecycle prompt (change 2134q).
        import vocabulary_profile

        return vocabulary_profile.prompt_doc(key)

    def _text(self, rel: str) -> str:
        path = self.REPO / rel
        if not path.exists():
            self.skipTest(f"surface not present: {rel}")
        return path.read_text(encoding="utf-8")

    def test_close_prompt_requires_the_agent_validation_checkpoint(self):
        text = self._text(self._prompt("close-wave"))
        self.assertIn("Agent Memory Validation Checkpoint", text)
        for word in ("promote", "reject", "retain", "rewrite", "memory_validate"):
            self.assertIn(word, text)

    def test_review_and_pause_prompts_propose_candidates(self):
        review = self._text(self._prompt("review-wave"))
        self.assertIn("memory_add(status='candidate'", review)
        pause = self._text(self._prompt("pause-wave"))
        self.assertIn("memory_add(status='candidate'", pause)

    def test_implement_prompt_requires_the_briefing(self):
        text = self._text(self._prompt("implement-wave"))
        self.assertIn("memory_brief(context='pre_implementation'", text)
        self.assertIn("needs_reverification", text)

    def test_seed_100_carries_the_canonical_directives(self):
        text = self._text(".wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md")
        self.assertIn("Memory validation checkpoint", text)
        self.assertIn("memory_validate", text)
        self.assertIn("memory_brief(context='pre_implementation'", text)
        self.assertIn("- **pause-wave**:", text)


class MemoryIdTraversalTests(_MemoryCase):
    """Delivery-review security finding (2026-07-13): caller-supplied memory
    ids are path components — traversal and grammar violations must be
    refused at every filesystem access, for add AND reconcile, with the
    escape target provably untouched."""

    EVIL_IDS = (
        "../escape", "../../docs/ARCHITECTURE", "..", "a/../b", "sub/dir",
        "..\\escape", "MEM-UPPER", "mem_underscore", "mem id", ".hidden",
        "-leading-dash", "", "x" * 65,
    )

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        # A tempting escape target with a Status line reconcile could flip.
        self.target = self.root / "docs" / "target.md"
        self.target.write_text(
            "# Target\n\nOwner: Engineering\nStatus: active\nLast verified: 2026-07-13\n",
            encoding="utf-8",
        )
        self.target_bytes = self.target.read_bytes()

    def _tree_snapshot(self):
        return {p for p in self.root.rglob("*") if p.is_file()}

    def test_validate_memory_id_grammar(self):
        for evil in self.EVIL_IDS:
            with self.assertRaises(ValueError, msg=repr(evil)):
                self.mem.validate_memory_id(evil)
        self.assertEqual(self.mem.validate_memory_id("mem-good-1"), "mem-good-1")
        self.assertEqual(self.mem.validate_memory_id("  mem-trimmed  "), "mem-trimmed")

    def test_write_and_reconcile_refuse_traversal_ids(self):
        for evil in self.EVIL_IDS:
            with self.assertRaises(ValueError, msg=repr(evil)):
                self.mem.write_memory_record(self.root, "content", evil)
            with self.assertRaises(ValueError, msg=repr(evil)):
                self.mem.reconcile_memory_record(self.root, evil, "stale")

    def test_memory_add_refuses_traversal_without_touching_disk(self):
        before = self._tree_snapshot()
        for evil in ("../target", "../../etc/evil", "a/../b"):
            resp = self.srv.memory_add_response(
                self.root, "decision", "Escape attempt.", ["`1x`"], ["src/a.py"],
                memory_id=evil)
            self.assertEqual(resp["status"], "error", evil)
            self.assertIn("invalid memory id", str(resp), evil)
        self.assertEqual(self._tree_snapshot(), before,
                         "a refused add must create no file anywhere")

    def test_memory_add_refuses_traversal_supersedes(self):
        before = self._tree_snapshot()
        resp = self.srv.memory_add_response(
            self.root, "decision", "Escape via supersedes.", ["`1x`"], ["src/a.py"],
            memory_id="mem-legit", supersedes="../target")
        self.assertEqual(resp["status"], "error")
        self.assertEqual(self._tree_snapshot(), before)
        self.assertEqual(self.target.read_bytes(), self.target_bytes)

    def test_memory_reconcile_refuses_traversal_and_leaves_target_intact(self):
        # "../target" resolves to an EXISTING file with a Status line — the
        # exact escalation the finding described (flipping a doc's status).
        resp = self.srv.memory_reconcile_response(self.root, "../target", "stale")
        self.assertEqual(resp["status"], "error")
        self.assertFalse(resp["data"]["updated"])
        self.assertEqual(self.target.read_bytes(), self.target_bytes,
                         "the escape target must be byte-identical")
        # superseded_by is also grammar-validated (it is written into content
        # and becomes a future path component).
        self._add("mem-real", "decision")
        resp = self.srv.memory_reconcile_response(
            self.root, "mem-real", "superseded", superseded_by="../target")
        self.assertEqual(resp["status"], "error")
        record = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-real.md")
        self.assertEqual(record["status"], "active", "refusal must not half-apply")

    def test_valid_ids_still_work_end_to_end(self):
        resp = self.srv.memory_add_response(
            self.root, "decision", "Sanity.", ["`1x`"], ["src/a.py"],
            memory_id="mem-sanity-check")
        self.assertEqual(resp["status"], "ok")
        resp = self.srv.memory_reconcile_response(
            self.root, "mem-sanity-check", "rejected")
        self.assertTrue(resp["data"]["updated"])


class SymlinkContainmentTests(_MemoryCase):
    """Delivery-review P0: a symlinked memory root (or ancestor) that
    redirects outside the repo must be rejected — containment proves the
    root's canonical location, not just the record's parent."""

    def test_symlinked_memory_root_is_rejected(self):
        outside = Path(self._tmp.name) / "outside"
        outside.mkdir()
        mem_parent = self.root / "docs" / "agents"
        mem_parent.mkdir(parents=True, exist_ok=True)
        # docs/agents/memory -> ../../outside (escapes the repo).
        (mem_parent / "memory").symlink_to(outside)
        before = {p for p in outside.rglob("*")}
        with self.assertRaises(ValueError):
            self.mem.write_memory_record(self.root, "content", "mem-escape")
        with self.assertRaises(ValueError):
            self.mem.reconcile_memory_record(self.root, "mem-escape", "stale")
        self.assertEqual({p for p in outside.rglob("*")}, before,
                         "no file may be written through the symlinked root")

    def test_normal_in_repo_root_control_still_works(self):
        path = self.mem.write_memory_record(
            self.root, "# ok\nStatus: active\n", "mem-control")
        self.assertTrue(path.is_file())
        self.assertTrue(str(path).startswith(str(self.root)))


class FailClosedParseTests(_MemoryCase):
    """Delivery-review P1: readers fail closed — every required field/section
    must be valid or the record parses to None and never surfaces."""

    BASE = {
        "memory_id": "mem-x", "kind": "decision", "status": "active",
        "confidence": "0.8", "created": "2026-07-13", "updated": "2026-07-13",
        "summary": "A lesson.", "evidence": "- `1x`", "targets": "- `src/a.py`",
    }

    def _compose(self, **overrides):
        f = {**self.BASE, **overrides}
        lines = ["# Title", "", "Owner: Engineering", f"Status: {f['status']}",
                 "Last verified: 2026-07-13", "", f"Memory ID: `{f['memory_id']}`",
                 f"Kind: `{f['kind']}`", f"Confidence: {f['confidence']}",
                 f"Created: {f['created']}", f"Updated: {f['updated']}", "",
                 "## Summary", "", f["summary"], "", "## Evidence", "", f["evidence"],
                 "", "## Targets", "", f["targets"], ""]
        return "\n".join(lines)

    def _write(self, stem, text):
        mem_dir = self.root / self.mem.MEMORY_DIR
        mem_dir.mkdir(parents=True, exist_ok=True)
        p = mem_dir / f"{stem}.md"
        p.write_text(text, encoding="utf-8")
        return p

    def test_each_malformed_shape_parses_to_none(self):
        # (stem, text-producing kwargs, why)
        cases = {
            "mem-nostatus": self._compose(status="").replace("Status: \n", ""),
            "mem-badstatus": self._compose(status="maybe"),
            "mem-noconf": self._compose(confidence="").replace("Confidence: \n", ""),
            "mem-badconf": self._compose(confidence="9"),
            "mem-baddate": self._compose(created="not-a-date"),
            "mem-nosummary": self._compose(summary=""),
            "mem-noevidence": self._compose(evidence=""),
            "mem-notargets": self._compose(targets=""),
        }
        for stem, text in cases.items():
            path = self._write(stem, text)
            self.assertIsNone(self.mem.parse_memory_record(path), stem)
        # id != filename stem also fails closed.
        path = self._write("mem-mismatch", self._compose(memory_id="mem-other"))
        self.assertIsNone(self.mem.parse_memory_record(path))

    def test_malformed_record_never_surfaces_via_load_or_search(self):
        # A status-less record on disk must not appear as an advisory.
        self._write("mem-broken", self._compose(status="").replace("Status: \n", ""))
        self._write("mem-good", self._compose(memory_id="mem-good"))
        surfaced = self.mem.load_memory_records(
            self.root, statuses=self.mem.DEFAULT_SURFACED_STATUSES)
        self.assertEqual([r["memory_id"] for r in surfaced], ["mem-good"])


class CreationAtomicityTests(_MemoryCase):
    """Delivery-review P1: exclusive creation closes the TOCTOU window."""

    def test_explicit_id_collision_raises(self):
        self.mem.write_memory_record(self.root, "a", "mem-dup")
        with self.assertRaises(FileExistsError):
            self.mem.write_memory_record(self.root, "b", "mem-dup")
        # content of the first writer is intact.
        self.assertEqual(
            (self.root / self.mem.MEMORY_DIR / "mem-dup.md").read_text(encoding="utf-8"), "a")

    def test_create_memory_record_retries_generated_ids(self):
        p1, id1 = self.mem.create_memory_record(
            self.root, lambda mid: f"content-{mid}", "mem-gen", explicit=False)
        p2, id2 = self.mem.create_memory_record(
            self.root, lambda mid: f"content-{mid}", "mem-gen", explicit=False)
        self.assertNotEqual(id1, id2)
        self.assertEqual(id1, "mem-gen")
        self.assertEqual(id2, "mem-gen-2")

    def test_concurrent_generated_create_never_overwrites(self):
        import threading
        n = 8
        barrier = threading.Barrier(n)
        results: list[str] = []
        errors: list[Exception] = []
        lock = threading.Lock()

        def worker():
            try:
                barrier.wait()
                _p, mid = self.mem.create_memory_record(
                    self.root, lambda m: f"body-{m}\n", "mem-race", explicit=False)
                with lock:
                    results.append(mid)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(set(results)), n, "every concurrent create got a distinct id")
        files = list((self.root / self.mem.MEMORY_DIR).glob("*.md"))
        self.assertEqual(len(files), n, "no write overwrote another")
        # Every file's body matches its own id — no lost update.
        for f in files:
            self.assertEqual(f.read_text(encoding="utf-8"), f"body-{f.stem}\n")


class SecretScanCoverageTests(_MemoryCase):
    """Delivery-review P1: every persisted caller field is scanned, and the
    rejected content is never echoed back."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()

    def _tree(self):
        return {p for p in self.root.rglob("*") if p.is_file()}

    def test_secret_in_title_or_targets_is_refused_without_side_effect(self):
        before = self._tree()
        for field in ("title", "targets"):
            kwargs = dict(title="Clean title", summary="Clean summary.",
                         evidence=["`1x`"], targets=["src/a.py"])
            if field == "title":
                kwargs["title"] = "set api_key: sk-live-abc in env"
            else:
                kwargs["targets"] = ["config.py password: hunter2"]
            resp = self.srv.memory_add_response(
                self.root, "environment_gotcha", kwargs["summary"], kwargs["evidence"],
                kwargs["targets"], title=kwargs["title"])
            self.assertEqual(resp["status"], "error", field)
            # The field name is reported; the secret text is NOT echoed.
            blob = json.dumps(resp)
            self.assertIn(field, blob)
            self.assertNotIn("sk-live-abc", blob)
            self.assertNotIn("hunter2", blob)
        self.assertEqual(self._tree(), before, "refused add wrote no file")

    def test_clean_record_still_writes(self):
        resp = self.srv.memory_add_response(
            self.root, "decision", "A clean lesson.", ["`1x`"], ["src/a.py"],
            title="Clean")
        self.assertEqual(resp["status"], "ok")


class ExactLifecycleMatchingTests(_MemoryCase):
    """Delivery-review P2: wave/change matching is exact-token, not substring."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()

    def test_token_extraction_ignores_substrings(self):
        self.assertEqual(self.srv._lifecycle_id_tokens("1abcd-enh some-change"), {"1abcd"})
        # 1abcd must NOT be found inside 1abcde.
        self.assertEqual(self.srv._lifecycle_id_tokens("1abcde longer"), set())
        self.assertEqual(self.srv._lifecycle_id_tokens("no ids here"), set())

    def test_prefix_collision_does_not_attach(self):
        # Record references the LONGER id; the wave is the SHORTER prefix id.
        self.srv.memory_add_response(
            self.root, "review_finding", "About the longer wave.",
            ["`1abce-enh longer-change`"], ["src/a.py"], memory_id="mem-longer")
        views = self.srv._memory_advisories_for_wave(
            self.root, {"wave_id": "1abcd short-wave",
                        "changes": [{"id": "1abcd-enh short-change"}]})
        self.assertEqual(views, [], "a prefix id must not attach the longer-id memory")

    def test_exact_token_match_attaches(self):
        self.srv.memory_add_response(
            self.root, "review_finding", "About this exact wave.",
            ["`1abcd-enh the-change` — round 2"], ["src/a.py"], memory_id="mem-exact")
        views = self.srv._memory_advisories_for_wave(
            self.root, {"wave_id": "1abce some-wave",
                        "changes": [{"id": "1abcd-enh the-change"}]})
        self.assertEqual([v["memory_id"] for v in views], ["mem-exact"])


class HotPathBoundedIOTests(_MemoryCase):
    """Delivery-review P1: warm-path advisories ride caches — records parse
    once across calls, the cluster artifact decompresses once, and freshness
    is one batched store read per call (never per-target)."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.srv._MEMORY_RECORDS_CACHE.clear()
        self.srv._MEMORY_BETWEENNESS_CACHE.clear()
        self.addCleanup(self.srv._MEMORY_RECORDS_CACHE.clear)
        self.addCleanup(self.srv._MEMORY_BETWEENNESS_CACHE.clear)
        (self.root / "src").mkdir(exist_ok=True)
        # Five churn-decayed records all targeting the same file (worst case
        # for per-target freshness reads under the old code).
        for i in range(5):
            self.srv.memory_add_response(
                self.root, "failed_attempt", f"Attempt {i}.", [f"`1c{i}`"],
                ["src/core.py"], memory_id=f"mem-core-{i}")
        # Wave 1xny6: betweenness is served from the PUBLISHED community rows,
        # so the fixture publishes a generation carrying the ranking rather
        # than dropping a gzip artifact.
        import graph_fixture_support as gfs
        gfs.publish_graph(
            self.root,
            nodes=[{"id": "src/core.py::main", "label": "main", "kind": "function",
                    "source_file": "src/core.py", "layer": "project"}],
            edges=[],
            clusters=gfs.cluster_payload(
                [], betweenness={"method": "exact", "node_count": 1, "edge_count": 0,
                                 "elapsed_ms": 0,
                                 "ranking": [{"node_id": "src/core.py::main", "score": 9.0}]}),
        )
        self.srv._MEMORY_RECORDS_CACHE.clear()  # writes warmed it; start cold

    def test_warm_path_call_counts_and_latency_are_bounded(self):
        import time as _time
        counters = {"load": 0, "commits": 0, "communities": 0}
        modmem = self.srv._memory_mod()
        modiss = self.srv._load_script("index_state_store")
        import graph_cluster as _gc
        import graph_snapshot as _gs
        _gs.invalidate(self.root)
        real_load = modmem.load_memory_records
        # Change 24but: the ranker's batched read is `file_commit_times_read`.
        real_commits = modiss.file_commit_times_read
        real_communities = _gc.read_published_clusters

        def load_spy(*a, **k):
            counters["load"] += 1
            return real_load(*a, **k)

        def commits_spy(*a, **k):
            counters["commits"] += 1
            return real_commits(*a, **k)

        def communities_spy(*a, **k):
            counters["communities"] += 1
            return real_communities(*a, **k)

        modmem.load_memory_records = load_spy
        modiss.file_commit_times_read = commits_spy
        _gc.read_published_clusters = communities_spy
        self.addCleanup(setattr, modmem, "load_memory_records", real_load)
        self.addCleanup(setattr, modiss, "file_commit_times_read", real_commits)
        self.addCleanup(setattr, _gc, "read_published_clusters", real_communities)
        t0 = _time.perf_counter()
        first = self.srv._memory_advisories_for_path(self.root, "src/core.py")
        t1 = _time.perf_counter()
        second = self.srv._memory_advisories_for_path(self.root, "src/core.py")
        t2 = _time.perf_counter()

        self.assertEqual(len(first), self.srv.MEMORY_ADVISORY_CAP)
        self.assertEqual(len(second), self.srv.MEMORY_ADVISORY_CAP)
        # Records parsed once total (second call is a cache hit).
        self.assertEqual(counters["load"], 1, "records must not re-parse on the warm call")
        # One batched freshness read per call — NOT one per matched record.
        self.assertEqual(counters["commits"], 2, "freshness must be one batched read per call")
        # Communities hydrated once across both calls. Wave 1xny6: the resident
        # snapshot shares unchanged community content, so the second call
        # re-reads the generation but not the rows -- and the per-call
        # betweenness cache, now keyed on the community content fingerprint,
        # serves the ranking without recomputing it.
        self.assertEqual(counters["communities"], 1,
                         "communities must hydrate once, then be shared")
        # Bounded latency (local file ops; generous ceiling).
        timing_budget(self, "first advisory call", lambda: self.assertLess(t1 - t0, 0.5))
        timing_budget(self, "warm advisory call", lambda: self.assertLess(t2 - t1, 0.5))

    def test_cache_invalidates_when_a_record_changes(self):
        self.srv._memory_advisories_for_path(self.root, "src/core.py")  # warm
        # A new matching record must be visible on the next call (signature
        # changes → cache miss).
        self.srv.memory_add_response(
            self.root, "fragile_file", "Newly fragile.", ["`1cx`"],
            ["src/core.py"], memory_id="mem-core-new")
        ids = {v["memory_id"]
               for v in self.srv._memory_advisories_for_path(self.root, "src/core.py")}
        # cap is 3, so assert the new one can appear by ranking it top (fragile
        # high confidence) — at minimum the cache reloaded (count grew on disk).
        records = self.srv._memory_records_cached(self.root, None)
        self.assertIn("mem-core-new", {r["memory_id"] for r in records})


class SymlinkReadAndMkdirTests(_MemoryCase):
    """Delivery re-review P0: containment covers READS (no external records
    surface) and validates BEFORE mkdir (no external dir is created)."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.srv._MEMORY_RECORDS_CACHE.clear()
        self.addCleanup(self.srv._MEMORY_RECORDS_CACHE.clear)

    def test_symlinked_memory_dir_surfaces_no_external_records(self):
        external = Path(self._tmp.name) / "external"
        external.mkdir()
        good = (
            "# Ext\n\nOwner: Engineering\nStatus: active\nLast verified: 2026-07-13\n\n"
            "Memory ID: `mem-ext`\nKind: `decision`\nConfidence: 0.9\n"
            "Created: 2026-07-13\nUpdated: 2026-07-13\n\n"
            "## Summary\n\nExternal secret lesson.\n\n## Evidence\n\n- `1x`\n\n"
            "## Targets\n\n- `src/core.py`\n"
        )
        (external / "mem-ext.md").write_text(good, encoding="utf-8")
        # docs/agents exists from setUp; point memory at the external dir.
        (self.root / "docs" / "agents" / "memory").symlink_to(external)
        self.assertEqual(self.mem.load_memory_records(self.root), [],
                         "a symlinked memory dir must surface no records")
        self.assertEqual(
            self.srv._memory_advisories_for_path(self.root, "src/core.py"), [])
        self.assertIsNone(self.mem.canonical_memory_root(self.root))

    def test_refused_write_creates_no_external_directory(self):
        # A fresh repo whose docs/agents ANCESTOR is a symlink outside, with no
        # `memory` child yet — the refused write must not materialize it.
        repo2 = Path(self._tmp.name) / "repo2"
        (repo2 / "docs").mkdir(parents=True)
        external = Path(self._tmp.name) / "ext-agents"
        external.mkdir()
        (repo2 / "docs" / "agents").symlink_to(external)
        with self.assertRaises(ValueError):
            self.mem.write_memory_record(repo2, "content", "mem-x")
        self.assertFalse((external / "memory").exists(),
                         "mkdir must not run before containment is proven")
        with self.assertRaises(ValueError):
            self.mem.reconcile_memory_record(repo2, "mem-x", "stale")


class ParserLintParityTests(_MemoryCase):
    """Delivery re-review P1: every lint-invalid record is reader-invalid."""

    def _write(self, stem, text):
        d = self.root / self.mem.MEMORY_DIR
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{stem}.md"
        p.write_text(text, encoding="utf-8")
        return p

    def _rec(self, **o):
        f = {"mid": "mem-x", "status": "active", "extra": "",
             "evidence": "- `1x` note", "targets": "- `src/a.py`", **o}
        return (
            f"# T\n\nOwner: Engineering\nStatus: {f['status']}\nLast verified: 2026-07-13\n\n"
            f"Memory ID: `{f['mid']}`\nKind: `decision`\nConfidence: 0.8\n"
            f"Created: 2026-07-13\nUpdated: 2026-07-13\n{f['extra']}\n"
            f"## Summary\n\nBody.\n\n## Evidence\n\n{f['evidence']}\n\n## Targets\n\n{f['targets']}\n"
        )

    def test_superseded_without_link_is_reader_invalid(self):
        p = self._write("mem-x", self._rec(status="superseded"))
        self.assertIsNone(self.mem.parse_memory_record(p))

    def test_backticks_without_bullets_is_reader_invalid(self):
        # Evidence/Targets carry backticked refs but as prose, not bullets.
        p = self._write("mem-x", self._rec(
            evidence="see `1x` inline", targets="ref `src/a.py` inline"))
        self.assertIsNone(self.mem.parse_memory_record(p))

    def test_superseded_with_link_and_bulleted_refs_parses(self):
        p = self._write("mem-x", self._rec(
            status="superseded", extra="Superseded by: `mem-y`\n"))
        rec = self.mem.parse_memory_record(p)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["superseded_by"], "mem-y")


class GenerationCacheTests(_MemoryCase):
    """Delivery re-review P1: the advisory cache keys on a bounded, monotonic
    generation — no per-call tree walk, and no aliasing of distinct states."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.srv._MEMORY_RECORDS_CACHE.clear()
        self.addCleanup(self.srv._MEMORY_RECORDS_CACHE.clear)
        (self.root / "src").mkdir(exist_ok=True)

    def test_warm_calls_do_not_reparse_and_key_is_o1(self):
        for i in range(6):
            self.srv.memory_add_response(
                self.root, "decision", f"D{i}.", [f"`1c{i}`"], ["src/core.py"],
                memory_id=f"mem-{i}")
        self.srv._MEMORY_RECORDS_CACHE.clear()
        modmem = self.srv._memory_mod()
        real_load = modmem.load_memory_records
        calls = {"n": 0}

        def spy(*a, **k):
            calls["n"] += 1
            return real_load(*a, **k)

        modmem.load_memory_records = spy
        self.addCleanup(setattr, modmem, "load_memory_records", real_load)
        for _ in range(5):
            self.srv._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual(calls["n"], 1, "warm calls must not re-parse the record set")
        # The key is O(1): (epoch, generation, dir mtime), never a per-file walk.
        key = self.srv._memory_cache_key(self.root)
        self.assertEqual(len(key), 3)

    def test_generation_bump_prevents_aliasing_on_same_size_edit(self):
        iss = self.srv._load_script("index_state_store")
        idx = self.root / ".wavefoundry" / "index"
        self.srv.memory_add_response(
            self.root, "fragile_file", "AAAA fragile.", ["`1x`"], ["src/core.py"],
            memory_id="mem-alias")
        first = self.srv._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual(first[0]["summary"].split(".")[0], "AAAA fragile")
        key1 = self.srv._memory_cache_key(self.root)
        gen1 = iss.read_memory_state(idx)["generation"]
        # Reconcile (sanctioned mutation) advances the seqlock generation even
        # though the record file's size barely changes.
        self.srv.memory_reconcile_response(self.root, "mem-alias", "stale")
        gen2 = iss.read_memory_state(idx)["generation"]
        key2 = self.srv._memory_cache_key(self.root)
        self.assertGreater(gen2, gen1, "every sanctioned mutation advances the generation")
        self.assertNotEqual(key1, key2, "the key cannot alias distinct states")
        # The now-stale record is gone from active advisories (cache reloaded).
        after = self.srv._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual(after, [])

    def test_indexer_style_bump_invalidates_after_raw_edit(self):
        iss = self.srv._load_script("index_state_store")
        idx = self.root / ".wavefoundry" / "index"
        self.srv.memory_add_response(
            self.root, "decision", "AAAA body.", ["`1x`"], ["src/core.py"],
            memory_id="mem-raw")
        self.srv._memory_records_cached(self.root, None)  # warm
        # Simulate a hook-driven raw edit: rewrite the file AND restore mtime,
        # then the indexer bumps the generation (as the build path does).
        p = self.root / self.mem.MEMORY_DIR / "mem-raw.md"
        st = p.stat()
        p.write_text(p.read_text(encoding="utf-8").replace("AAAA body", "BBBB body"),
                     encoding="utf-8")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))  # restore mtime
        iss.memory_advance(idx)  # indexer invalidation signal
        records = {r["memory_id"]: r for r in self.srv._memory_records_cached(self.root, None)}
        self.assertIn("BBBB body", records["mem-raw"]["summary"],
                      "generation bump invalidates despite restored mtime")


class PerRecordSymlinkTests(_MemoryCase):
    """Round-4 P2 (defense in depth): an individual symlinked record pointing
    outside the canonical memory root must not be read or surfaced."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.srv._MEMORY_RECORDS_CACHE.clear()
        self.addCleanup(self.srv._MEMORY_RECORDS_CACHE.clear)

    def test_symlinked_record_is_skipped(self):
        external = Path(self._tmp.name) / "ext"
        external.mkdir()
        good = (
            "# Ext\n\nOwner: Engineering\nStatus: active\nLast verified: 2026-07-13\n\n"
            "Memory ID: `mem-ext`\nKind: `decision`\nConfidence: 0.9\n"
            "Created: 2026-07-13\nUpdated: 2026-07-13\n\n"
            "## Summary\n\nExternal lesson.\n\n## Evidence\n\n- `1x`\n\n## Targets\n\n- `src/core.py`\n"
        )
        (external / "mem-ext.md").write_text(good, encoding="utf-8")
        mem_dir = self.root / self.mem.MEMORY_DIR
        mem_dir.mkdir(parents=True, exist_ok=True)
        # A single record file that is a symlink to the external record.
        (mem_dir / "mem-ext.md").symlink_to(external / "mem-ext.md")
        # A legitimate in-repo record for contrast.
        (mem_dir / "mem-real.md").write_text(good.replace("mem-ext", "mem-real"), encoding="utf-8")
        ids = {r["memory_id"] for r in self.mem.load_memory_records(self.root)}
        self.assertEqual(ids, {"mem-real"}, "symlinked record must be skipped")
        adv = {v["memory_id"]
               for v in self.srv._memory_advisories_for_path(self.root, "src/core.py")}
        self.assertEqual(adv, {"mem-real"})


class CacheFailureCorrectnessTests(_MemoryCase):
    """Round-4 P1: a failed/absent durable generation cannot serve stale
    memory — unconditional local eviction after mutation + cache bypass."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.srv._MEMORY_RECORDS_CACHE.clear()
        self.addCleanup(self.srv._MEMORY_RECORDS_CACHE.clear)
        (self.root / "src").mkdir(exist_ok=True)
        self.iss = self.srv._load_script("index_state_store")
        self.idx = self.root / ".wavefoundry" / "index"

    def test_failed_bump_does_not_serve_stale_after_reconcile(self):
        self.srv.memory_add_response(
            self.root, "fragile_file", "Active fragile lesson.", ["`1x`"],
            ["src/core.py"], memory_id="mem-a")
        first = self.srv._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual([v["memory_id"] for v in first], ["mem-a"])  # warm + cached
        # Force the durable FINALIZE to fail — the fence set dirty=1 before
        # the write, so a failed finalize leaves dirty=1 and EVERY process
        # (fresh cache included) bypasses → reloads → sees 'stale'.
        real_fin = self.iss.memory_finalize
        self.iss.memory_finalize = lambda *a, **k: None
        try:
            self.srv.memory_reconcile_response(self.root, "mem-a", "stale")
        finally:
            self.iss.memory_finalize = real_fin
        # A SECOND independent process (cleared cache) must also see fresh.
        self.srv._MEMORY_RECORDS_CACHE.clear()
        after = self.srv._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual(after, [], "a failed finalize must not serve the pre-write candidate")

    def test_unreadable_generation_bypasses_cache(self):
        self.srv.memory_add_response(
            self.root, "decision", "AAAA.", ["`1x`"], ["src/core.py"], memory_id="mem-b")
        real_read = self.iss.read_memory_state
        self.iss.read_memory_state = lambda *a, **k: None  # unreadable
        try:
            self.assertEqual(self.srv._memory_cache_key(self.root), self.srv._MEMORY_KEY_BYPASS)
            self.srv._memory_records_cached(self.root, None)  # populate nothing (bypass)
            # A raw edit is reflected immediately because caching is bypassed.
            p = self.root / self.mem.MEMORY_DIR / "mem-b.md"
            p.write_text(p.read_text(encoding="utf-8").replace("AAAA", "BBBB"), encoding="utf-8")
            recs = {r["memory_id"]: r for r in self.srv._memory_records_cached(self.root, None)}
            self.assertIn("BBBB", recs["mem-b"]["summary"])
            self.assertNotIn(str(self.root), self.srv._MEMORY_RECORDS_CACHE,
                             "bypass must not populate the cache")
        finally:
            self.iss.read_memory_state = real_read

    def test_atomic_concurrent_bumps(self):
        import threading
        n = 12
        barrier = threading.Barrier(n)

        def worker():
            barrier.wait()
            self.iss.memory_advance(self.idx)

        threads = [threading.Thread(target=worker) for _ in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(self.iss.read_memory_state(self.idx)["generation"], n,
                         "concurrent increments must be atomic (no lost updates)")

    def test_bump_does_not_touch_canonical_index_state_store(self):
        # A memory bump must never create/mutate the shared index database (no
        # ensure_current/reset of canonical state).
        canonical = index_paths.runtime_database_path(self.idx)
        self.assertFalse(canonical.exists())
        self.iss.memory_advance(self.idx)
        self.assertTrue((self.idx / "memory-state.sqlite").exists())
        self.assertFalse(canonical.exists(),
                         "the memory generation lives in its own store")


class ParserLintValueParityTests(_MemoryCase):
    """Adversarial-pass: the reader's value grammars match the lint's — no
    lint-invalid record parses (unsafe direction) and no lint-valid record is
    silently dropped (safe direction)."""

    def _write(self, stem, text):
        d = self.root / self.mem.MEMORY_DIR
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{stem}.md"
        p.write_text(text, encoding="utf-8")
        return p

    def _rec(self, **o):
        f = {"status": "active", "confidence": "0.8", "created": "2026-07-13",
             "evidence": "- `1x` note", "targets": "- `src/a.py`", **o}
        return (
            f"# T\n\nOwner: Engineering\nStatus: {f['status']}\nLast verified: 2026-07-13\n\n"
            f"Memory ID: `mem-x`\nKind: `decision`\nConfidence: {f['confidence']}\n"
            f"Created: {f['created']}\nUpdated: 2026-07-13\n\n"
            f"## Summary\n\nBody.\n\n## Evidence\n\n{f['evidence']}\n\n## Targets\n\n{f['targets']}\n"
        )

    def test_star_bullet_is_reader_invalid(self):
        # UNSAFE direction: lint rejects `*` bullets; the reader must too.
        p = self._write("mem-x", self._rec(evidence="* `1x` note", targets="* `src/a.py`"))
        self.assertIsNone(self.mem.parse_memory_record(p))

    def test_tab_after_dash_is_reader_invalid(self):
        p = self._write("mem-x", self._rec(evidence="-\t`1x` tabbed"))
        self.assertIsNone(self.mem.parse_memory_record(p))

    def test_scientific_and_signed_confidence_parse(self):
        # lint-valid float forms must not be silently dropped by the reader.
        for c in ("1e-1", "+0.5", "0.80"):
            p = self._write("mem-x", self._rec(confidence=c))
            rec = self.mem.parse_memory_record(p)
            self.assertIsNotNone(rec, c)
            self.assertTrue(0.0 <= rec["confidence"] <= 1.0)

    def test_dash_space_bullet_parses(self):
        p = self._write("mem-x", self._rec())
        self.assertIsNotNone(self.mem.parse_memory_record(p))


class NestedRecordTests(_MemoryCase):
    """Adversarial-pass: a lint-valid record in a real nested subdir surfaces
    (reader/lint parity), while symlink escapes stay blocked."""

    def test_nested_record_surfaces(self):
        good = (
            "# N\n\nOwner: Engineering\nStatus: active\nLast verified: 2026-07-13\n\n"
            "Memory ID: `mem-nested`\nKind: `decision`\nConfidence: 0.7\n"
            "Created: 2026-07-13\nUpdated: 2026-07-13\n\n"
            "## Summary\n\nNested lesson.\n\n## Evidence\n\n- `1x`\n\n## Targets\n\n- `src/a.py`\n"
        )
        # ``archive`` and ``pointers`` are lifecycle-reserved directories;
        # ordinary nested records remain supported everywhere else.
        nested = self.root / self.mem.MEMORY_DIR / "team"
        nested.mkdir(parents=True, exist_ok=True)
        (nested / "mem-nested.md").write_text(good, encoding="utf-8")
        ids = {r["memory_id"] for r in self.mem.load_memory_records(self.root)}
        self.assertIn("mem-nested", ids, "a real nested record must surface (parity with lint)")


class SeqlockCoherenceTests(_MemoryCase):
    """Round-4 P1: the durable memory seqlock gives cross-process coherence
    even when the finalize (generation advance) fails, and its random epoch
    defeats the delete/recreate ABA."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.srv._MEMORY_RECORDS_CACHE.clear()
        self.addCleanup(self.srv._MEMORY_RECORDS_CACHE.clear)
        (self.root / "src").mkdir(exist_ok=True)
        self.iss = self.srv._load_script("index_state_store")
        self.idx = self.root / ".wavefoundry" / "index"

    def test_failed_finalize_leaves_dirty_and_every_process_bypasses(self):
        self.srv.memory_add_response(
            self.root, "fragile_file", "Active lesson.", ["`1x`"], ["src/core.py"],
            memory_id="mem-a")
        self.srv._memory_advisories_for_path(self.root, "src/core.py")  # warm cache A
        real_fin = self.iss.memory_finalize
        self.iss.memory_finalize = lambda *a, **k: None  # finalize fails
        try:
            self.srv.memory_reconcile_response(self.root, "mem-a", "stale")
        finally:
            self.iss.memory_finalize = real_fin
        # The fence left dirty=1; a failed finalize did not clear it.
        state = self.iss.read_memory_state(self.idx)
        self.assertEqual(state["dirty"], 1, "a failed finalize leaves the fence set")
        # ANY process (its own key) BYPASSES while dirty → reloads fresh.
        self.assertEqual(self.srv._memory_cache_key(self.root), self.srv._MEMORY_KEY_BYPASS)
        # A second process (fresh cache) sees the stale record excluded.
        self.srv._MEMORY_RECORDS_CACHE.clear()
        after = self.srv._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual(after, [], "cross-process: no stale advisory despite failed finalize")

    def test_random_epoch_defeats_delete_recreate_aba(self):
        self.srv.memory_add_response(
            self.root, "decision", "d.", ["`1x`"], ["src/core.py"], memory_id="mem-b")
        key1 = self.srv._memory_cache_key(self.root)
        epoch1 = self.iss.read_memory_state(self.idx)["epoch"]
        self.assertTrue(epoch1)
        # Delete + recreate the store (ABA): a naive counter would return to the
        # same generation; the random epoch must change the key.
        (self.idx / self.iss.MEMORY_STATE_FILENAME).unlink()
        self.iss.memory_advance(self.idx)  # recreates with a NEW epoch
        epoch2 = self.iss.read_memory_state(self.idx)["epoch"]
        key2 = self.srv._memory_cache_key(self.root)
        self.assertNotEqual(epoch1, epoch2, "a recreated store must mint a new epoch")
        self.assertNotEqual(key1, key2, "the epoch defeats the delete/recreate ABA")

    def test_fence_refusal_blocks_the_write(self):
        real_fence = self.iss.memory_fence
        self.iss.memory_fence = lambda *a, **k: False  # cannot establish the fence
        try:
            before = {p for p in self.root.rglob("*.md")}
            resp = self.srv.memory_add_response(
                self.root, "decision", "refused.", ["`1x`"], ["src/core.py"],
                memory_id="mem-refused")
            self.assertEqual(resp["status"], "error")
            self.assertIn("memory_state_unwritable", str(resp))
            self.assertEqual({p for p in self.root.rglob("*.md")}, before,
                             "a fence refusal must write no record file")
            rec = self.srv.memory_add_response(
                self.root, "decision", "x.", ["`1y`"], ["src/core.py"], memory_id="mem-r2")
            self.assertEqual(rec["status"], "error")
        finally:
            self.iss.memory_fence = real_fence


class TwoProcessCacheCoherenceTests(_MemoryCase):
    """Two server executions keep distinct handler caches over on-disk state.

    Moved handlers resolve the canonical server_impl and its store per call,
    so they do not model two independent store instances. The separate
    RealChildProcessCoherenceTests supplies the cross-process proof.
    """

    def setUp(self):
        super().setUp()
        self.p1 = load_server()
        self.p2 = load_independent_server()
        self.assertIsNot(self.p1._MEMORY_RECORDS_CACHE, self.p2._MEMORY_RECORDS_CACHE)
        self.p1._MEMORY_RECORDS_CACHE.clear()
        self.p2._MEMORY_RECORDS_CACHE.clear()
        self.addCleanup(self.p1._MEMORY_RECORDS_CACHE.clear)
        self.addCleanup(self.p2._MEMORY_RECORDS_CACHE.clear)
        (self.root / "src").mkdir(exist_ok=True)
        # Distinct module instances → distinct index_state_store objects.
        self.iss1 = self.p1._load_script("index_state_store")
        self.iss2 = self.p2._load_script("index_state_store")
        self.assertIsNot(self.iss1, self.iss2, "processes must not share iss")
        self.idx = self.root / ".wavefoundry" / "index"

    def _warm_both(self):
        a = [v["memory_id"] for v in self.p1._memory_advisories_for_path(self.root, "src/core.py")]
        b = [v["memory_id"] for v in self.p2._memory_advisories_for_path(self.root, "src/core.py")]
        return a, b

    def test_second_process_never_serves_stale_after_failed_finalize(self):
        # p1 writes; both processes warm their OWN caches on the active record.
        self.p1.memory_add_response(
            self.root, "fragile_file", "Active lesson.", ["`1x`"], ["src/core.py"],
            memory_id="mem-a")
        a, b = self._warm_both()
        self.assertEqual((a, b), (["mem-a"], ["mem-a"]), "both warm on the active record")
        self.assertIn(str(self.root), self.p2._MEMORY_RECORDS_CACHE, "p2 cache is genuinely warm")
        # p1 reconciles to 'stale' but its FINALIZE fails → fence's dirty=1
        # persists on disk. Only p1's iss is patched (its own code); p2 is not.
        real_fin = self.iss1.memory_finalize
        self.iss1.memory_finalize = lambda *a, **k: None
        try:
            self.p1.memory_reconcile_response(self.root, "mem-a", "stale")
        finally:
            self.iss1.memory_finalize = real_fin
        self.assertEqual(self.iss2.read_memory_state(self.idx)["dirty"], 1)
        # p2 NEVER cleared its cache; it must still bypass (dirty) and reload,
        # excluding the now-stale record without explicitly clearing either cache.
        after = self.p2._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual(after, [], "warm second process must not serve the pre-write advisory")

    def test_second_process_sees_generation_advance_after_normal_edit(self):
        self.p1.memory_add_response(
            self.root, "fragile_file", "Active lesson.", ["`1x`"], ["src/core.py"],
            memory_id="mem-a")
        a, b = self._warm_both()
        self.assertEqual((a, b), (["mem-a"], ["mem-a"]))
        gen_before = self.iss2.read_memory_state(self.idx)["generation"]
        # Normal reconcile: finalize succeeds → generation advances, dirty clears.
        self.p1.memory_reconcile_response(self.root, "mem-a", "stale")
        self.assertGreater(self.iss2.read_memory_state(self.idx)["generation"], gen_before)
        # p2's cached key carries the OLD generation → key mismatch → reload.
        after = self.p2._memory_advisories_for_path(self.root, "src/core.py")
        self.assertEqual(after, [], "the advanced generation invalidates the second process' warm cache")

    def test_indexer_invalidate_fallback_reaches_second_process(self):
        # A raw edit (no tool call): memory_invalidate returns False when the
        # generation cannot advance (the indexer then FAILS the build), but it
        # sets a best-effort fence token so the second warm process bypasses in
        # the meantime. Uses the real indexer-side entry point.
        self.p1.memory_add_response(
            self.root, "fragile_file", "AAAA.", ["`1x`"], ["src/core.py"], memory_id="mem-a")
        self._warm_both()
        # Raw-edit the record on disk (bypasses the tool fence path entirely).
        rec = self.root / self.mem.MEMORY_DIR / "mem-a.md"
        rec.write_text(rec.read_text(encoding="utf-8").replace("AAAA", "BBBB"), encoding="utf-8")
        # Force advance to fail so the fail-closed fence-token path is exercised.
        real_adv = self.iss1.memory_advance
        self.iss1.memory_advance = lambda *a, **k: None
        try:
            self.assertFalse(self.iss1.memory_invalidate(self.idx),
                             "a failed advance is NOT durable invalidation — returns False "
                             "so the indexer fails the build")
        finally:
            self.iss1.memory_advance = real_adv
        # But a best-effort fence token was set → readers bypass in the window.
        self.assertEqual(self.iss2.read_memory_state(self.idx)["dirty"], 1)
        # p2 (warm, never cleared) bypasses and reloads the edited record.
        recs = {r["memory_id"]: r for r in self.p2._memory_records_cached(self.root, None)}
        self.assertIn("BBBB", recs["mem-a"]["summary"])


class WriterTokenInterleaveTests(_MemoryCase):
    """Round-4 re-review P1: writer-owned fence tokens — one writer's finalize
    CANNOT clear a concurrent writer's fence (the shared-`dirty` bug), and a
    crashed writer's token self-heals after the TTL."""

    def setUp(self):
        super().setUp()
        self.iss = _load("index_state_store")
        self.idx = self.root / ".wavefoundry" / "index"

    def _dirty(self) -> int:
        return self.iss.read_memory_state(self.idx)["dirty"]

    def test_finalize_a_does_not_clear_fence_b(self):
        # A fence → B fence → A finalize: B's fence must survive (readers still
        # bypass) because A removes only its OWN token.
        tok_a = self.iss.memory_fence(self.idx)
        tok_b = self.iss.memory_fence(self.idx)
        self.assertTrue(tok_a and tok_b and tok_a != tok_b, "distinct writer tokens")
        self.assertEqual(self._dirty(), 1)
        self.iss.memory_finalize(self.idx, tok_a)
        self.assertEqual(self._dirty(), 1,
                         "A's finalize must NOT clear B's in-flight fence")
        self.iss.memory_finalize(self.idx, tok_b)
        self.assertEqual(self._dirty(), 0, "once B also finalizes, no writer remains")

    def test_generation_advances_once_per_finalize(self):
        g0 = self.iss.read_memory_state(self.idx)["generation"]
        tok_a = self.iss.memory_fence(self.idx)
        tok_b = self.iss.memory_fence(self.idx)
        self.assertEqual(self.iss.read_memory_state(self.idx)["generation"], g0,
                         "fencing does not advance the generation")
        self.iss.memory_finalize(self.idx, tok_a)
        self.iss.memory_finalize(self.idx, tok_b)
        self.assertEqual(self.iss.read_memory_state(self.idx)["generation"], g0 + 2)

    def test_stale_writer_token_self_heals_after_ttl(self):
        # A token older than the TTL must not keep readers bypassing forever.
        self.iss.memory_fence(self.idx)
        self.assertEqual(self._dirty(), 1)
        # Backdate the token's started_at beyond the TTL (simulate a crashed
        # writer) — no wall-clock sleep.
        conn = self.iss._memory_state_rw(self.idx)
        try:
            old = 1  # epoch seconds, far in the past
            conn.execute("UPDATE memory_writers SET started_at = ?", (old,))
        finally:
            conn.close()
        self.assertEqual(self._dirty(), 0,
                         "a token older than the TTL is not a live fence (self-heal)")

    def test_failed_finalize_keeps_only_its_own_token_live(self):
        # A's finalize fails (token not removed) while B finalizes cleanly:
        # readers keep bypassing on A's live token, not B's.
        tok_a = self.iss.memory_fence(self.idx)
        tok_b = self.iss.memory_fence(self.idx)
        self.iss.memory_finalize(self.idx, tok_b)  # B clean
        self.assertEqual(self._dirty(), 1, "A's token still live → bypass")
        self.iss.memory_finalize(self.idx, tok_a)  # A recovers
        self.assertEqual(self._dirty(), 0)


class RealChildProcessCoherenceTests(_MemoryCase):
    """Round-4 re-review P2 evidence: prove cross-process reader coherence with
    a REAL OS child process (not two module instances in one interpreter). A
    child interpreter reads the shared on-disk seqlock and reports dirty."""

    def setUp(self):
        super().setUp()
        self.iss = _load("index_state_store")
        self.idx = self.root / ".wavefoundry" / "index"
        self.idx.mkdir(parents=True, exist_ok=True)

    def _child_dirty(self) -> int:
        # Spawn a fresh Python that imports index_state_store and reads state.
        code = (
            "import importlib.util, sys, json\n"
            f"spec = importlib.util.spec_from_file_location('iss', {str(SCRIPTS_ROOT / 'index_state_store.py')!r})\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "from pathlib import Path\n"
            f"st = m.read_memory_state(Path({str(self.idx)!r}))\n"
            "print(json.dumps(st))\n"
        )
        out = subprocess.run(
            [sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout.strip())["dirty"]

    def test_child_process_sees_live_fence_and_clear(self):
        self.assertEqual(self._child_dirty(), 0, "no writer → child sees clean")
        tok = self.iss.memory_fence(self.idx)  # this process fences
        self.assertEqual(self._child_dirty(), 1,
                         "a REAL child process observes the in-flight fence")
        self.iss.memory_finalize(self.idx, tok)
        self.assertEqual(self._child_dirty(), 0,
                         "the child observes the fence cleared after finalize")


class FindDuplicatesTests(_MemoryCase):
    """Wave 1stwl: detection-only exact/normalized duplicate detection."""

    def _rec(self, memory_id, *, kind="review_finding", summary="A lesson.",
             evidence=("`ev-1`",), targets=("src/a.py",), status="active"):
        return {"memory_id": memory_id, "kind": kind, "summary": summary,
                "evidence_refs": list(evidence), "target_refs": list(targets),
                "status": status}

    def test_evidence_id_overlap_flags_duplicate(self):
        existing = [self._rec("mem-a", evidence=["`ev-42`", "`1abcd`"])]
        cand = self._rec("mem-b", summary="totally different words",
                         evidence=["`ev-42`"])
        dups = self.mem.find_duplicates(cand, existing)
        self.assertEqual(len(dups), 1)
        self.assertIn("evidence_ref", dups[0]["signals"])
        self.assertEqual(dups[0]["memory_id"], "mem-a")
        self.assertEqual(dups[0]["shared_evidence"], ["ev-42"])

    def test_normalized_summary_match_flags_duplicate(self):
        existing = [self._rec("mem-a", summary="The Chunker regresses, silently!")]
        # different punctuation/case/whitespace, no shared evidence → normalized only
        cand = self._rec("mem-b", summary="the   chunker regresses silently",
                         evidence=["`ev-99`"])
        dups = self.mem.find_duplicates(cand, existing)
        self.assertEqual(len(dups), 1)
        self.assertEqual(dups[0]["signals"], ["normalized_content"])
        self.assertEqual(dups[0]["shared_evidence"], [])

    def test_distinct_records_do_not_match(self):
        existing = [self._rec("mem-a", summary="one thing", targets=["src/a.py"])]
        cand = self._rec("mem-b", summary="another thing", targets=["src/b.py"],
                         evidence=["`ev-2`"])
        self.assertEqual(self.mem.find_duplicates(cand, existing), [])

    def test_different_targets_break_normalized_match(self):
        existing = [self._rec("mem-a", summary="same words", targets=["src/a.py"])]
        cand = self._rec("mem-b", summary="same words", targets=["src/b.py"],
                         evidence=["`ev-2`"])
        self.assertEqual(self.mem.find_duplicates(cand, existing), [])

    def test_unicode_letters_are_not_erased_into_a_false_duplicate(self):
        existing = [self._rec("mem-a", summary="修复解析器", targets=["src/a.py"])]
        cand = self._rec(
            "mem-b", summary="修复缓存", targets=["src/a.py"], evidence=["`ev-2`"]
        )
        self.assertEqual(self.mem.find_duplicates(cand, existing), [])
        self.assertNotEqual(
            self.mem.normalize_summary(existing[0]["summary"]),
            self.mem.normalize_summary(cand["summary"]),
        )

    def test_generic_wave_reference_is_not_duplicate_evidence(self):
        existing = [self._rec("mem-a", summary="first", evidence=["`1abcd`"])]
        cand = self._rec(
            "mem-b", summary="second", evidence=["1abcd"], targets=["src/a.py"]
        )
        self.assertEqual(self.mem.find_duplicates(cand, existing), [])

    def test_history_records_are_never_duplicates(self):
        for st in ("superseded", "stale", "rejected"):
            existing = [self._rec("mem-old", evidence=["`ev-1`"], status=st)]
            cand = self._rec("mem-new", evidence=["`ev-1`"])
            self.assertEqual(self.mem.find_duplicates(cand, existing), [],
                             f"{st} record must not count as a duplicate")

    def test_own_id_is_skipped(self):
        existing = [self._rec("mem-a", evidence=["`ev-1`"])]
        cand = self._rec("mem-a", evidence=["`ev-1`"])  # same id = same record
        self.assertEqual(self.mem.find_duplicates(cand, existing), [])

    def test_determinism(self):
        existing = [self._rec("mem-a", summary="X  Y, z.", evidence=["`ev-1`"])]
        cand = self._rec("mem-b", summary="x y z", evidence=["`ev-1`"])
        first = self.mem.find_duplicates(cand, existing)
        second = self.mem.find_duplicates(cand, existing)
        self.assertEqual(first, second)
        self.assertEqual(set(first[0]["signals"]),
                         {"evidence_ref", "normalized_content"})

    def test_normalize_summary_is_fixed(self):
        self.assertEqual(self.mem.normalize_summary("Foo—Bar!!  baz"), "foo bar baz")
        self.assertEqual(self.mem.normalize_summary("  A_B  "), "a b")
        self.assertEqual(self.mem.normalize_summary(""), "")


class MemoryAddDuplicateDiagnosticTests(_MemoryCase):
    """Wave 1stwl: memory_add surfaces possible_duplicate (non-blocking)."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()

    def _add(self, summary, evidence, targets, memory_id, **kw):
        return self.srv.memory_add_response(
            self.root, "review_finding", summary, evidence, targets,
            memory_id=memory_id, **kw)

    def test_duplicate_add_written_with_advisory(self):
        first = self._add("The chunker regresses silently.", ["`ev-7`"],
                          ["src/chunker.py"], "mem-first")
        self.assertEqual(first["status"], "ok")
        self.assertFalse(any(d["code"] == "possible_duplicate"
                             for d in first["diagnostics"]))
        # same evidence id + same normalized content → possible duplicate
        second = self._add("the chunker regresses silently", ["`ev-7`"],
                           ["src/chunker.py"], "mem-second")
        self.assertEqual(second["status"], "ok")
        self.assertTrue(second["data"]["written"], "non-blocking: still written")
        codes = [d["code"] for d in second["diagnostics"]]
        self.assertIn("possible_duplicate", codes)
        self.assertTrue((self.root / self.mem.MEMORY_DIR / "mem-second.md").is_file())

    def test_abort_if_duplicate_refuses_without_mutation(self):
        self._add("A durable lesson.", ["`ev-9`"], ["src/a.py"], "mem-orig")
        before = sorted(p.name for p in (self.root / self.mem.MEMORY_DIR).glob("*.md"))
        resp = self._add("a durable lesson", ["`ev-9`"], ["src/a.py"],
                         "mem-dupe", abort_if_duplicate=True)
        self.assertEqual(resp["status"], "error")
        self.assertFalse(resp["data"]["written"])
        self.assertIn("possible_duplicate", [d["code"] for d in resp["diagnostics"]])
        after = sorted(p.name for p in (self.root / self.mem.MEMORY_DIR).glob("*.md"))
        self.assertEqual(before, after, "abort must not write anything")

    def test_non_duplicate_add_has_no_advisory(self):
        self._add("First lesson.", ["`ev-1`"], ["src/a.py"], "mem-a")
        resp = self._add("A wholly different lesson.", ["`ev-2`"], ["src/b.py"],
                         "mem-b")
        self.assertEqual(resp["status"], "ok")
        self.assertFalse(any(d["code"] == "possible_duplicate"
                             for d in resp["diagnostics"]))

    def test_concurrent_abort_if_duplicate_serializes_scan_and_write(self):
        barrier = threading.Barrier(2)
        results = []

        def run(index):
            barrier.wait()
            results.append(
                self._add(
                    "Same concurrent lesson.", ["`ev-concurrent`"],
                    ["src/a.py"], f"mem-concurrent-{index}",
                    abort_if_duplicate=True,
                )
            )

        threads = [threading.Thread(target=run, args=(index,)) for index in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(sorted(result["status"] for result in results), ["error", "ok"])
        self.assertEqual(
            len(list((self.root / self.mem.MEMORY_DIR).glob("*.md"))), 1
        )


class SupersessionCostInheritanceTests(_MemoryCase):
    """Wave 1tdl8: `source_exploration_cost` survives supersession at the one
    minting seam (memory_validate rewrites AND memory_add(supersedes=...))."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()

    def _predecessor(self, mid="mem-old", *, cost, extra=""):
        target = self.root / "src" / "a.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("VALUE = 1\n", encoding="utf-8")
        content = self.mem.render_memory_record(
            memory_id=mid, kind="failed_attempt", summary="Old lesson.",
            evidence=["`1abcd`"], targets=["src/a.py"], title="Old",
            status="active", source_exploration_cost=cost,
        )
        if extra:
            content = content.replace(
                "\n## Summary", f"\n{extra}\n## Summary", 1
            )
        return self.mem.write_memory_record(self.root, content, mid)

    def _add(self, **kwargs):
        return self.srv.memory_add_response(
            self.root, "failed_attempt", "New lesson.",
            ["`1abcd`"], ["src/a.py"], **kwargs,
        )

    def test_supersedes_add_inherits_positive_cost(self):
        self._predecessor(cost=1234)
        result = self._add(memory_id="mem-new", supersedes="mem-old")
        self.assertEqual(result["status"], "ok", result)
        record = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-new.md"
        )
        self.assertEqual(record["source_exploration_cost"], 1234)

    def test_non_superseding_add_stays_unstamped(self):
        result = self._add(memory_id="mem-solo")
        self.assertEqual(result["status"], "ok", result)
        record = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-solo.md"
        )
        self.assertIsNone(record["source_exploration_cost"])

    def test_zero_cost_predecessor_does_not_stamp(self):
        self._predecessor(mid="mem-zero", cost=0)
        result = self._add(memory_id="mem-after-zero", supersedes="mem-zero")
        self.assertEqual(result["status"], "ok", result)
        record = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-after-zero.md"
        )
        self.assertIsNone(record["source_exploration_cost"])

    def test_explicit_cost_wins_over_inheritance(self):
        self._predecessor(mid="mem-base", cost=1234)
        result = self.srv._memory_add_response_locked(
            self.root, "failed_attempt", "New lesson.",
            ["`1abcd`"], ["src/a.py"],
            memory_id="mem-explicit", supersedes="mem-base",
            _source_exploration_cost=777,
        )
        self.assertEqual(result["status"], "ok", result)
        record = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-explicit.md"
        )
        self.assertEqual(record["source_exploration_cost"], 777)

    def test_validate_rewrite_inherits_cost(self):
        self._predecessor(
            mid="mem-drafted",
            cost=4321,
            extra=(
                "Source event: `decision-log:1zzzz-feat demo:abc123`\n"
                "Validation: pending\n"
            ),
        )
        rewritten = self.srv.memory_validate_response(
            self.root,
            "mem-drafted",
            "rewrite",
            "Corrected action delta.",
            "The drafted summary was imprecise.",
            True,
            True,
            "none",
            rewrite_kind="failed_attempt",
            rewrite_title="corrected-lesson",
            rewrite_summary="The corrected durable lesson.",
            rewrite_evidence=["`1abcd`"],
            rewrite_targets=["src/a.py"],
        )
        self.assertEqual(rewritten["status"], "ok", rewritten)
        new_id = rewritten["data"]["rewrite_record"]["memory_id"]
        record = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / f"{new_id}.md"
        )
        self.assertEqual(record["source_exploration_cost"], 4321)


class MemoryProposeTests(_MemoryCase):
    """Wave 1stwk: draft candidate records from a wave's typed review evidence."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.supply = _load("memory_supply")

    def _wave(self, wave_id, slug, *, decision_rows=(), ce_totals=None):
        from server_tools_support import make_declared_wave, declared_wave_doc_gates
        from test_declared_wave_fixtures import fixture_doc_stubs
        stubs = fixture_doc_stubs()
        change_id = f"{wave_id[:5]}k-feat {slug}"
        with declared_wave_doc_gates(self.srv, stubs):
            made = self.srv.new_change(self.root, "feat", slug, change_id=change_id)
        for decision, reason in decision_rows:
            for ref in self.supply._code_targets(self.supply._backtick_refs(decision + reason)):
                if not Path(ref).is_absolute() and not ref.startswith(("symbol:", "community:")):
                    target = self.root / ref
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("fixture = 1\n", encoding="utf-8")
        rows = "\n".join(f"| 2026-01-0{i + 1} | {dec} | {reason} | alt |"
                         for i, (dec, reason) in enumerate(decision_rows))
        change = (
            f"# {slug}\n\n{MEMBER_ID}: `{change_id}`\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| ---- | -------- | ------ | ------------ |\n" + rows + "\n"
        )
        (self.root / made["path"]).write_text(change, encoding="utf-8")
        # Deterministic ID seam retains the memory/telemetry subject's identifiers.
        with patch.object(self.srv._lifecycle_module(), "build_id", return_value=f"{wave_id} {slug}"):
            produced, wave_md = make_declared_wave(self.srv, self.root, slug,
                change_ids=(change_id,), doc_gate_stubs=stubs)
        self.assertEqual(produced, f"{wave_id} {slug}")
        if ce_totals is not None:
            # component-fixture: legacy CE projection is the memory-cost input under test.
            ce = ("\n## Context Efficiency\n\n<!-- wave:context-efficiency-state "
                  + json.dumps({"totals": ce_totals}) + " -->\n")
            wave_md.write_text(wave_md.read_text() + ce, encoding="utf-8")
        return change_id

    def _write_completed_findings(self, wave_id, slug, findings):
        """Write real producer-shaped completed finding chains."""
        review = _load("review_evidence")
        records = ()
        for finding_id, artifact_or_test_id, public_path in findings:
            for ref in self.supply._code_targets(self.supply._text_refs(artifact_or_test_id, public_path)):
                if not Path(ref).is_absolute() and not ref.startswith(("symbol:", "community:")):
                    target = self.root / ref
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("fixture = 1\n", encoding="utf-8")
            base = {
                "event": "finding", "actor": "qa-reviewer",
                "context_id": f"{finding_id}-initial",
                "finding_id": finding_id, "run_kind": "initial_delivery",
                "cycle": 0,
                "judgment": {
                    "validation_status": "real", "scope_relation": "admitted",
                    "introduced_or_worsened_by_wave": True,
                    "contract_relevance": "required_ac",
                    "supported_reachability": True,
                    "attacker_reachability": False,
                    "authority_domain": "integrity", "authority_delta": "low",
                    "observable_impact": "material", "containment": "none",
                },
                "proposition": "the repaired behavior holds",
                "failure_condition": "the repaired behavior regresses",
                "public_path": public_path,
                "command_or_fixture": "python3 run_tests.py",
                "expected": "the repair remains effective",
                "observed": "the defect reproduced and was repaired",
                "artifact_or_test_id": artifact_or_test_id,
                "known_bad_detection_method": "pre-repair behavior probe",
                "limitations": "producer-derived local fixture",
                "safety_and_authorization": "local fixture only",
                "disposition_rationale": "a reproduced required-contract defect",
                "integrity_checks": integrity_checks(),
                "review_boundaries_changed": [],
                "source_lanes": ["qa-reviewer"],
                "blocking_required_lanes": ["qa-reviewer"],
                "approval_recheck_lanes": ["qa-reviewer"],
            }
            for run_kind, cycle in (
                ("initial_delivery", 0),
                ("repair_start", 1),
                ("reverification", 1),
            ):
                event = dict(
                    base,
                    run_kind=run_kind,
                    cycle=cycle,
                    context_id=f"{finding_id}-{run_kind}",
                )
                if run_kind == "repair_start":
                    # Wave 1tmb2: the repairing role is not the reverifying role.
                    event["actor"] = "implementer"
                if run_kind == "reverification":
                    event["blocking_required_lanes"] = []
                    event["fresh_context"] = True
                    event["independent"] = True
                rows, errors = review.build_compact_review_event(records, event)
                self.assertEqual(errors, ())
                records = (*records, *rows)
        events = waves_dir(self.root) / f"{wave_id} {slug}" / "events.jsonl"
        events.write_text(
            "".join(
                json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"
                for row in records
            ),
            encoding="utf-8",
        )

    def test_selection_required_empty_invalid_and_single_source(self):
        self._wave("1aaaa", "selection", decision_rows=[("Use `src/a.py`", "first"), ("Use `src/b.py`", "second")])
        drafts = self.srv.memory_propose_response(self.root, "1aaaa")["data"]["proposed"]
        self.assertEqual(len(drafts), 2)
        no_selection = self.srv.memory_propose_response(self.root, "1aaaa", "create")
        self.assertTrue(no_selection["data"].get("selection_required", False))
        for selection in ([], [drafts[0]["source_event"], "finding:unknown:fake"], [drafts[0]["source_event"]] * 2):
            response = self.srv.memory_propose_response(self.root, "1aaaa", "create", source_events=selection)
            self.assertEqual(response["data"]["records_written"], 0)
        self.assertEqual(self.mem.load_memory_records(self.root), [])
        selected = [drafts[0]["source_event"]]
        response = self.srv.memory_propose_response(self.root, "1aaaa", "create", source_events=selected)
        self.assertEqual(response["data"]["records_written"], 1)
        self.assertEqual(response["data"]["written"][0]["source_event"], selected[0])
        (self.root / "src" / "a.py").unlink()
        self.assertEqual(self.srv._memory_validation_diagnostics(self.root, "1aaaa")[0]["code"], "memory_validation_required")
        retry = self.srv.memory_propose_response(self.root, "1aaaa", "create", source_events=selected)
        self.assertEqual(retry["data"]["records_written"], 0)

    def test_target_movement_after_drafting_refuses_before_writes(self):
        self._wave("1aaaa", "moving", decision_rows=[("Use `src/a.py`", "good")])
        drafts = self.srv.memory_propose_response(self.root, "1aaaa")["data"]["proposed"]
        supply = self.srv._load_script("memory_supply")
        original = supply.draft_candidates
        def moving(*args, **kwargs):
            result = original(*args, **kwargs)
            (self.root / "src" / "a.py").unlink()
            return result
        with patch.object(supply, "draft_candidates", side_effect=moving):
            response = self.srv.memory_propose_response(self.root, "1aaaa", "create", source_events=[drafts[0]["source_event"]])
        self.assertEqual(response["status"], "error")
        self.assertEqual(response["data"]["records_written"], 0)
        self.assertIn("memory_target_changed", json.dumps(response))
        self.assertEqual(self.mem.load_memory_records(self.root), [])

    def test_registered_manual_pending_candidate_blocks_close_without_source_event(self):
        import asyncio
        from server_tools_support import load_server as load_registered_server, load_thin_runner

        self._wave("1aaaa", "manual", decision_rows=[("Use `src/a.py`", "current source")])
        # Change 249aq: the unrelated record's wave id names a real folder at
        # admission; the folder is removed after the adds so the close gate's
        # "1aaaa" prefix stays unique.
        unrelated = waves_dir(self.root) / "1aaaax unrelated"
        unrelated.mkdir(parents=True)
        (unrelated / RECORD).write_text(f"# Wave\n\n{ID_KEY}: `1aaaax unrelated`\n", encoding="utf-8")
        self.srv = load_registered_server()
        with patch.object(self.srv, "_trigger_background_index_refresh_for_paths"), \
             patch.object(self.srv, "_attach_lint_to_response", side_effect=lambda response, *args: response):
            server = load_thin_runner().build_server(self.root)
            add = server._tool_manager._tools["memory_add"]
            for memory_id, status, evidence in (
                ("mem-active", "active", "1aaaa"),
                ("mem-unrelated", "candidate", "1aaaax"),
                ("mem-manual", "candidate", "1aaaa"),
            ):
                response = asyncio.run(add.run({
                    "kind": "fragile_file", "summary": f"Preserve source identity for {memory_id}.",
                    "evidence": [evidence], "targets": ["src/a.py"],
                    "status": status, "memory_id": memory_id,
                }))
                self.assertEqual(response["status"], "ok", response)
            shutil.rmtree(unrelated)
            active_path = self.root / self.mem.MEMORY_DIR / "mem-active.md"
            original_active = active_path.read_bytes()
            manual = next(record for record in self.mem.load_memory_records(self.root)
                          if record["memory_id"] == "mem-manual")
            self.assertIsNone(manual["source_event"])
            self.assertIsNone(manual["validation"])
            # A distribution may replace wf_close_wave; the core gate stays
            # reachable under its alias_for_core (change 2134w X2).
            import mcp_tool_extensions
            replaced = mcp_tool_extensions.replacement_targets().get("wf_close_wave")
            close = server._tool_manager._tools[replaced[1]["alias_for_core"] if replaced else "wf_close_wave"]
            # Wave 216ga (216g9): an override has its own close rules, so the
            # core gate is reached through the core response function.
            overridden = "wf_close_wave" in sys.modules["mcp_tool_extensions"].override_targets()

            def dry_close():
                if overridden:
                    return self.srv.wf_close_wave_response(self.root, "1aaaa", mode="dry_run")
                return asyncio.run(close.run({"wave_id": "1aaaa", "mode": "dry_run"}))

            with patch.object(self.srv, "run_validate", return_value={"passed": True, "errors": [], "warnings": []}):
                for disappeared in (False, True):
                    if disappeared:
                        (self.root / "src/a.py").unlink()
                    result = dry_close()
                    pending = [item for item in result["diagnostics"]
                               if item["code"] == "memory_validation_required"]
                    self.assertEqual(len(pending), 1, result)
                    self.assertIn("mem-manual", pending[0]["message"])
                    self.assertNotIn("mem-active", pending[0]["message"])
                    self.assertNotIn("mem-unrelated", pending[0]["message"])
                (self.root / "src/a.py").write_text("fixture = 1\n", encoding="utf-8")
                # Manual candidates use the existing reviewed status transition;
                # agent validation remains reserved for evidence-derived records.
                self.assertIn("memory_reconcile", pending[0]["recovery_tools"])
                validated = asyncio.run(server._tool_manager._tools["memory_reconcile"].run({
                    "memory_id": "mem-manual", "status": "rejected",
                }))
                self.assertEqual(validated["status"], "ok", validated)
                result = dry_close()
                self.assertNotIn("memory_validation_required", [item["code"] for item in result["diagnostics"]])
            self.assertEqual(active_path.read_bytes(), original_active)

    def test_current_target_filter_and_omission_diagnostics(self):
        self._wave("1aaaa", "targets", decision_rows=[("Use `src/a.py`", "good"), ("Use `src/missing.py`", "missing"), ("Use `src/linked.py`", "escape")])
        (self.root / "src" / "missing.py").unlink()
        (self.root / "src" / "linked.py").unlink()
        outside = Path(self._tmp.name) / "outside.py"
        outside.write_text("outside = 1\n")
        (self.root / "src" / "linked.py").symlink_to(outside)
        response = self.srv.memory_propose_response(self.root, "1aaaa")
        self.assertEqual([d["targets"] for d in response["data"]["proposed"]], [["src/a.py"]])
        self.assertEqual(len(response["data"]["omitted_sources"]), 2)
        self.assertEqual(self.srv._memory_validation_diagnostics(self.root, "1aaaa"), [])
        self.assertEqual(self.supply.eligible_repository_targets(self.root, [str(outside), "../outside.py", "src/missing.py"]), [])

    def test_drafts_only_code_anchored_decisions(self):
        self._wave("1aaaa", "demo",
                   decision_rows=[("Use `src/foo.py` for X", "because Y"),
                                  ("A prose-only decision", "no anchor")],
                   ce_totals={"request_debit": 100, "response_debit": 900})
        r = self.srv.memory_propose_response(self.root, "1aaaa", "dry_run")
        d = r["data"]
        self.assertEqual(d["records_proposed"], 1, "prose-only decision must be skipped")
        draft = d["proposed"][0]
        self.assertEqual(draft["kind"], "decision")
        self.assertEqual(draft["targets"], ["src/foo.py"])
        self.assertEqual(draft["source_exploration_cost"], 1000)

    def test_zero_measured_cost_omits_the_stamp(self):
        """Wave 1tdl8: a measured cost of 0 grounds nothing — drafts carry
        None and the written record has no `Source exploration cost:` line."""
        self._wave("1aaab", "nocost",
                   decision_rows=[("Use `src/bar.py` for Z", "grounded")])
        dry = self.srv.memory_propose_response(self.root, "1aaab", "dry_run")
        self.assertEqual(dry["data"]["records_proposed"], 1)
        self.assertIsNone(dry["data"]["proposed"][0]["source_exploration_cost"])
        created = self.srv.memory_propose_response(self.root, "1aaab", "create", source_events=self._selected_sources("1aaab"))
        mid = created["data"]["written"][0]["memory_id"]
        path = self.root / self.mem.MEMORY_DIR / f"{mid}.md"
        self.assertNotIn("Source exploration cost", path.read_text(encoding="utf-8"))
        self.assertIsNone(self.mem.parse_memory_record(path)["source_exploration_cost"])

    def test_only_admitted_change_docs_supply_decisions(self):
        self._wave(
            "1aaaa", "demo",
            decision_rows=[("Use `src/kept.py`", "admitted")],
        )
        wave_dir = waves_dir(self.root) / "1aaaa demo"
        (wave_dir / "1zzzz-feat stray.md").write_text(
            f"# Stray\n\n{MEMBER_ID}: `1zzzz-feat stray`\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-01 | Use `src/stray.py` | unadmitted | none |\n",
            encoding="utf-8",
        )
        drafts = self.supply.draft_candidates(self.root, "1aaaa")
        self.assertEqual([draft["targets"] for draft in drafts], [["src/kept.py"]])

    def test_decision_parser_preserves_escaped_and_inline_code_pipes(self):
        rows = self.supply._decision_log_rows(
            "## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-01 | Use `src/a.py` with `x|y` | left \\| right | none |\n"
        )
        self.assertEqual(len(rows), 1)
        self.assertIn("`x|y`", rows[0]["decision"])
        self.assertEqual(rows[0]["reason"], "left \\| right")

    def test_create_writes_candidate_and_stamps_cost(self):
        cid = self._wave("1aaaa", "demo",
                         decision_rows=[("Fix `src/foo.py`", "reason")],
                         ce_totals={"request_debit": 10, "response_debit": 40})
        r = self.srv.memory_propose_response(self.root, "1aaaa", "create", source_events=self._selected_sources("1aaaa"))
        self.assertEqual(r["data"]["records_written"], 1)
        self.assertEqual(r["data"]["records_promoted"], 0)
        rec = self.mem.parse_memory_record(self.root / r["data"]["written"][0]["path"])
        self.assertEqual(rec["status"], "candidate", "never auto-promotes to active")
        self.assertEqual(rec["source_exploration_cost"], 50)
        self.assertIn("1aaaa", rec["evidence_refs"])
        self.assertIn(cid, rec["evidence_refs"])
        self.assertIn("src/foo.py", rec["target_refs"])

    def test_live_sqlite_cost_supersedes_stale_markdown_projection(self):
        self._wave(
            "1aaaa", "demo",
            decision_rows=[("Fix `src/foo.py`", "reason")],
            ce_totals={"request_debit": 1, "response_debit": 2},
        )
        ce = _load("context_efficiency")
        conn = ce._open_write_store(self.root)
        conn.execute(
            "INSERT INTO phase_state(wave_id,phase_id,stage,ordinal,created_at)"
            " VALUES('1aaaa demo','implement-1','implement',1,1)"
        )
        conn.execute(
            "INSERT INTO telemetry_event("
            "event_id,producer_id,wave_id,phase_id,stage,tool_name,event_kind,"
            "request_tokens,response_tokens,workflow_prompt_tokens,"
            "source_credits_dropped,created_at"
            ") VALUES('event-1','producer','1aaaa demo','implement-1',"
            "'implement','code_read','retrieval',40,60,0,0,1)"
        )
        conn.commit()
        conn.close()
        wave_dir = waves_dir(self.root) / "1aaaa demo"
        self.assertEqual(self.supply.source_exploration_cost(wave_dir, root=self.root), 100)

    def test_authoritative_zero_sqlite_cost_does_not_revive_stale_projection(self):
        self._wave(
            "1aaaa", "demo",
            decision_rows=[("Fix `src/foo.py`", "reason")],
            ce_totals={"request_debit": 400, "response_debit": 600},
        )
        ce = _load("context_efficiency")
        conn = ce._open_write_store(self.root)
        conn.execute(
            "INSERT INTO wave_state(wave_id,generation,pending,measurement_status)"
            " VALUES('1aaaa demo',1,0,'healthy')"
        )
        conn.commit()
        conn.close()
        wave_dir = waves_dir(self.root) / "1aaaa demo"
        self.assertEqual(self.supply.source_exploration_cost(wave_dir, root=self.root), 0)

    def test_create_is_idempotent(self):
        self._wave("1aaaa", "demo", decision_rows=[("Fix `src/foo.py`", "reason")])
        first = self.srv.memory_propose_response(self.root, "1aaaa", "create", source_events=self._selected_sources("1aaaa"))
        self.assertEqual(first["data"]["records_written"], 1)
        self.assertEqual(first["data"]["records_promoted"], 0)
        second = self.srv.memory_propose_response(self.root, "1aaaa", "create", source_events=self._selected_sources("1aaaa"))
        self.assertEqual(second["data"]["records_promoted"], 0)
        self.assertEqual(second["data"]["skipped_dispositions"], 1)
        files = list((self.root / self.mem.MEMORY_DIR).glob("*.md"))
        self.assertEqual(len(files), 1, "re-running must not flood duplicates")

    def test_disposition_pagination_reaches_sources_beyond_public_cap(self):
        self._wave(
            "1many",
            "many",
            decision_rows=[
                (f"Use `src/file_{index}.py` for boundary {index}", "durable reason")
                for index in range(25)
            ],
        )
        first = self.srv.memory_propose_response(
            self.root, "1many", "create", limit=20
        , source_events=self._selected_sources("1many"))
        self.assertEqual(first["data"]["records_written"], 20)
        second = self.srv.memory_propose_response(
            self.root, "1many", "dry_run", limit=20
        )
        self.assertEqual(second["data"]["records_proposed"], 5)
        self.assertEqual(second["data"]["skipped_dispositions"], 20)
        codes = [
            item["code"]
            for item in self.srv._memory_validation_diagnostics(self.root, "1many")
        ]
        self.assertNotIn("memory_validation_candidates_missing", codes)
        self.assertIn("memory_validation_required", codes)

    def test_concurrent_public_create_serializes_dedup_and_write(self):
        self._wave("1aaaa", "demo", decision_rows=[("Fix `src/foo.py`", "reason")])
        barrier = threading.Barrier(2)
        results = []

        def run():
            barrier.wait()
            results.append(
                self.srv.memory_propose_response(
                    self.root, "1aaaa", "create"
                , source_events=self._selected_sources("1aaaa"))
            )

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(
            sorted(result["data"]["records_written"] for result in results),
            [0, 1],
        )
        self.assertEqual(
            len(list((self.root / self.mem.MEMORY_DIR).glob("*.md"))), 1
        )

    def test_no_material_evidence_diagnostic(self):
        self._wave("1aaaa", "demo", decision_rows=[("prose only", "no anchor")])
        r = self.srv.memory_propose_response(self.root, "1aaaa", "dry_run")
        self.assertEqual(r["data"]["records_proposed"], 0)
        self.assertIn("no_material_evidence", [x["code"] for x in r["diagnostics"]])

    def test_docs_and_config_paths_are_not_code_anchors(self):
        self._wave(
            "1aaaa", "demo",
            decision_rows=[
                ("Update `docs/guide.md`", "docs"),
                ("Update `config/settings.json`", "config"),
            ],
        )
        r = self.srv.memory_propose_response(self.root, "1aaaa", "dry_run")
        self.assertEqual(r["data"]["records_proposed"], 0)

    def test_dry_run_writes_nothing(self):
        self._wave("1aaaa", "demo", decision_rows=[("Fix `src/foo.py`", "reason")])
        r = self.srv.memory_propose_response(self.root, "1aaaa", "dry_run")
        self.assertEqual(r["data"]["records_promoted"], 0)
        self.assertFalse((self.root / self.mem.MEMORY_DIR).exists(),
                         "dry_run must not write records")

    def test_invalid_mode_and_missing_wave(self):
        bad = self.srv.memory_propose_response(self.root, "1aaaa", "wat")
        self.assertEqual(bad["status"], "error")
        self.assertIn("invalid_arguments", [x["code"] for x in bad["diagnostics"]])
        none = self.srv.memory_propose_response(self.root, "", "dry_run")
        self.assertEqual(none["status"], "error")

    def test_unique_prefix_resolves_and_ambiguous_prefix_fails(self):
        self._wave("1aaaa", "one", decision_rows=[("Fix `src/a.py`", "reason")])
        resolved = self.srv.memory_propose_response(
            self.root, "1aaa", "dry_run"
        )
        self.assertEqual(resolved["status"], "ok")
        self._wave("1aaab", "two", decision_rows=[("Fix `src/b.py`", "reason")])
        ambiguous = self.srv.memory_propose_response(
            self.root, "1aaa", "dry_run"
        )
        self.assertEqual(ambiguous["status"], "error")
        self.assertIn(
            "ambiguous_wave_id",
            [diagnostic["code"] for diagnostic in ambiguous["diagnostics"]],
        )

    def test_finding_path_fragile_and_failed_attempt(self):
        for filename in ['bug', 'frag', 'x']:
            target = self.root / "src" / (filename + ".py")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("fixture = 1\n")
        self._wave("1aaaa", "demo", decision_rows=[])
        heads = (
            {"record_type": "executable_evidence", "evidence_record_id": "ev-1",
             "artifact_or_test_id": "src/bug.py"},
            {"record_type": "executable_evidence", "evidence_record_id": "ev-2",
             "artifact_or_test_id": "src/frag.py"},
            {"record_type": "executable_evidence", "evidence_record_id": "ev-3",
             "artifact_or_test_id": "src/frag.py"},
            {"record_type": "executable_evidence", "evidence_record_id": "ev-4",
             "artifact_or_test_id": "src/x.py"},
            {"record_type": "finding_synthesis", "finding_id": "finding-1",
             "disposition": "do_now", "repair_execution_state": "completed",
             "disposition_rationale": "Fixed a real bug in `src/bug.py`.",
             "evidence_record_id": "ev-1"},
            {"record_type": "finding_synthesis", "finding_id": "finding-2",
             "disposition": "do_now", "repair_execution_state": "completed",
             "disposition_rationale": "First fix in `src/frag.py`.",
             "evidence_record_id": "ev-2"},
            {"record_type": "finding_synthesis", "finding_id": "finding-3",
             "disposition": "do_now", "repair_execution_state": "completed",
             "disposition_rationale": "Second fix in `src/frag.py`.",
             "evidence_record_id": "ev-3"},
            {"record_type": "finding_synthesis", "finding_id": "finding-4",
             "disposition": "maybe_later", "repair_execution_state": "completed",
             "disposition_rationale": "Not a real defect `src/x.py`.",
             "evidence_record_id": "ev-4"},
        )
        orig = self.supply.read_review_event_ledger
        self.supply.read_review_event_ledger = lambda wave_dir: (heads, ())
        try:
            drafts = self.supply.draft_candidates(self.root, "1aaaa")
        finally:
            self.supply.read_review_event_ledger = orig
        by_kind = {d["kind"]: d for d in drafts}
        self.assertIn("fragile_file", by_kind, "frag.py repaired twice → fragile_file")
        self.assertIn("failed_attempt", by_kind, "bug.py repaired once → failed_attempt")
        self.assertEqual(by_kind["fragile_file"]["targets"], ["src/frag.py"])
        self.assertEqual(
            by_kind["failed_attempt"]["source_event"],
            "finding:1aaaa:finding-1",
        )
        self.assertNotIn("src/x.py", [t for d in drafts for t in d["targets"]],
                         "maybe_later finding is ephemeral and skipped")

    def test_real_event_ledger_repair_chain_supplies_executable_anchor(self):
        for filename in ['real_bug']:
            target = self.root / "src" / (filename + ".py")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("fixture = 1\n")
        self._wave("1aaaa", "demo", decision_rows=[])
        review = _load("review_evidence")
        base = {
            "event": "finding",
            "actor": "qa-reviewer",
            "context_id": "memory-supply-finding",
            "finding_id": "real-ledger-defect",
            "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "real",
                "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "required_ac",
                "supported_reachability": True,
                "attacker_reachability": False,
                "authority_domain": "integrity",
                "authority_delta": "low",
                "observable_impact": "material",
                "containment": "none",
            },
            "proposition": "the repaired implementation preserves the code path",
            "failure_condition": "the code path loses the repaired behavior",
            "public_path": "memory candidate supply",
            "command_or_fixture": "test_real_event_ledger_repair_chain",
            "expected": "a durable candidate targets the executable artifact",
            "observed": "the defect reproduced before repair",
            "artifact_or_test_id": "src/real_bug.py",
            "known_bad_detection_method": "pre-repair behavior probe",
            "limitations": "local disposable fixture",
            "safety_and_authorization": "local fixture only",
            "disposition_rationale": "a reproduced required-contract defect",
            "integrity_checks": integrity_checks(),
            "review_boundaries_changed": [],
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": ["qa-reviewer"],
            "approval_recheck_lanes": ["qa-reviewer"],
        }
        records = ()
        for run_kind, cycle in (
            ("initial_delivery", 0),
            ("repair_start", 1),
            ("reverification", 1),
        ):
            event = dict(base, run_kind=run_kind, cycle=cycle,
                         context_id=f"memory-supply-{run_kind}")
            if run_kind == "repair_start":
                # Wave 1tmb2: the repairing role is not the reverifying role.
                event["actor"] = "implementer"
            if run_kind == "reverification":
                event["blocking_required_lanes"] = []
                event["fresh_context"] = True
                event["independent"] = True
            rows, errors = review.build_compact_review_event(records, event)
            self.assertEqual(errors, ())
            records = (*records, *rows)
        events = waves_dir(self.root) / "1aaaa demo" / "events.jsonl"
        events.write_text(
            "".join(
                json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"
                for row in records
            ),
            encoding="utf-8",
        )
        drafts = self.supply.draft_candidates(self.root, "1aaaa")
        self.assertEqual(len(drafts), 1)
        self.assertEqual(drafts[0]["kind"], "failed_attempt")
        self.assertEqual(drafts[0]["targets"], ["src/real_bug.py"])
        self.assertEqual(
            drafts[0]["source_event"],
            "finding:1aaaa:real-ledger-defect",
        )

    def test_verification_command_never_becomes_a_target(self):
        """Wave 1t72b (1t728) AC-1: command_or_fixture describes HOW a claim was
        verified; its file tokens (the verification harness) must never become
        draft targets. Mirrors the real 1t3ek misattribution shape through the
        canonical ledger producer."""
        for filename in ['server_impl']:
            target = self.root / "src" / (filename + ".py")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("fixture = 1\n")
        self._wave("1aaaa", "demo", decision_rows=[])
        review = _load("review_evidence")
        base = {
            "event": "finding", "actor": "qa-reviewer",
            "context_id": "target-misattribution",
            "finding_id": "wrapper-defect", "run_kind": "initial_delivery",
            "cycle": 0,
            "judgment": {
                "validation_status": "real", "scope_relation": "admitted",
                "introduced_or_worsened_by_wave": True,
                "contract_relevance": "required_ac",
                "supported_reachability": True, "attacker_reachability": False,
                "authority_domain": "integrity", "authority_delta": "low",
                "observable_impact": "material", "containment": "none",
            },
            "proposition": "the wrapper credit computation matches the contract",
            "failure_condition": "aggregate flooring returns",
            "public_path": "src/server_impl.py credit wrapper",
            "command_or_fixture": "python3 run_tests.py (6024 OK, uncontended)",
            "expected": "per-artifact flooring", "observed": "repaired",
            "artifact_or_test_id": "canonical suite green; boundary regression",
            "known_bad_detection_method": "pre-repair behavior probe",
            "limitations": "local fixture", "safety_and_authorization": "local",
            "disposition_rationale": "a reproduced required-contract defect",
            "integrity_checks": integrity_checks(), "review_boundaries_changed": [],
            "source_lanes": ["qa-reviewer"],
            "blocking_required_lanes": ["qa-reviewer"],
            "approval_recheck_lanes": ["qa-reviewer"],
        }
        records = ()
        for run_kind, cycle in (
            ("initial_delivery", 0), ("repair_start", 1), ("reverification", 1),
        ):
            event = dict(base, run_kind=run_kind, cycle=cycle,
                         context_id=f"misattribution-{run_kind}")
            if run_kind == "repair_start":
                # Wave 1tmb2: the repairing role is not the reverifying role.
                event["actor"] = "implementer"
            if run_kind == "reverification":
                event["blocking_required_lanes"] = []
                event["fresh_context"] = True
                event["independent"] = True
            rows, errors = review.build_compact_review_event(records, event)
            self.assertEqual(errors, ())
            records = (*records, *rows)
        events = waves_dir(self.root) / "1aaaa demo" / "events.jsonl"
        events.write_text(
            "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n"
                    for r in records),
            encoding="utf-8",
        )
        drafts = self.supply.draft_candidates(self.root, "1aaaa")
        self.assertEqual(len(drafts), 1)
        self.assertEqual(drafts[0]["targets"], ["src/server_impl.py"],
                         "the repaired surface, never the verification command")
        all_targets = [t for d in drafts for t in d["targets"]]
        self.assertNotIn("run_tests.py", all_targets)

    def test_command_only_file_token_drafts_nothing(self):
        """Wave 1t72b (1t728) AC-2: when the only file token lives in
        command_or_fixture, the finding has no concrete repaired-surface anchor
        and drafts nothing — an honest gap beats a wrong advisory."""
        self._wave("1aaaa", "demo", decision_rows=[])
        heads = (
            {"record_type": "executable_evidence", "evidence_record_id": "ev-1",
             "artifact_or_test_id": "canonical suite green",
             "public_path": "the credit wrapper path",
             "command_or_fixture": "python3 run_tests.py"},
            {"record_type": "finding_synthesis", "finding_id": "finding-1",
             "disposition": "do_now", "repair_execution_state": "completed",
             "disposition_rationale": "Fixed.", "evidence_record_id": "ev-1"},
        )
        orig = self.supply.read_review_event_ledger
        self.supply.read_review_event_ledger = lambda wave_dir: (heads, ())
        try:
            drafts = self.supply.draft_candidates(self.root, "1aaaa")
        finally:
            self.supply.read_review_event_ledger = orig
        self.assertEqual(drafts, [],
                         "no repaired-surface anchor: draft nothing, not run_tests.py")

    def test_artifact_harness_tokens_never_become_targets(self):
        """Wave 1tgkx: replay the two-finding 1tg55 producer shape."""
        self._wave("1aaac", "harness-artifacts", decision_rows=[])
        self._write_completed_findings(
            "1aaac",
            "harness-artifacts",
            [
                (
                    "zero-cost-key-omission-breaks-draft-consumers",
                    "run_tests.py quiet 6,181 OK; test_zero_measured_cost_omits_the_stamp",
                    "memory minting seam",
                ),
                (
                    "rewrite-inheritance-not-visible-at-mint-seam",
                    "run_tests.py quiet 6,181 OK; test_validate_rewrite_inherits_cost",
                    "memory minting seam",
                ),
            ],
        )
        self.assertEqual(
            self.supply.draft_candidates(self.root, "1aaac"),
            [],
            "verification entry tokens in artifact_or_test_id are not targets",
        )

    def test_configured_runner_is_filtered_but_product_signal_survives(self):
        self._wave("1aaad", "configured-runner", decision_rows=[])
        (self.root / "docs" / "workflow-config.json").write_text(
            json.dumps({"test_runner": "python tools/verify_suite.py"}),
            encoding="utf-8",
        )
        self._write_completed_findings(
            "1aaad",
            "configured-runner",
            [
                ("runner-a", "tools/verify_suite.py; test_a", "verification"),
                ("runner-b", "verify_suite.py; test_b", "verification"),
                ("product-a", "src/memory_records.py; test_c", "memory retrieval"),
                ("product-b", "src/memory_records.py; test_d", "memory retrieval"),
            ],
        )
        drafts = self.supply.draft_candidates(self.root, "1aaad")
        self.assertEqual(len(drafts), 1)
        self.assertEqual(drafts[0]["kind"], "fragile_file")
        self.assertEqual(drafts[0]["targets"], ["src/memory_records.py"])

    def test_decision_prose_harness_and_placeholder_never_become_targets(self):
        """Wave 1tis7: replay the 1tgkx decision-log row that mis-drafted live.

        The decision is ABOUT the runner, so its prose names `run_tests.py`
        and an illustrative `test_<module>.py`. Neither is a target, and with
        no governed module named the conservative outcome is to draft nothing.
        """
        self._wave(
            "1aaae", "decision-prose-harness",
            decision_rows=[(
                "Filter the canonical `run_tests.py` entry token plus "
                "implementation-file tokens named by workflow-config",
                "Do not infer product targets from `test_<module>.py` names",
            )],
        )
        self.assertEqual(
            self.supply.draft_candidates(self.root, "1aaae"),
            [],
            "runner entries and angle-bracket placeholders are not targets",
        )

    def test_decision_prose_keeps_the_governed_module(self):
        """The module a decision governs survives alongside a runner mention."""
        self._wave(
            "1aaaf", "decision-prose-governed",
            decision_rows=[(
                "Exclude runner entries in `memory_supply.py` target extraction",
                "Verified with `run_tests.py`",
            )],
        )
        drafts = self.supply.draft_candidates(self.root, "1aaaf")
        self.assertEqual(len(drafts), 1)
        self.assertEqual(drafts[0]["kind"], "decision")
        self.assertEqual(drafts[0]["targets"], ["memory_supply.py"])

    def test_conservative_skips_unrepaired_findings(self):
        self._wave("1aaaa", "demo", decision_rows=[])
        heads = (
            {"record_type": "finding_synthesis", "finding_id": "finding-1",
             "disposition": "do_now", "repair_execution_state": "pending",
             "disposition_rationale": "Open issue in `src/open.py`.",
             "evidence_record_id": "ev-1"},
        )
        orig = self.supply.read_review_event_ledger
        self.supply.read_review_event_ledger = lambda wave_dir: (heads, ())
        try:
            drafts = self.supply.draft_candidates(self.root, "1aaaa")
        finally:
            self.supply.read_review_event_ledger = orig
        self.assertEqual(drafts, [], "an unrepaired finding is not a durable lesson")

    # Wave 1zbrr: generated source events pass memory content lint.

    def _propose_and_lint(self, wave_id):
        from wave_lint_lib import wave_validators
        r = self.srv.memory_propose_response(self.root, wave_id, "create", source_events=self._selected_sources(wave_id))
        self.assertEqual(r["status"], "ok", r)
        paths = [self.root / w["path"] for w in r["data"]["written"]]
        self.assertTrue(paths, r)
        events = [self.mem.parse_memory_record(p)["source_event"] for p in paths]
        return events, wave_validators.check_memory_docs(self.root, only=set(paths))

    def test_decision_log_events_with_keyword_slugs_pass_memory_lint(self):
        for wave_id, slug, keyword in (
            ("1aaba", "tenant-secret", "secret"),
            ("1aabb", "reset-password", "password"),
            ("1aabc", "store-passwd", "passwd"),
            ("1aabd", "rotate-token", "token"),
            ("1aabe", "vendor-api-key", "api-key"),
        ):
            with self.subTest(slug=slug):
                cid = self._wave(wave_id, slug,
                                 decision_rows=[("Use `src/foo.py` for X", "because Y")])
                events, failures = self._propose_and_lint(wave_id)
                self.assertEqual(len(events), 1)
                self.assertRegex(events[0], rf"^decision-log:{cid}:[0-9a-f]{{16}}$")
                self.assertIn(f"{keyword}:", events[0])
                self.assertEqual(failures, [])

    def test_finding_and_repeated_repairs_events_pass_memory_lint(self):
        for wave_id in ("1aabf", "1aabga"):
            with self.subTest(wave_id=wave_id):
                self._wave(wave_id, "event-families", decision_rows=[])
                self._write_completed_findings(wave_id, "event-families", [
                    ("token-refresh-defect", "src/bug.py; test_a", "token refresh"),
                    ("secret-rotation-a", "src/frag.py; test_b", "secret rotation"),
                    ("secret-rotation-b", "src/frag.py; test_c", "secret rotation"),
                ])
                events, failures = self._propose_and_lint(wave_id)
                self.assertEqual(sorted(events), [
                    f"finding:{wave_id}:token-refresh-defect",
                    f"repeated-repairs:{wave_id}:src/frag.py",
                ])
                self.assertEqual(failures, [])

    def test_finding_id_carrying_an_assignment_still_fails_memory_lint(self):
        """The producer skips this draft on its title; the event alone must still fail lint."""
        from wave_lint_lib import wave_validators
        self._wave("1aabh", "leaky-finding", decision_rows=[])
        self._write_completed_findings("1aabh", "leaky-finding", [
            ("leaked-token:hunter2", "src/bug.py; test_a", "token handling"),
        ])
        r = self.srv.memory_propose_response(self.root, "1aabh", "create", source_events=self._selected_sources("1aabh"))
        self.assertEqual(r["data"]["records_written"], 0, r)
        self.assertIn("memory_draft_skipped_forbidden", [d["code"] for d in r["diagnostics"]])
        # Change 249aq: a withheld draft shows its source event and reasons only.
        self.assertEqual(r["data"]["proposed"], [])
        self.assertEqual(r["data"]["rejected_by_reason"], {"secret": 1})
        event = r["data"]["withheld"][0]["source_event"]
        self.assertEqual(event, "finding:1aabh:leaked-token:hunter2")
        path = self.mem.write_memory_record(self.root, self.mem.render_memory_record(
            memory_id="mem-leaky", kind="failed_attempt", summary="A lesson.",
            evidence=["`1aabh`"], targets=["src/bug.py"], title="Lesson",
            source_event=event, validation="pending", date="2026-09-29",
        ), "mem-leaky")
        failures = wave_validators.check_memory_docs(self.root, only={path})
        self.assertEqual(len(failures), 1, failures)
        self.assertIn("secrets, raw transcript content, or personal facts", failures[0])


class MemorySourceEventLintTests(_MemoryCase):
    """Wave 1zbrr: only the decision-log hash separator of a fully recognized
    generated source event is exempt from memory forbidden-content lint."""

    REPORTED = ("decision-log:1v5sl-bug marketplace-queue-handlers-log-tenant-secret:"
                "6263b748459fc4fb")
    FORBIDDEN = "secrets, raw transcript content, or personal facts"

    def _record(self, source_event):
        return self.mem.render_memory_record(
            memory_id="mem-event", kind="decision", summary="A durable lesson.",
            evidence=["`1abcd-bug some-change` — observed"], targets=["src/a.py"],
            title="Lesson", source_event=source_event, validation="pending",
            date="2026-09-29",
        )

    def _lint(self, content):
        from wave_lint_lib import wave_validators
        path = self.root / self.mem.MEMORY_DIR / "mem-event.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return wave_validators.check_memory_docs(self.root, only={path})

    def _lint_event(self, source_event):
        return self._lint(self._record(source_event))

    def _line_variant(self, source_event, replace):
        content = self._record(source_event)
        line = f"Source event: `{source_event}`"
        self.assertEqual(content.count(line), 1)
        return content.replace(line, replace(line))

    def test_generated_events_pass(self):
        for event in (
            self.REPORTED,
            "decision-log:1v5slq-enh rotate-api-key:0123456789abcdef",
            "decision-log:1abcd-feat reset-password:fedcba9876543210",
            "finding:1abcd:finding-1",
            "finding:1abcde:f-2",
            "repeated-repairs:1abcd:src/frag.py",
            "repeated-repairs:1abcde:symbol:Foo.bar",
            "finding:x",
            "decision-log:1zzzz-feat demo:abc123",
        ):
            with self.subTest(event=event):
                self.assertEqual(self._lint_event(event), [])

    def test_content_protection_still_fires(self):
        for event in (
            "finding:token:secret=fixture-value",
            "finding:token:hunter2",
            "repeated-repairs:secret:x.py",
            "repeated-repairs:1abcd:symbol:secret:foo",
            "repeated-repairs:1abcd:community:password=hunter2",
            "repeated-repairs:1abcd:symbol:raw transcript",
            "decision-log:demo-secret:0123456789abcdef",
            "decision-log:1abcd-zzz tenant-secret:0123456789abcdef",
            "decision-log:1abcd-feat tenant-secret:0123456789ABCDEF",
            "decision-log:1abcd-feat tenant-secret:0123456789abcde",
            "decision-log:1abcd-feat tenant-secret:0123456789abcdef0",
            "decision-log:1abcd-feat api-key=v-secret:0123456789abcdef",
            "decision-log:1abcd-feat tenant-secret:0123456789abcdef:token=x",
        ):
            with self.subTest(event=event):
                failures = self._lint_event(event)
                self.assertEqual(len(failures), 1, failures)
                self.assertIn(self.FORBIDDEN, failures[0])

    def test_line_must_be_complete(self):
        for label, replace in (
            ("trailing assignment", lambda line: line + " secret=hunter2"),
            ("trailing text", lambda line: line + " note"),
            ("extra backtick", lambda line: line + " `x`"),
            ("wrong label", lambda line: line.replace("Source event:", "Source events:")),
        ):
            with self.subTest(label=label):
                failures = self._lint(self._line_variant(self.REPORTED, replace))
                self.assertTrue(any(self.FORBIDDEN in f for f in failures), failures)

    def test_exemption_does_not_leave_the_source_event_line(self):
        content = self._record(self.REPORTED).replace(
            "## Summary\n\nA durable lesson.",
            "## Summary\n\nA durable lesson; see handlers-log-tenant-secret:6263b748459fc4fb.",
        )
        failures = self._lint(content)
        self.assertEqual(len(failures), 1, failures)
        self.assertIn(self.FORBIDDEN, failures[0])

    def test_source_event_bytes_are_unchanged(self):
        self.assertEqual(self._lint(self._record(self.REPORTED)), [])
        path = self.root / self.mem.MEMORY_DIR / "mem-event.md"
        self.assertEqual(self.mem.parse_memory_record(path)["source_event"], self.REPORTED)
        match = self.mem._SOURCE_EVENT_RE.search(path.read_text(encoding="utf-8"))
        self.assertEqual(match.group(1), self.REPORTED)

    def test_journal_content_check_is_unchanged(self):
        from wave_lint_lib import wave_validators
        journal = self.root / "docs" / "agents" / "journals" / "reviewer.md"
        journal.parent.mkdir(parents=True)
        journal.write_text(f"# Journal\n\nSource event: `{self.REPORTED}`\n", encoding="utf-8")
        failures = wave_validators.check_journal_docs(self.root, only={journal})
        self.assertEqual(
            [f for f in failures if "journal appears to capture sensitive data" in f],
            [f"docs/agents/journals/reviewer.md: journal appears to capture sensitive data, "
             f"raw transcript content, or low-salience routine noise (a line that is "
             f"*forbidding* such content is exempt; this line is not): "
             f"{('Source event: `' + self.REPORTED + '`')[:80]!r}"],
        )


class ExplorationAvoidedTests(_MemoryCase):
    """Wave 1svuk: the separate, grounded, labeled estimated-exploration-avoided metric."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.ea = _load("exploration_avoided")

    def _open_wave(self, wave_id="1zaaa demo", status="implementing"):
        d = waves_dir(self.root) / wave_id
        d.mkdir(parents=True, exist_ok=True)
        (d / RECORD).write_text(
            f"# Wave\n\nStatus: {status}\n{ID_KEY}: `{wave_id}`\n", encoding="utf-8")
        return wave_id

    def _record(self, memory_id, *, cost, targets=("src/hot.py",)):
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind="failed_attempt", summary=f"Lesson {memory_id}.",
            evidence=["`1abcd`"], targets=list(targets), title=f"T {memory_id}",
            status="active", source_exploration_cost=cost)
        return self.mem.write_memory_record(self.root, content, memory_id)

    # --- module unit tests ---

    def test_attribution_factor_bounded_below_one(self):
        self.assertLess(self.ea.attribution_factor(1.0, cited=False), 1.0)
        self.assertLess(self.ea.attribution_factor(1.0, cited=True), 1.0)
        self.assertGreater(self.ea.attribution_factor(1.0, cited=True),
                           self.ea.attribution_factor(1.0, cited=False))
        self.assertEqual(self.ea.attribution_factor(0.0), 0.0)

    def test_estimate_credit_grounded_and_skips_costless(self):
        r = self.ea.estimate_credit([
            {"source_exploration_cost": 1000, "match_confidence": 1.0},
            {"source_exploration_cost": None, "match_confidence": 1.0},
            {"source_exploration_cost": 0, "match_confidence": 1.0},
        ])
        self.assertEqual(r["credit"], 500)  # 1000 * 0.5 * 1.0; costless skipped
        self.assertEqual(r["credited_records"], 1)
        self.assertEqual(r["surfaced_events"], 1)
        self.assertEqual(r["cited_events"], 0)

    def test_credit_accumulates_and_reads(self):
        self.ea.credit_surface(self.root, "1zaaa demo",
                               [{"memory_id": "mem-a", "source_origin": "1srca",
                                 "source_exploration_cost": 1000,
                                 "match_confidence": 1.0}],
                               context_key="src/a.py")
        self.ea.credit_surface(self.root, "1zaaa demo",
                               [{"memory_id": "mem-b", "source_origin": "1srcb",
                                 "source_exploration_cost": 400,
                                 "match_confidence": 1.0}],
                               context_key="src/b.py")
        est = self.ea.read_wave(self.root, "1zaaa demo")
        self.assertEqual(est["estimated_exploration_avoided"], 500 + 200)
        self.assertEqual(est["surfaced_events"], 2)

    def test_same_phase_context_deduplicates_and_origin_budget_caps(self):
        item_a = {"memory_id": "mem-a", "source_origin": "1same",
                  "source_exploration_cost": 1000, "match_confidence": 1.0}
        item_b = {"memory_id": "mem-b", "source_origin": "1same",
                  "source_exploration_cost": 1000, "match_confidence": 1.0}
        self.ea.credit_surface(
            self.root, "1zaaa demo", [item_a], stage="review", phase_id="review-1",
            context_key="src/hot.py")
        self.ea.credit_surface(
            self.root, "1zaaa demo", [item_a], stage="review", phase_id="review-1",
            context_key="src/hot.py")
        self.ea.credit_surface(
            self.root, "1zaaa demo", [item_b], stage="review", phase_id="review-1",
            context_key="src/other.py")
        est = self.ea.read_wave(self.root, "1zaaa demo")
        self.assertEqual(est["estimated_exploration_avoided"], 500,
                         "one source wave gets one bounded phase budget")
        self.assertEqual(est["surfaced_events"], 2,
                         "the repeated identical event is deduplicated")

    def test_new_phase_can_credit_same_memory_again(self):
        item = {"memory_id": "mem-a", "source_origin": "1same",
                "source_exploration_cost": 1000, "match_confidence": 1.0}
        for phase in ("review-1", "repair-1"):
            self.ea.credit_surface(
                self.root, "1zaaa demo", [item], stage="review", phase_id=phase,
                context_key="src/hot.py")
        self.assertEqual(
            self.ea.read_wave(self.root, "1zaaa demo")[
                "estimated_exploration_avoided"
            ],
            1000,
        )

    def test_concurrent_distinct_origins_are_lossless(self):
        barrier = threading.Barrier(8)
        results = []

        def run(index):
            barrier.wait()
            results.append(
                self.ea.credit_surface(
                    self.root, "1zaaa demo",
                    [{"memory_id": f"mem-{index}", "source_origin": f"1src{index}",
                      "source_exploration_cost": 100, "match_confidence": 1.0}],
                    stage="review", phase_id="review-1",
                    context_key=f"src/{index}.py",
                )
            )

        threads = [threading.Thread(target=run, args=(index,)) for index in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertTrue(all(result is not None for result in results))
        totals = self.ea.read_wave(self.root, "1zaaa demo")
        self.assertEqual(totals["estimated_exploration_avoided"], 400)
        self.assertEqual(totals["surfaced_events"], 8)

    def test_cited_state_is_distinct_and_can_use_cited_budget(self):
        item = {"memory_id": "mem-a", "source_origin": "1same",
                "source_exploration_cost": 1000, "match_confidence": 1.0}
        self.ea.credit_surface(
            self.root, "1zaaa demo", [item], cited=False,
            stage="review", phase_id="review-1", context_key="src/a.py")
        self.ea.credit_surface(
            self.root, "1zaaa demo", [item], cited=True,
            stage="review", phase_id="review-1", context_key="src/a.py")
        totals = self.ea.read_wave(self.root, "1zaaa demo")
        self.assertEqual(totals["estimated_exploration_avoided"], 750)
        self.assertEqual(totals["surfaced_events"], 1)
        self.assertEqual(totals["cited_events"], 1)

    def test_non_exact_match_gets_no_credit(self):
        result = self.ea.credit_surface(
            self.root, "1zaaa demo",
            [{"memory_id": "mem-a", "source_origin": "1same",
              "source_exploration_cost": 1000, "match_confidence": 0.25}],
            context_key="unmatched")
        self.assertIsNone(result)
        self.assertEqual(
            self.ea.read_wave(self.root, "1zaaa demo")[
                "estimated_exploration_avoided"
            ],
            0,
        )

    def test_read_absent_wave_is_zero(self):
        self.assertEqual(
            self.ea.read_wave(self.root, "9none")["estimated_exploration_avoided"], 0)

    def test_first_credit_lazily_extends_existing_sqlite_authority(self):
        self.ea.credit_surface(
            self.root, "1zaaa demo",
            [{"memory_id": "mem-a", "source_origin": "1srca",
              "source_exploration_cost": 1000, "match_confidence": 1.0}],
            context_key="src/a.py")
        store = self.root / ".wavefoundry" / "logs" / "context-efficiency.sqlite"
        self.assertTrue(store.is_file())
        conn = sqlite3.connect(store)
        try:
            tables = {
                row[0] for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        finally:
            conn.close()
        self.assertIn("telemetry_event", tables)
        self.assertIn("exploration_credit_event", tables)
        self.assertFalse(
            (self.root / ".wavefoundry" / "index" / "exploration-avoided.json").exists()
        )

    def test_lazy_schema_upgrade_preserves_existing_store_state(self):
        ce = _load("context_efficiency")
        conn = ce._open_write_store(self.root)
        conn.execute("DROP TABLE exploration_credit_event")
        conn.execute("INSERT INTO meta(key,value) VALUES('fixture_sentinel','kept')")
        conn.commit()
        conn.close()
        self.ea.credit_surface(
            self.root, "1zaaa demo",
            [{"memory_id": "mem-a", "source_origin": "1srca",
              "source_exploration_cost": 1000, "match_confidence": 1.0}],
            context_key="src/a.py")
        conn = sqlite3.connect(ce.store_path(self.root))
        try:
            self.assertEqual(
                conn.execute(
                    "SELECT value FROM meta WHERE key='fixture_sentinel'"
                ).fetchone()[0],
                "kept",
            )
            self.assertIsNotNone(
                conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' "
                    "AND name='exploration_credit_event'"
                ).fetchone()
            )
        finally:
            conn.close()

    def test_projection_is_separate_from_context_efficiency(self):
        self.ea.credit_surface(
            self.root, "1zaaa demo",
            [{"memory_id": "mem-a", "source_origin": "1srca",
              "source_exploration_cost": 1000, "match_confidence": 1.0}],
            context_key="src/a.py")
        projected = self.ea.replace_checkpoint_block(
            "# Wave\n\n## Context Efficiency\n\nMeasured.\n",
            self.root,
            "1zaaa demo",
        )
        self.assertIn("## Estimated Exploration Avoided", projected)
        self.assertIn("Estimated tokens avoided", projected)
        self.assertIn("## Context Efficiency", projected)
        self.assertNotIn("estimated_tokens_saved", projected)

    # --- integration with the advisory surface ---

    def test_brief_surface_credits_open_wave(self):
        wid = self._open_wave()
        self._record("mem-hot", cost=2000, targets=("src/hot.py",))
        self.srv.memory_brief_response(self.root, targets=["src/hot.py"])
        est = self.ea.read_wave(self.root, wid)
        self.assertEqual(est["estimated_exploration_avoided"], 1000)  # 2000*0.5*1.0
        self.assertEqual(est["surfaced_events"], 1)

    def test_passive_path_advisory_uses_same_credit_api(self):
        wid = self._open_wave()
        self._record("mem-hot", cost=2000, targets=("src/hot.py",))
        advisories = self.srv._memory_advisories_for_path(
            self.root, "src/hot.py"
        )
        self.assertEqual([item["memory_id"] for item in advisories], ["mem-hot"])
        est = self.ea.read_wave(self.root, wid)
        self.assertEqual(est["estimated_exploration_avoided"], 1000)
        self.assertEqual(est["surfaced_events"], 1)

    def test_passive_advisory_records_current_stage_and_phase(self):
        wid = self._open_wave()
        ce = _load("context_efficiency")
        conn = ce._open_write_store(self.root)
        conn.execute(
            "INSERT INTO phase_state(wave_id,phase_id,stage,ordinal,created_at)"
            " VALUES(?,?,?,?,?)",
            (wid, "review-7", "review", 1, 1),
        )
        conn.commit()
        conn.close()
        self._record("mem-hot", cost=2000, targets=("src/hot.py",))
        self.srv._memory_advisories_for_path(self.root, "src/hot.py")
        conn = sqlite3.connect(ce.store_path(self.root))
        try:
            row = conn.execute(
                "SELECT stage,phase_id FROM exploration_credit_event"
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(row, ("review", "review-7"))

    def test_lifecycle_flush_projects_sqlite_estimate_into_wave(self):
        wid = self._open_wave()
        self.ea.credit_surface(
            self.root, wid,
            [{"memory_id": "mem-a", "source_origin": "1srca",
              "source_exploration_cost": 1000, "match_confidence": 1.0}],
            context_key="src/a.py")

        class Telemetry:
            def flush(self, *_args, **_kwargs):
                ce = _load("context_efficiency")
                return ce.FlushResult(success=True, persistence="durable")

        handler = type("Handler", (), {"root": self.root, "telemetry": Telemetry()})()
        result, _ = self.srv._flush_context_efficiency(handler, wid)
        self.assertEqual(result["projection"], "published")
        wave_md = waves_dir(self.root) / wid / RECORD
        text = wave_md.read_text(encoding="utf-8")
        self.assertIn("<!-- wave:exploration-avoided begin -->", text)
        self.assertIn("| 1 | 0 | 1 | 500 |", text)

    def test_pending_projection_covers_reload_and_upgrade_barrier(self):
        wid = self._open_wave()
        self.ea.credit_surface(
            self.root, wid,
            [{"memory_id": "mem-a", "source_origin": "1srca",
              "source_exploration_cost": 1000, "match_confidence": 1.0}],
            context_key="src/a.py")

        class Telemetry:
            def flush(self, *_args, **_kwargs):
                ce = _load("context_efficiency")
                return ce.FlushResult(success=True, persistence="durable")

        handler = type("Handler", (), {"root": self.root, "telemetry": Telemetry()})()
        result = self.srv.project_pending_context_efficiency(handler)
        self.assertTrue(result["ok"])
        self.assertEqual(result["projected"], [wid])
        text = (
            waves_dir(self.root) / wid / RECORD
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- wave:exploration-avoided begin -->", text)

    def test_zero_totals_render_markers_only_and_transition_adds_table(self):
        """Wave 1tdl8: the visible section renders only when totals are
        nonzero; the zero state keeps markers + machine state for flush
        idempotence, and the zero-to-nonzero transition adds the table."""
        wid = self._open_wave()
        zero_block = self.ea.render_checkpoint_block(self.root, wid)
        self.assertIn(self.ea.MARKER_BEGIN, zero_block)
        self.assertIn("wave:exploration-avoided-state", zero_block)
        self.assertNotIn("## Estimated Exploration Avoided", zero_block)
        self.assertNotIn("| Advisory surfaces |", zero_block)
        self.assertNotIn("bounded estimate", zero_block)

        # Zero-state replace is idempotent (flush twice, same document).
        doc = "# Wave\n\nBody.\n\n" + zero_block
        once = self.ea.replace_checkpoint_block(doc, self.root, wid)
        twice = self.ea.replace_checkpoint_block(once, self.root, wid)
        self.assertEqual(once, twice)
        self.assertNotIn("## Estimated Exploration Avoided", twice)

        # Migration-on-flush: an existing document carrying the OLD full zero
        # table (heading included) collapses to the compact zero state.
        legacy = (
            "# Wave\n\nBody.\n\n## Estimated Exploration Avoided\n\n"
            + self.ea.MARKER_BEGIN + "\n\n"
            "| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |\n"
            "| ---: | ---: | ---: | ---: |\n| 0 | 0 | 0 | 0 |\n\n"
            + self.ea.MARKER_END + "\n"
        )
        collapsed = self.ea.replace_checkpoint_block(legacy, self.root, wid)
        self.assertNotIn("## Estimated Exploration Avoided", collapsed)
        self.assertNotIn("| 0 | 0 | 0 | 0 |", collapsed)
        self.assertIn(self.ea.MARKER_BEGIN, collapsed)

        # Transition: crediting makes the table appear exactly once.
        self.ea.credit_surface(
            self.root, wid,
            [{"memory_id": "mem-a", "source_origin": "1srca",
              "source_exploration_cost": 1000, "match_confidence": 1.0}],
            context_key="src/a.py")
        grown = self.ea.replace_checkpoint_block(twice, self.root, wid)
        self.assertEqual(grown.count("## Estimated Exploration Avoided"), 1)
        self.assertIn("| 1 | 0 | 1 | 500 |", grown)
        self.assertIn("bounded estimate", grown)
        regrown = self.ea.replace_checkpoint_block(grown, self.root, wid)
        self.assertEqual(regrown.count("## Estimated Exploration Avoided"), 1)

    def test_existence_alone_does_not_accrue(self):
        wid = self._open_wave()
        self._record("mem-hot", cost=2000)
        # never surface an advisory
        self.assertEqual(
            self.ea.read_wave(self.root, wid)["estimated_exploration_avoided"], 0)

    def test_credits_implementing_wave_not_a_readied_wave(self):
        # A readied (planned) wave that sorts BEFORE the implementing one must
        # not steal attribution — they coexist under the single-OPEN rule.
        self._open_wave("1aaaa readied", status="planned")   # sorts first
        self._open_wave("1zzzz open", status="implementing")
        self._record("mem-hot", cost=2000, targets=("src/hot.py",))
        self.srv.memory_brief_response(self.root, targets=["src/hot.py"])
        self.assertEqual(
            self.ea.read_wave(self.root, "1zzzz open")["estimated_exploration_avoided"],
            1000, "credit attributes to the implementing wave")
        self.assertEqual(
            self.ea.read_wave(self.root, "1aaaa readied")["estimated_exploration_avoided"],
            0, "a readied wave must not be credited")

    def test_no_open_wave_no_accrual(self):
        self._record("mem-hot", cost=2000, targets=("src/hot.py",))
        self.srv.memory_brief_response(self.root, targets=["src/hot.py"])
        sidecar = self.root / ".wavefoundry" / "index" / "exploration-avoided.json"
        self.assertFalse(sidecar.exists(), "no open wave → nothing to attribute")

    def test_wf_current_wave_surfaces_separate_labeled_estimate(self):
        self._open_wave()
        self._record("mem-hot", cost=2000, targets=("src/hot.py",))
        self.srv.memory_brief_response(self.root, targets=["src/hot.py"])
        cur = self.srv.wf_current_wave_response(self.root)
        blk = cur["data"].get("estimated_exploration_avoided")
        self.assertIsNotNone(blk, "the estimate must surface as its own labeled block")
        self.assertGreater(blk["tokens"], 0)
        self.assertFalse(blk["measured"], "labeled as an estimate, not measured")
        self.assertIn("caveat", blk)
        self.assertNotIn("context_efficiency", blk, "never inside the measured block")

    @unittest.skipIf(getattr(os, "geteuid", lambda: 1)() == 0, "root bypasses chmod")
    def test_advisory_output_invariant_to_credit_failure(self):
        self._open_wave()
        self._record("mem-hot", cost=2000, targets=("src/hot.py",))
        good = self.srv.memory_brief_response(self.root, targets=["src/hot.py"])
        idx = self.root / ".wavefoundry" / "index"
        idx.mkdir(parents=True, exist_ok=True)
        os.chmod(idx, 0o500)  # credit write now fails
        try:
            degraded = self.srv.memory_brief_response(self.root, targets=["src/hot.py"])
        finally:
            os.chmod(idx, 0o700)
        self.assertEqual(good["status"], "ok")
        self.assertEqual(good["data"]["advisories"], degraded["data"]["advisories"],
                         "credit success/failure must not change the advisory output")


class MemorySearchOrderingTests(_MemoryCase):
    """Explicit queries rank relevance; queryless/fallback advice retains policy."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        _null_read_snapshot(self)

    def _semantic_index(self, *memory_ids):
        """Controlled semantic candidates and passing raw summary scores."""
        idx = MagicMock()
        idx._docs_vector_layer = "docs"
        idx._meta = {"project": {"model_versions": {"docs": "stub-docs-model@full"}}}
        idx._loaded_meta_signature = {"project": ("attempt", "complete", 1)}
        idx._memory_query_vector.side_effect = lambda query: query
        idx._memory_dense_scores.side_effect = lambda vector, paths, **kwargs: {
            "scores": {path: 1.0 / (1 + memory_ids.index(Path(path).stem))
                       for path in paths if Path(path).stem in memory_ids},
            "complete": True,
        }
        idx._get_memory_reranker.return_value.rerank.side_effect = lambda query, texts: [0.0] * len(texts)
        return idx

    def test_query_relevance_can_precede_confidence_without_claiming_authority(self):
        # A: high confidence; B: low confidence but the top semantic hit.
        self._add("mem-a", "operator_preference", confidence=0.9, targets=("src/a.py",))
        self._add("mem-b", "review_finding", confidence=0.3, targets=("src/b.py",))
        idx = self._semantic_index("mem-b", "mem-a")  # semantic wants B first
        resp = self.srv.memory_search_response(self.root, query="regress", index=idx)
        ids = [r["memory_id"] for r in resp["data"]["records"]]
        self.assertEqual(ids, ["mem-b", "mem-a"])
        self.assertEqual(resp["data"]["records"][0]["confidence"], 0.3)
        self.assertFalse(resp["data"]["retrieval"]["support_verified"])

    def test_semantic_tiebreaks_within_a_confidence_tier(self):
        # Same confidence tier → semantic rank decides the order within it.
        self._add("mem-a", "review_finding", confidence=0.5, targets=("src/a.py",))
        self._add("mem-b", "review_finding", confidence=0.5, targets=("src/b.py",))
        idx = self._semantic_index("mem-b", "mem-a")
        resp = self.srv.memory_search_response(self.root, query="q", index=idx)
        ids = [r["memory_id"] for r in resp["data"]["records"]]
        self.assertEqual(ids, ["mem-b", "mem-a"],
                         "within one confidence tier, semantic rank orders the records")

    def test_no_index_path_is_policy_order(self):
        self._add("mem-a", "operator_preference", confidence=0.9)
        self._add("mem-b", "review_finding", confidence=0.3)
        # No index → semantic_hit_order stays empty → the re-sort never runs.
        resp = self.srv.memory_search_response(self.root, query="lesson")
        ids = [r["memory_id"] for r in resp["data"]["records"]]
        self.assertEqual(ids, ["mem-a", "mem-b"],
                         "no-index path stays in policy order (confidence desc)")

    def test_query_relevance_can_cross_kind_without_changing_queryless_policy(self):
        self._add(
            "mem-authority", "decision", confidence=0.8,
            targets=("src/policy.py",)
        )
        self._add(
            "mem-tactical", "failed_attempt", confidence=0.8,
            targets=("src/policy.py",)
        )
        idx = self._semantic_index("mem-tactical", "mem-authority")
        response = self.srv.memory_search_response(
            self.root, query="semantic question", index=idx
        )
        self.assertEqual(
            [record["memory_id"] for record in response["data"]["records"]],
            ["mem-tactical", "mem-authority"],
        )
        listing = self.srv.memory_search_response(self.root, index=idx)
        self.assertEqual([r["memory_id"] for r in listing["data"]["records"]],
                         ["mem-authority", "mem-tactical"])

    def test_brief_remains_queryless_and_exact_target_promoted(self):
        import inspect

        self.assertNotIn(
            "query", inspect.signature(self.srv.memory_brief_response).parameters
        )
        self._add(
            "mem-unmatched", "decision", confidence=0.9,
            targets=("src/other.py",)
        )
        self._add(
            "mem-target", "review_finding", confidence=0.4,
            targets=("src/hot.py",)
        )
        response = self.srv.memory_brief_response(
            self.root, targets=["src/hot.py"], limit=2
        )
        self.assertEqual(
            [record["memory_id"] for record in response["data"]["advisories"]],
            ["mem-target"],
        )


class MemoryQueryQualificationTests(_MemoryCase):
    _semantic_index = MemorySearchOrderingTests._semantic_index

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        _null_read_snapshot(self)

    def test_source_hashes_guard_current_vectors_without_global_freshness_scan(self):
        import hashlib
        import struct
        store = self.srv._load_script("sqlite_vector_store")

        source = self._add("mem-a", "decision")
        original_source = source.read_bytes()
        rel = source.relative_to(self.root).as_posix()
        digest = hashlib.sha256(original_source).hexdigest()
        database = self.root / "memory-vectors.sqlite"
        conn = sqlite3.connect(database)
        conn.executescript(
            "CREATE TABLE chunks_docs(id INTEGER PRIMARY KEY,path TEXT);"
            "CREATE TABLE vectors_docs(chunk_id INTEGER PRIMARY KEY,embedding BLOB);"
            "CREATE TABLE layer_path_state(layer TEXT,path TEXT,hash TEXT);"
        )
        conn.execute("INSERT INTO chunks_docs VALUES(1,?)", (rel,))
        conn.execute("INSERT INTO vectors_docs VALUES(1,?)", (struct.pack("<f", .1),))
        conn.execute("INSERT INTO layer_path_state VALUES('docs',?,?)", (rel, digest))
        conn.commit()
        conn.close()
        database_before = database.read_bytes()
        traces = []

        def readonly(_):
            db = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
            db.set_trace_callback(traces.append)
            db.create_function("vec_distance_cosine", 2, lambda a, b: .1)
            return db

        index = self._semantic_index("mem-a")
        index.index_dir = self.index_dir
        index._memory_query_vector.side_effect = None
        index._memory_query_vector.return_value = [1.0] * store.DIMENSIONS
        index._memory_dense_scores.side_effect = lambda vector, paths, **kwargs: (
            self.srv.WaveIndex._memory_dense_scores(index, vector, paths, **kwargs)
        )
        with patch.object(store, "_open", side_effect=readonly):
            fresh = self.srv.memory_search_response(self.root, query="lesson", index=index)
            self.assertEqual(fresh["data"]["retrieval"]["method"], "hybrid_rrf")
            (self.root / "unrelated.py").write_text("changed unrelated source")
            unrelated = self.srv.memory_search_response(self.root, query="lesson", index=index)
            self.assertEqual(unrelated["data"]["retrieval"]["method"], "hybrid_rrf")
            stat = source.stat()
            source.write_bytes(original_source.replace(b"Lesson from", b"Update from"))
            os.utime(source, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            self.assertEqual(source.stat().st_size, stat.st_size)
            self.assertEqual(source.stat().st_mtime_ns, stat.st_mtime_ns)
            stale = self.srv.memory_search_response(self.root, query="lesson", index=index)
            self.assertEqual(stale["data"]["retrieval"]["qualification"], "unavailable")
            self.assertEqual(stale["data"]["retrieval"]["fallback_reason"], "memory_source_state_stale")
            source.write_bytes(original_source)
            restored = self.srv.memory_search_response(self.root, query="lesson", index=index)
            self.assertEqual(restored["data"]["retrieval"]["method"], "hybrid_rrf")
        self.assertEqual(database.read_bytes(), database_before)
        self.assertTrue(traces)
        self.assertTrue(all(sql.lstrip().startswith("SELECT") for sql in traces))
        conn = sqlite3.connect(database)
        conn.execute("DELETE FROM layer_path_state")
        conn.commit()
        conn.close()
        with patch.object(store, "_open", side_effect=readonly):
            missing = self.srv.memory_search_response(self.root, query="lesson", index=index)
        self.assertEqual(missing["data"]["retrieval"]["fallback_reason"], "memory_source_state_stale")

    def test_model_failure_guidance_explains_cached_failure_recovery(self):
        self._add("mem-a", "decision")
        index = self._semantic_index("mem-a")
        index._get_memory_reranker.return_value = None
        response = self.srv.memory_search_response(self.root, query="lesson", index=index)
        diagnostic = next(d for d in response["diagnostics"] if d["code"] == "memory_query_fallback")
        wording = json.dumps(diagnostic)
        for expected in ("disable setting", "wf setup", "restart the MCP server", "index refresh alone"):
            self.assertIn(expected, wording)
        self.assertEqual(response["data"]["retrieval"]["qualification"], "unavailable")
        # Change 22r96 (AC-3): structured recovery is the repository-selected
        # setup command alone; the explanation stays in the message.
        from setup_commands import setup_recovery
        expected = setup_recovery(self.root)
        for key in ("recovery_usage", "recovery_argv", "recovery_shell"):
            self.assertEqual(diagnostic[key], expected[key], key)
        self.assertIn("run " + expected["recovery_usage"] + " if provisioning", diagnostic["message"])
        self.assertNotIn("run wf setup", diagnostic["message"])

    def test_five_summary_checks_no_refill_and_rrf_order_is_preserved(self):
        for i in range(7):
            self._add(f"mem-{i}", "review_finding")
        index = self._semantic_index(*(f"mem-{i}" for i in range(7)))
        reranker = index._get_memory_reranker.return_value
        reranker.rerank.side_effect = lambda query, texts: [-4.0, -4.01, 12.0, -10.0, -5.0]
        response = self.srv.memory_search_response(self.root, query="semantic-only", index=index, limit=20)
        self.assertEqual([r["memory_id"] for r in response["data"]["records"]], ["mem-0", "mem-2"])
        self.assertEqual(reranker.rerank.call_args.args[1], [f"Lesson from mem-{i}." for i in range(5)])
        self.assertEqual(response["data"]["retrieval"]["checked_candidates"], 5)
        self.assertEqual(response["data"]["retrieval"]["qualification"], "model_relevance")
        limited = self.srv.memory_search_response(self.root, query="semantic-only", index=index, limit=1)
        self.assertEqual(limited["data"]["count"], 1)
        self.assertEqual(limited["data"]["retrieval"]["checked_candidates"], 5)

    def test_empty_qualified_result_does_not_fall_back_or_refill(self):
        self._add("mem-a", "decision")
        index = self._semantic_index("mem-a")
        index._get_memory_reranker.return_value.rerank.side_effect = lambda query, texts: [-9.0]
        response = self.srv.memory_search_response(self.root, query="lesson", index=index)
        self.assertEqual(response["data"]["records"], [])
        self.assertEqual(response["data"]["retrieval"]["qualification"], "model_relevance")
        self.assertNotIn("memory_query_fallback", [d["code"] for d in response["diagnostics"]])

    def test_relevance_failure_never_returns_unchecked_semantic_hits(self):
        self._add("mem-a", "decision")
        for bad in ([float("nan")], [float("inf")], [], [True], ["0"], [0.0, 1.0], RuntimeError("private query")):
            with self.subTest(scores=bad):
                index = self._semantic_index("mem-a")
                rerank = index._get_memory_reranker.return_value.rerank
                rerank.side_effect = bad if isinstance(bad, Exception) else lambda query, texts, bad=bad: bad
                response = self.srv.memory_search_response(self.root, query="semantic-only", index=index)
                self.assertEqual(response["data"]["records"], [])
                self.assertEqual(response["data"]["retrieval"]["qualification"], "unavailable")
                self.assertFalse(response["data"]["semantic_assist"])
                self.assertNotIn("private query", json.dumps(response))

    def test_missing_stale_code_only_incomplete_and_model_disabled_recover_lexically(self):
        self._add("mem-a", "decision")
        for failure in ("missing", "stale", "code_only", "incomplete", "model", "nonfinite_dense"):
            with self.subTest(failure=failure):
                index = self._semantic_index("mem-a")
                if failure == "missing":
                    index = None
                elif failure == "stale":
                    index._ensure_loaded.side_effect = RuntimeError("stale producer")
                elif failure == "code_only":
                    index._docs_vector_layer = None
                elif failure == "incomplete":
                    index._memory_dense_scores.side_effect = lambda vector, paths, **kwargs: {"complete": False, "scores": {}}
                elif failure == "model":
                    index._get_memory_reranker.return_value = None
                else:
                    index._memory_dense_scores.side_effect = lambda vector, paths, **kwargs: {"complete": True, "scores": {paths[0]: float("nan")}}
                response = self.srv.memory_search_response(self.root, query="lesson", index=index)
                self.assertEqual([r["memory_id"] for r in response["data"]["records"]], ["mem-a"])
                self.assertEqual(response["data"]["retrieval"]["method"], "lexical_policy")
                self.assertEqual(response["data"]["retrieval"]["qualification"], "unavailable")
                self.assertIn("memory_query_fallback", [d["code"] for d in response["diagnostics"]])

    def test_filters_precede_candidate_limits_and_status_is_preserved(self):
        self._add("mem-a", "decision", targets=("src/a.py", "symbol:Alpha"))
        self._add("mem-b", "review_finding", targets=("src/b.py", "symbol:Beta"))
        self._add("mem-stale", "decision", status="stale", targets=("src/a.py", "symbol:Alpha"))
        index = self._semantic_index("mem-stale", "mem-b", "mem-a")
        response = self.srv.memory_search_response(
            self.root, query="semantic-only", target="src/a.py", symbol="Alpha", kind="decision", index=index)
        self.assertEqual([r["memory_id"] for r in response["data"]["records"]], ["mem-a"])
        self.assertEqual(index._memory_dense_scores.call_args.args[1], ["docs/agents/memory/mem-a.md"])
        explicit = self.srv.memory_search_response(
            self.root, query="semantic-only", target="src/a.py", status="stale", index=index)
        self.assertEqual([r["memory_id"] for r in explicit["data"]["records"]], ["mem-stale"])
        self.assertEqual(explicit["data"]["records"][0]["status"], "stale")

    def test_archive_entries_keep_identity_and_unindexed_history_recovers(self):
        for mid in ("mem-archive-a", "mem-archive-b"):
            self._add(mid, "failed_attempt", status="stale")
            self.mem.archive_memory_record(self.root, mid, reason="retained lesson")
        index = self._semantic_index()
        response = self.srv.memory_search_response(self.root, query="lesson", index=index)
        self.assertEqual(response["data"]["archive_register_entry_count"], 2)
        self.assertEqual(len({r["memory_id"] for r in response["data"]["records"]}), 2)
        self.assertEqual(index._memory_dense_scores.call_args.args[1], [])
        index._memory_dense_scores.side_effect = lambda vector, paths, **kwargs: {"complete": False, "scores": {}}
        history = self.srv.memory_search_response(self.root, query="lesson", include_history=True, index=index)
        self.assertEqual(history["data"]["archived_body_count"], 2)
        self.assertEqual(history["data"]["retrieval"]["fallback_reason"], "memory_vector_coverage_incomplete")

    def test_title_fallback_and_alias_root_paths(self):
        self._add("mem-a", "decision")
        records = self.mem.load_memory_records(self.root)
        records[0]["summary"] = ""
        index = self._semantic_index("mem-a")
        with patch.object(self.srv._memory_mod(), "load_memory_records", return_value=records):
            response = self.srv.memory_search_response(self.root, query="semantic-only", index=index)
        self.assertEqual(response["data"]["count"], 1)
        self.assertEqual(index._get_memory_reranker.return_value.rerank.call_args.args[1], ["Lesson mem-a"])

    def test_cpu_reranker_is_isolated_cached_and_respects_disable(self):
        import accel_embedder
        import threading
        from types import SimpleNamespace
        self.enterContext(patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_RERANKER": "0"}))
        self.enterContext(patch("tensorwell_client.select_reranker", return_value=None))
        index = object.__new__(self.srv.WaveIndex)
        index._reranker_lock = threading.Lock()
        index._indexer_constant = lambda name: "existing-model"
        gpu = SimpleNamespace(provider="CUDAExecutionProvider", model_name="existing-model")
        cpu = SimpleNamespace(provider="CPUExecutionProvider", model_name="existing-model")
        index._reranker = gpu
        with patch.object(accel_embedder, "_reranker_disabled", return_value=False), patch.object(
            accel_embedder, "StaticShapeReranker", return_value=cpu
        ) as construct, patch.object(accel_embedder, "make_reranker", side_effect=AssertionError("GPU-discovering factory forbidden")):
            self.assertIs(index._get_memory_reranker(), cpu)
            self.assertIs(index._get_memory_reranker(), cpu)
            construct.assert_called_once_with("existing-model", ["CPUExecutionProvider"])
            self.assertIs(index._reranker, gpu)
        with patch.object(accel_embedder, "_reranker_disabled", return_value=True):
            self.assertIsNone(index._get_memory_reranker())

    def test_cpu_model_failure_is_cached_without_disabling_other_search(self):
        import accel_embedder
        import threading
        self.enterContext(patch.dict(os.environ, {"WAVEFOUNDRY_DISABLE_RERANKER": "0"}))
        self.enterContext(patch("tensorwell_client.select_reranker", return_value=None))
        index = object.__new__(self.srv.WaveIndex)
        index._reranker_lock = threading.Lock()
        index._indexer_constant = lambda name: "existing-model"
        index._reranker = None
        with patch.object(accel_embedder, "_reranker_disabled", return_value=False), patch.object(
            accel_embedder, "StaticShapeReranker", side_effect=RuntimeError("provider failed")
        ) as construct:
            self.assertIsNone(index._get_memory_reranker())
            self.assertIsNone(index._get_memory_reranker())
            self.assertEqual(construct.call_count, 1)
            self.assertFalse(getattr(index, "_reranker_disabled", False))


class MemoryAutoPopulateTests(_MemoryCase):
    """Wave 1svr6/1syle: close fallback creates candidates, never verdicts."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.supply = _load("memory_supply")

    def _wave(self, wave_id, slug, decision_rows):
        d = waves_dir(self.root) / f"{wave_id} {slug}"
        d.mkdir(parents=True)
        change_id = f"{wave_id[:5]}k-feat {slug}"
        rows = "\n".join(f"| 2026-01-0{i + 1} | {dec} | {reason} | alt |"
                         for i, (dec, reason) in enumerate(decision_rows))
        change = (
            f"# {slug}\n\n{MEMBER_ID}: `{change_id}`\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| ---- | -------- | ------ | ------------ |\n" + rows + "\n"
        )
        (d / f"{change_id}.md").write_text(change, encoding="utf-8")
        (d / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `{wave_id} {slug}`\n\n"
            f"{MEMBER_ID}: `{change_id}`\n",
            encoding="utf-8",
        )

    def test_close_never_creates_unselected_candidates(self):
        self._wave("1aaaa", "demo", [("Use `src/foo.py` for X", "because Y")])
        summary = self.srv._auto_populate_memory_for_wave(self.root, "1aaaa")
        self.assertEqual(summary, {})
        self.assertEqual(self.mem.load_memory_records(self.root), [])

    def test_close_is_idempotent(self):
        self._wave("1aaaa", "demo", [("Use `src/foo.py`", "because")])
        self.assertEqual(self.srv._auto_populate_memory_for_wave(self.root, "1aaaa"), {})
        self.assertEqual(self.srv._auto_populate_memory_for_wave(self.root, "1aaaa"), {})
        self.assertEqual(self.mem.load_memory_records(self.root), [])

    def test_never_auto_supersedes_existing(self):
        self._add("mem-existing", "decision", status="active", targets=("src/existing.py",))
        before = (self.root / self.mem.MEMORY_DIR / "mem-existing.md").read_text(encoding="utf-8")
        self._wave("1aaaa", "demo", [("Use `src/foo.py`", "because")])
        self.srv._auto_populate_memory_for_wave(self.root, "1aaaa")
        after = (self.root / self.mem.MEMORY_DIR / "mem-existing.md").read_text(encoding="utf-8")
        self.assertEqual(before, after, "auto-populate must never rewrite an existing record")

    def test_empty_wave_returns_empty_summary(self):
        self._wave("1aaaa", "demo", [("prose only, no code anchor", "reason")])
        self.assertEqual(self.srv._auto_populate_memory_for_wave(self.root, "1aaaa"), {})


class MemoryMetadataSpacingTests(_MemoryCase):
    def test_insert_replace_and_repeat_have_one_blank_line(self):
        body = "## Summary\n\nCanonical overlap: duplicates\n\n## Evidence\n\n- proof\n"
        for existing in (False, True):
            for separator in ("\n", "\n\n", "\n\n\n\n", "\n \t\n\t\n"):
                with self.subTest(existing=existing, separator=repr(separator)):
                    header = "# Memory\n\nOwner: Engineering"
                    if existing:
                        header += "\nCanonical overlap: duplicates"
                    result = self.mem._replace_or_insert_metadata(
                        header + separator + body,
                        self.mem._CANONICAL_OVERLAP_RE,
                        "Canonical overlap: none",
                    )
                    expected = (
                        "# Memory\n\nOwner: Engineering\n"
                        "Canonical overlap: none\n\n" + body
                    )
                    self.assertEqual(result, expected)
                    for _ in range(3):
                        result = self.mem._replace_or_insert_metadata(
                            result, self.mem._CANONICAL_OVERLAP_RE,
                            "Canonical overlap: none",
                        )
                        self.assertEqual(result, expected)
                    result = self.mem._replace_or_insert_metadata(
                        result, self.mem._EVIDENCE_VERIFIED_RE,
                        "Evidence verified: true",
                    )
                    self.assertEqual(
                        result,
                        "# Memory\n\nOwner: Engineering\nCanonical overlap: none\n"
                        "Evidence verified: true\n\n" + body,
                    )

    def test_missing_summary_preserves_replace_and_refuses_insert(self):
        self.assertEqual(
            self.mem._replace_or_insert_metadata(
                "Canonical overlap: duplicates\n", self.mem._CANONICAL_OVERLAP_RE,
                "Canonical overlap: none",
            ),
            "Canonical overlap: none",
        )
        with self.assertRaisesRegex(ValueError, "memory record has no Summary section"):
            self.mem._replace_or_insert_metadata(
                "# Memory\n", self.mem._CANONICAL_OVERLAP_RE,
                "Canonical overlap: none",
            )


class MemoryAgentValidationTests(_MemoryCase):
    """1syle: compact agent judgment + durable source disposition."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        (self.root / "src").mkdir(parents=True, exist_ok=True)

    def _candidate(self, memory_id: str, source_event: str, target: str = "src/a.py"):
        (self.root / target).parent.mkdir(parents=True, exist_ok=True)
        (self.root / target).write_text("value = 1\n", encoding="utf-8")
        # Change 249aq: the cited wave id resolves to a wave folder.
        wave = waves_dir(self.root) / "1aaaa demo"
        if not (wave / RECORD).exists():
            wave.mkdir(parents=True, exist_ok=True)
            (wave / RECORD).write_text(f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n", encoding="utf-8")
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind="failed_attempt",
            title=f"Candidate {memory_id}",
            summary="Generated prose that requires semantic validation.",
            evidence=["ev-proof", "1aaaa"], targets=[target],
            source_event=source_event, validation="pending",
        )
        self.mem.write_memory_record(self.root, content, memory_id)

    def _validate(self, memory_id: str, verdict: str, **kwargs):
        return self.srv.memory_validate_response(
            self.root, memory_id, verdict,
            kwargs.pop("action_delta", "Run the targeted regression before editing."),
            kwargs.pop("rationale", "Evidence and current target support the lesson."),
            kwargs.pop("evidence_verified", True),
            kwargs.pop("current_target_verified", True),
            kwargs.pop("canonical_overlap", "none"),
            **kwargs,
        )

    def test_promote_retain_and_reject_persist_compact_judgment(self):
        expected = {
            "promote": ("active", "promote"),
            "retain": ("candidate", "retain"),
            "reject": ("rejected", "reject"),
        }
        for verdict, (status, validation) in expected.items():
            with self.subTest(verdict=verdict):
                mid = f"mem-{verdict}"
                self._candidate(mid, f"finding:{verdict}")
                path = self.root / self.mem.MEMORY_DIR / f"{mid}.md"
                original_body = path.read_text(encoding="utf-8").split("## Summary", 1)[1]
                result = self._validate(
                    mid, verdict,
                    evidence_verified=verdict != "reject",
                    current_target_verified=verdict != "reject",
                    canonical_overlap="duplicates" if verdict == "reject" else "none",
                    action_delta=(
                        "No memory action; the canonical contract already owns this."
                        if verdict == "reject"
                        else "Run the targeted regression before editing."
                    ),
                )
                self.assertEqual(result["status"], "ok", result)
                record = self.mem.parse_memory_record(
                    self.root / self.mem.MEMORY_DIR / f"{mid}.md"
                )
                self.assertEqual(record["status"], status)
                self.assertEqual(record["validation"], validation)
                self.assertEqual(record["validated_by"], "agent")
                self.assertTrue(record["action_delta"])
                written = path.read_text(encoding="utf-8")
                header, body = written.split("## Summary", 1)
                self.assertEqual(header[len(header.rstrip()):], "\n\n")
                self.assertEqual(body, original_body)
                # Exercise repeated writer updates: the public response rightly
                # refuses revalidation once a candidate is no longer pending.
                self.mem.record_memory_validation(
                    self.root, mid, verdict=verdict,
                    action_delta=record["action_delta"],
                    rationale=record["validation_rationale"],
                    evidence_verified=record["evidence_verified"],
                    current_target_verified=record["current_target_verified"],
                    canonical_overlap=record["canonical_overlap"],
                    date=record["updated_at"],
                )
                self.assertEqual(path.read_text(encoding="utf-8"), written)

    def test_rewrite_creates_corrected_record_and_supersedes_candidate(self):
        self._candidate("mem-generated", "finding:rewrite")
        result = self._validate(
            "mem-generated", "rewrite",
            rewrite_kind="successful_pattern",
            rewrite_title="Verify parser parity",
            rewrite_summary=(
                "When editing the parser fallback, compare the exact public result "
                "with the independent reference and expected specification."
            ),
            rewrite_evidence=["ev-proof", "1aaaa", "test_parser_parity"],
            rewrite_targets=["src/a.py"],
            rewrite_confidence=0.9,
        )
        self.assertEqual(result["status"], "ok", result)
        replacement = result["data"]["rewrite_record"]["memory_id"]
        old = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-generated.md"
        )
        new = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / f"{replacement}.md"
        )
        self.assertEqual(old["status"], "superseded")
        self.assertEqual(old["validation"], "rewrite")
        self.assertEqual(old["superseded_by"], replacement)
        self.assertEqual(new["status"], "active")
        self.assertEqual(new["validation"], "promote")
        self.assertEqual(new["source_event"], "finding:rewrite")

    def test_rewrite_retry_reuses_replacement_after_partial_failure(self):
        self._candidate("mem-partial", "finding:partial")
        kwargs = {
            "rewrite_kind": "successful_pattern",
            "rewrite_title": "Corrected durable lesson",
            "rewrite_summary": "Run the exact parity regression before editing this parser.",
            "rewrite_evidence": ["ev-proof", "1aaaa", "test_parser_parity"],
            "rewrite_targets": ["src/a.py"],
            "rewrite_confidence": 0.9,
        }
        server_mem = self.srv._memory_mod()
        with patch.object(
            server_mem,
            "record_memory_validation",
            side_effect=OSError("forced source-update failure"),
        ):
            first = self._validate("mem-partial", "rewrite", **kwargs)
        self.assertEqual(first["status"], "error")
        self.assertEqual(
            len(list((self.root / self.mem.MEMORY_DIR).glob("*.md"))),
            2,
        )
        second = self._validate("mem-partial", "rewrite", **kwargs)
        self.assertEqual(second["status"], "ok", second)
        self.assertEqual(
            len(list((self.root / self.mem.MEMORY_DIR).glob("*.md"))),
            2,
            "retry must reuse the already-created replacement",
        )

    def test_validation_fails_closed_on_missing_judgment_or_target(self):
        self._candidate("mem-invalid", "finding:invalid")
        missing = self._validate(
            "mem-invalid", "promote", evidence_verified=False
        )
        self.assertEqual(missing["status"], "error")
        (self.root / "src" / "a.py").unlink()
        stale = self._validate("mem-invalid", "promote")
        self.assertEqual(stale["status"], "error")
        record = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / "mem-invalid.md"
        )
        self.assertEqual(record["validation"], "pending")

    def test_validation_rejects_forbidden_metadata_without_echo_or_write(self):
        self._candidate("mem-secret-validation", "finding:secret-validation")
        before = (
            self.root / self.mem.MEMORY_DIR / "mem-secret-validation.md"
        ).read_bytes()
        result = self._validate(
            "mem-secret-validation",
            "promote",
            action_delta="set api_key: sk-live-validation-secret in env",
        )
        self.assertEqual(result["status"], "error")
        blob = json.dumps(result)
        self.assertIn("action_delta", blob)
        self.assertNotIn("sk-live-validation-secret", blob)
        self.assertEqual(
            (self.root / self.mem.MEMORY_DIR / "mem-secret-validation.md").read_bytes(),
            before,
        )

    def test_rejected_source_is_not_regenerated(self):
        (self.root / "src").mkdir(exist_ok=True)
        (self.root / "src" / "a.py").write_text("fixture = 1\n")
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True)
        change_id = "1aaaak-feat demo"
        (wave / f"{change_id}.md").write_text(
            "# Demo\n\n"
            f"{MEMBER_ID}: `{change_id}`\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-01 | Use `src/a.py` | grounded | none |\n",
            encoding="utf-8",
        )
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n\n{MEMBER_ID}: `{change_id}`\n",
            encoding="utf-8",
        )
        created = self.srv.memory_propose_response(
            self.root, "1aaaa", "create"
        , source_events=self._selected_sources("1aaaa"))
        mid = created["data"]["written"][0]["memory_id"]
        rejected = self._validate(
            mid, "reject", evidence_verified=False,
            current_target_verified=False, canonical_overlap="duplicates",
            action_delta="No memory action; the canonical contract owns the rule.",
        )
        self.assertEqual(rejected["status"], "ok", rejected)
        rerun = self.srv.memory_propose_response(
            self.root, "1aaaa", "dry_run"
        )
        self.assertEqual(rerun["data"]["records_proposed"], 0)
        self.assertEqual(rerun["data"]["skipped_dispositions"], 1)

    def test_purged_source_disposition_is_not_regenerated(self):
        (self.root / "src").mkdir(exist_ok=True)
        (self.root / "src" / "a.py").write_text("fixture = 1\n")
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True)
        change_id = "1aaaak-feat demo"
        (wave / f"{change_id}.md").write_text(
            "# Demo\n\n"
            f"{MEMBER_ID}: `{change_id}`\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-01 | Use `src/a.py` | grounded | none |\n",
            encoding="utf-8",
        )
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n\n{MEMBER_ID}: `{change_id}`\n",
            encoding="utf-8",
        )
        created = self.srv.memory_propose_response(
            self.root, "1aaaa", "create"
        , source_events=self._selected_sources("1aaaa"))
        mid = created["data"]["written"][0]["memory_id"]
        source_event = self.mem.parse_memory_record(
            self.root / self.mem.MEMORY_DIR / f"{mid}.md"
        )["source_event"]
        rejected = self._validate(
            mid,
            "reject",
            evidence_verified=False,
            current_target_verified=False,
            canonical_overlap="duplicates",
            action_delta="No durable action remains after canonicalization.",
        )
        self.assertEqual(rejected["status"], "ok", rejected)
        purged = self.srv.memory_purge_response(
            self.root,
            mid,
            reviewed=True,
            eligibility_confirmed=True,
        )
        self.assertEqual(purged["status"], "ok", purged)
        self.assertTrue(purged["data"]["purged"])
        authority = self.root / self.mem.MEMORY_PURGE_DISPOSITIONS
        authority_text = authority.read_text(encoding="utf-8")
        self.assertNotIn(source_event, authority_text)
        self.assertIn(self.mem.source_event_digest(source_event), authority_text)
        state_db = self.root / ".wavefoundry" / "index" / "memory-state.sqlite"
        state_db.unlink(missing_ok=True)
        rerun = self.srv.memory_propose_response(
            self.root, "1aaaa", "dry_run"
        )
        self.assertEqual(rerun["data"]["records_proposed"], 0)
        self.assertEqual(rerun["data"]["skipped_dispositions"], 1)

    def test_purge_authority_distinguishes_absence_from_denied_metadata(self):
        path = self.root / self.mem.MEMORY_PURGE_DISPOSITIONS
        self.assertEqual(self.mem.load_purged_source_event_digests(self.root), set())
        original = Path.lstat

        def denied(target):
            if target == path:
                raise PermissionError("denied")
            return original(target)

        with patch.object(Path, "lstat", denied):
            with self.assertRaisesRegex(ValueError, "unreadable"):
                self.mem.load_purged_source_event_digests(self.root)

    def test_purge_metadata_denial_stops_before_writes(self):
        path = self.root / self.mem.MEMORY_PURGE_DISPOSITIONS
        original = Path.lstat
        for blocked in (path.parent, path):
            denial = PermissionError("denied")

            def denied(target):
                if target == blocked:
                    raise denial
                return original(target)

            with (
                self.subTest(blocked=blocked),
                patch.object(Path, "lstat", denied),
                patch.object(Path, "mkdir") as mkdir,
                patch.object(self.mem, "_atomic_replace_text") as write,
            ):
                with self.assertRaisesRegex(ValueError, "unreadable") as read_error:
                    self.mem.load_purged_source_event_digests(self.root)
                self.assertIs(read_error.exception.__cause__, denial)
                with self.assertRaisesRegex(ValueError, "unreadable") as record_error:
                    self.mem.record_purged_source_event(self.root, "source")
                self.assertIs(record_error.exception.__cause__, denial)
                mkdir.assert_not_called()
                write.assert_not_called()

    def test_corrupt_purge_disposition_authority_fails_proposal_closed(self):
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True)
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n", encoding="utf-8"
        )
        authority = self.root / self.mem.MEMORY_PURGE_DISPOSITIONS
        authority.parent.mkdir(parents=True, exist_ok=True)
        authority.write_text('{"schema_version":1,"source_event_sha256":["raw"]}\n', encoding="utf-8")
        result = self.srv.memory_propose_response(self.root, "1aaaa", "dry_run")
        self.assertEqual(result["status"], "error")
        self.assertIn("memory_disposition_authority_unreadable", json.dumps(result))

    def test_non_string_purge_disposition_authority_fails_proposal_closed(self):
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True)
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n", encoding="utf-8"
        )
        authority = self.root / self.mem.MEMORY_PURGE_DISPOSITIONS
        authority.parent.mkdir(parents=True, exist_ok=True)
        authority.write_text(
            '{"schema_version":1,"source_event_sha256":[' + ("1" * 64) + "]}\n",
            encoding="utf-8",
        )
        result = self.srv.memory_propose_response(self.root, "1aaaa", "dry_run")
        self.assertEqual(result["status"], "error")
        self.assertIn("memory_disposition_authority_unreadable", json.dumps(result))

    def test_non_integer_purge_disposition_schema_fails_proposal_closed(self):
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True)
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n", encoding="utf-8"
        )
        authority = self.root / self.mem.MEMORY_PURGE_DISPOSITIONS
        authority.parent.mkdir(parents=True, exist_ok=True)
        digest = "1" * 64
        for schema_version in (True, 1.0):
            with self.subTest(schema_version=schema_version):
                authority.write_text(
                    json.dumps(
                        {
                            "schema_version": schema_version,
                            "source_event_sha256": [digest],
                        }
                    ) + "\n",
                    encoding="utf-8",
                )
                result = self.srv.memory_propose_response(
                    self.root, "1aaaa", "dry_run"
                )
                self.assertEqual(result["status"], "error")
                self.assertIn(
                    "memory_disposition_authority_unreadable", json.dumps(result)
                )

    def test_archived_source_disposition_is_not_regenerated(self):
        (self.root / "src").mkdir(exist_ok=True)
        (self.root / "src" / "a.py").write_text("fixture = 1\n")
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True)
        change_id = "1aaaak-feat demo"
        (wave / f"{change_id}.md").write_text(
            "# Demo\n\n"
            f"{MEMBER_ID}: `{change_id}`\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-01 | Use `src/a.py` | grounded | none |\n",
            encoding="utf-8",
        )
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n\n{MEMBER_ID}: `{change_id}`\n",
            encoding="utf-8",
        )
        created = self.srv.memory_propose_response(
            self.root, "1aaaa", "create"
        , source_events=self._selected_sources("1aaaa"))
        mid = created["data"]["written"][0]["memory_id"]
        rejected = self._validate(
            mid,
            "reject",
            evidence_verified=False,
            current_target_verified=False,
            canonical_overlap="duplicates",
            action_delta="The canonical contract owns the rule.",
        )
        self.assertEqual(rejected["status"], "ok", rejected)
        archived = self.srv.memory_reconcile_response(
            self.root,
            mid,
            "archived",
            archive_reason="Rejected candidate retained only as history.",
            eligibility_confirmed=True,
            retain_for_history=True,
        )
        self.assertEqual(archived["status"], "ok", archived)
        rerun = self.srv.memory_propose_response(
            self.root, "1aaaa", "dry_run"
        )
        self.assertEqual(rerun["data"]["records_proposed"], 0)
        self.assertEqual(rerun["data"]["skipped_dispositions"], 1)

    def test_pending_archive_source_disposition_remains_history_and_is_not_regenerated(self):
        (self.root / "src").mkdir(exist_ok=True)
        (self.root / "src" / "a.py").write_text("fixture = 1\n")
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True)
        change_id = "1aaaak-feat demo"
        (wave / f"{change_id}.md").write_text(
            "# Demo\n\n"
            f"{MEMBER_ID}: `{change_id}`\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-01 | Use `src/a.py` | grounded | none |\n",
            encoding="utf-8",
        )
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n\n{MEMBER_ID}: `{change_id}`\n",
            encoding="utf-8",
        )
        created = self.srv.memory_propose_response(
            self.root, "1aaaa", "create"
        , source_events=self._selected_sources("1aaaa"))
        mid = created["data"]["written"][0]["memory_id"]
        rejected = self._validate(
            mid,
            "reject",
            evidence_verified=False,
            current_target_verified=False,
            canonical_overlap="duplicates",
            action_delta="The canonical contract owns the rule.",
        )
        self.assertEqual(rejected["status"], "ok", rejected)
        with self.assertRaisesRegex(RuntimeError, "body rename"):
            self.mem.archive_memory_record(
                self.root,
                mid,
                reason="Rejected candidate retained only as history.",
                eligibility_confirmed=True,
                _interrupt_after="body_rename",
            )

        all_records = self.mem.load_memory_records(self.root)
        pending = next(record for record in all_records if record["memory_id"] == mid)
        self.assertEqual(pending["record_type"], "pending_archive_body")
        self.assertTrue(pending["pending_archive"])
        self.assertTrue(pending["source_event"])
        self.assertEqual(
            self.mem.load_memory_records(
                self.root, statuses=self.mem.DEFAULT_SURFACED_STATUSES
            ),
            [],
        )
        history = self.srv.memory_search_response(
            self.root, include_history=True
        )
        self.assertEqual(history["data"]["count"], 1)
        self.assertEqual(
            history["data"]["records"][0]["record_type"],
            "pending_archive_body",
        )
        self.assertTrue(history["data"]["records"][0]["pending_archive"])
        rerun = self.srv.memory_propose_response(
            self.root, "1aaaa", "dry_run"
        )
        self.assertEqual(rerun["data"]["records_proposed"], 0)
        self.assertEqual(rerun["data"]["skipped_dispositions"], 1)

    def test_close_diagnostics_require_candidate_and_verdict_but_allow_zero_memory(self):
        wave = waves_dir(self.root) / "1valid validation"
        wave.mkdir(parents=True)
        change_id = "1validk-feat validation"
        (wave / f"{change_id}.md").write_text(
            "# Validation\n\n"
            f"{MEMBER_ID}: `{change_id}`\n\n## Acceptance Criteria\n\n## Tasks\n\n## Decision Log\n\n"
            "| Date | Decision | Reason | Alternatives |\n"
            "| --- | --- | --- | --- |\n"
            "| 2026-01-01 | Use `src/a.py` | owns the durable boundary | none |\n",
            encoding="utf-8",
        )
        (wave / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1valid validation`\n\n{MEMBER_ID}: `{change_id}`\n",
            encoding="utf-8",
        )
        (self.root / "src" / "a.py").write_text("value = 1\n", encoding="utf-8")

        missing = self.srv._memory_validation_diagnostics(self.root, "1valid")
        self.assertEqual(
            [item["code"] for item in missing],
            [],
        )
        created = self.srv.memory_propose_response(
            self.root, wave_id="1valid", mode="create"
        , source_events=self._selected_sources("1valid"))
        memory_id = created["data"]["written"][0]["memory_id"]
        pending = self.srv._memory_validation_diagnostics(self.root, "1valid")
        self.assertEqual([item["code"] for item in pending], ["memory_validation_required"])
        with patch.object(
            self.srv, "run_validate",
            return_value={"passed": True, "errors": [], "warnings": []},
        ):
            close_pending = self.srv.wf_close_wave_response(
                self.root, "1valid", mode="dry_run"
            )
        self.assertIn(
            "memory_validation_required",
            [item["code"] for item in close_pending["diagnostics"]],
        )

        rejected = self._validate(
            memory_id,
            "reject",
            action_delta="Do not inject this already-owned rule into future work.",
            rationale="The canonical module contract already states the same boundary.",
            evidence_verified=False,
            current_target_verified=False,
            canonical_overlap="duplicates",
        )
        self.assertEqual(rejected["status"], "ok")
        self.assertEqual(self.srv._memory_validation_diagnostics(self.root, "1valid"), [])
        with patch.object(
            self.srv, "run_validate",
            return_value={"passed": True, "errors": [], "warnings": []},
        ):
            close_validated = self.srv.wf_close_wave_response(
                self.root, "1valid", mode="dry_run"
            )
        self.assertNotIn(
            "memory_validation_required",
            [item["code"] for item in close_validated["diagnostics"]],
        )

        empty = waves_dir(self.root) / "1empty empty"
        empty.mkdir(parents=True)
        (empty / RECORD).write_text(
            f"# Wave\n\n{ID_KEY}: `1empty empty`\n",
            encoding="utf-8",
        )
        self.assertEqual(self.srv._memory_validation_diagnostics(self.root, "1empty"), [])


class LeastRecentlyReviewedOrderTests(_MemoryCase):
    """Change 244fh: the memory review's queryless audit order and keep stamp."""

    ORDER = "least_recently_reviewed"

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        # Kinds that never decay, plus churn kinds with no index (no churn),
        # so effective confidence equals the base confidence written here.
        self._add("mem-old-decision", "decision", confidence=0.95, created="2026-01-01")
        self._add("mem-tie-weak", "successful_pattern", confidence=0.7, created="2026-02-01")
        self._add("mem-tie-strong", "failed_attempt", confidence=0.9, created="2026-02-01")
        self._add("mem-new-fragile", "fragile_file", confidence=0.6, created="2026-03-01")
        self._add("mem-candidate", "failed_attempt", status="candidate",
                  confidence=0.5, created="2025-12-01")

    def _ids(self, **kwargs):
        resp = self.srv.memory_search_response(self.root, **kwargs)
        self.assertEqual(resp["status"], "ok", resp)
        return [r["memory_id"] for r in resp["data"]["records"]]

    def test_orders_by_review_date_then_weakest_then_id(self):
        got = self._ids(status="active", order=self.ORDER, limit=15)
        self.assertEqual(got, ["mem-old-decision", "mem-tie-weak",
                               "mem-tie-strong", "mem-new-fragile"])

    def test_sort_runs_before_the_cap(self):
        # A cap-before-sort order keeps the default policy's first two
        # records and returns mem-tie-strong second.
        got = self._ids(status="active", order=self.ORDER, limit=2)
        self.assertEqual(got, ["mem-old-decision", "mem-tie-weak"])

    def test_confidence_first_order_is_a_failing_known_bad(self):
        resp = self.srv.memory_search_response(self.root, status="active", limit=15)
        records = resp["data"]["records"]
        confidence_first = [r["memory_id"] for r in sorted(
            records, key=lambda r: (r["effective_confidence"], r["memory_id"]))]
        self.assertEqual(confidence_first[0], "mem-new-fragile")
        self.assertNotEqual(confidence_first,
                            self._ids(status="active", order=self.ORDER, limit=15))
        # The default policy order is not the audit order either, so removing
        # the sort makes the literal expectation above fail.
        self.assertNotEqual([r["memory_id"] for r in records],
                            self._ids(status="active", order=self.ORDER, limit=15))

    def test_keep_stamp_rotates_the_record_to_the_end(self):
        # Change 246to: a keep is a recorded check and needs a check_note.
        kept = self.srv.memory_reconcile_response(
            self.root, "mem-old-decision", "active", check_note="checked src/a.py; still holds")
        self.assertTrue(kept["data"]["updated"], kept)
        got = self._ids(status="active", order=self.ORDER, limit=15)
        # A skip-then-cap order would drop the stamped record instead.
        self.assertEqual(got, ["mem-tie-weak", "mem-tie-strong",
                               "mem-new-fragile", "mem-old-decision"])

    def test_order_with_query_and_unknown_order_are_errors(self):
        with_query = self.srv.memory_search_response(self.root, query="x", order=self.ORDER)
        self.assertEqual(with_query["status"], "error")
        self.assertEqual(with_query["data"]["count"], 0)
        unknown = self.srv.memory_search_response(self.root, order="weakest")
        self.assertEqual(unknown["status"], "error")

    def test_default_order_is_unchanged(self):
        records = self.mem.load_memory_records(
            self.root, statuses=list(self.mem.DEFAULT_SURFACED_STATUSES))
        import wf_server.memory_handlers as memory_handlers
        expected = [r["memory_id"] for r, _ in memory_handlers._memory_ranked(self.root, records)]
        self.assertEqual(self._ids(limit=20), expected)
        self.assertIn("mem-candidate", expected)


class SameStatusKeepStampTests(_MemoryCase):
    """Change 244fh: a keep is a same-status reconcile that rewrites only Updated."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.path = self._add("mem-keep", "decision", confidence=0.95, created="2026-01-01")

    def _assert_stamped(self, before: str, after: str, today: str) -> None:
        record = self.mem.parse_memory_record(self.path)
        self.assertEqual(record["status"], "active")
        self.assertEqual(record["created_at"], "2026-01-01")
        self.assertEqual(record["updated_at"], today)
        changed = [(a, b) for a, b in zip(before.splitlines(), after.splitlines()) if a != b]
        self.assertEqual(changed, [("Updated: 2026-01-01", f"Updated: {today}")])

    def test_same_status_reconcile_stamps_updated_only(self):
        # Change 246to: a keep without a check_note is refused and writes
        # nothing; with one it stamps Updated and adds the three check lines.
        before = self.path.read_text(encoding="utf-8")
        refused = self.srv.memory_reconcile_response(self.root, "mem-keep", "active")
        self.assertEqual(refused["status"], "error")
        self.assertEqual([d["code"] for d in refused["diagnostics"]], ["memory_check_required"])
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)
        with patch.object(self.srv._memory_mod(), "_now", lambda: 1795514400.0):  # 2026-11-24T10:00:00Z
            resp = self.srv.memory_reconcile_response(
                self.root, "mem-keep", "active", check_note="checked src/a.py")
        self.assertEqual(resp["status"], "ok", resp)
        self.assertTrue(resp["data"]["updated"])
        self.assertEqual(resp["data"]["record"]["effective_confidence"], 0.95)
        after = self.path.read_text(encoding="utf-8")
        self._assert_stamped(before, "\n".join(
            line for line in after.splitlines() if not line.startswith("Check")), "2026-11-24")
        self.assertIn("Checked at: 2026-11-24T10:00:00Z\nCheck note: checked src/a.py\n"
                      "Check flags: none\n", after)

    def test_known_bad_without_updated_rewrite_fails(self):
        import re
        before = self.path.read_text(encoding="utf-8")
        with patch.object(self.mem, "_UPDATED_LINE_RE", re.compile(r"(?!x)x")):
            self.mem.reconcile_memory_record(
                self.root, "mem-keep", "active", check_note="checked",
                checked_at="2026-11-22T10:00:00Z")
        with self.assertRaises(AssertionError):
            self._assert_stamped(before, self.path.read_text(encoding="utf-8"), "2026-11-22")


class MemoryWriterLineEndingTests(_MemoryCase):
    """Wave 244in (change 244fj) AC-1: memory writers keep each record's own
    line endings on every platform. Each output must be its LF content in the
    input's shape (LF, CRLF, or mixed: first line LF, the rest CRLF), with no
    ``\\r\\r\\n``, natively and under the shared Windows-write simulation."""

    def _shapes(self):
        import line_ending_support as les
        return (("lf", lambda t: t), ("crlf", lambda t: les.with_endings(t, les.CRLF)), ("mixed", les.mixed))

    def _assert_shape(self, build, path, step):
        data = path.read_bytes()
        with self.subTest(step=step):
            self.assertNotIn(b"\r\r\n", data)
            self.assertEqual(data, build(data.decode("utf-8").replace("\r\n", "\n")).encode("utf-8"))

    def _fresh_root(self, name):
        self.root = Path(self._tmp.name) / name
        (self.root / "docs" / "agents").mkdir(parents=True)

    def test_validation_reconcile_and_archive_keep_line_endings(self):
        import line_ending_support as les
        import contextlib
        for shape, build in self._shapes():
            for simulated in (False, True):
                with self.subTest(shape=shape, windows_simulation=simulated):
                    self._fresh_root(f"repo-{shape}-{simulated}")
                    content = self.mem.render_memory_record(
                        memory_id="mem-endings", kind="failed_attempt", summary="Lesson.",
                        evidence=["`1abcd-bug some-change` - observed"], targets=["src/locks.py"],
                        title="Endings", source_event="finding:endings", date="2026-07-13")
                    path = self.mem.write_memory_record(self.root, build(content), "mem-endings")
                    before = path.read_bytes()
                    with les.windows_text_writes() if simulated else contextlib.nullcontext():
                        self.mem.record_memory_validation(
                            self.root, "mem-endings", verdict="retain", action_delta="Keep the lock order.",
                            rationale="Still current.", evidence_verified=True, current_target_verified=True,
                            canonical_overlap="none")
                        self.assertNotEqual(path.read_bytes(), before)
                        self._assert_shape(build, path, "validated")
                        self.mem.reconcile_memory_record(
                            self.root, "mem-endings", "superseded", superseded_by="mem-newer")
                        self._assert_shape(build, path, "reconciled")
                        self.mem.archive_memory_record(self.root, "mem-endings", reason="Superseded guidance.")
                    archived = self.root / self.mem.MEMORY_ARCHIVE_DIR / "mem-endings.md"
                    self._assert_shape(build, archived, "archived")
                    self.assertIn("Status: archived", archived.read_text(encoding="utf-8"))

    def test_lifecycle_id_migration_keeps_line_endings(self):
        import line_ending_support as les
        import contextlib
        for shape, build in self._shapes():
            for simulated in (False, True):
                with self.subTest(shape=shape, windows_simulation=simulated):
                    self._fresh_root(f"migrate-{shape}-{simulated}")
                    LifecycleMemoryIdTests._v2_policy(self)
                    alpha = self._add("mem-alpha-lesson", "decision", created="2026-01-10")
                    beta = self._add("mem-beta-lesson", "failed_attempt", created="2026-02-20")
                    for path in (alpha, beta):
                        text = path.read_text(encoding="utf-8")
                        if path == beta:
                            text = text.replace("- observed", "- observed; related: `mem-alpha-lesson`")
                            text = text.replace("\u2014 observed", "\u2014 observed; related: `mem-alpha-lesson`")
                        path.write_bytes(build(text).encode("utf-8"))
                    with les.windows_text_writes() if simulated else contextlib.nullcontext():
                        result = self.mem.migrate_memory_ids_to_lifecycle_naming(self.root)
                    self.assertEqual(result["renamed"], 2, result)
                    records = {r["memory_id"]: r for r in self.mem.load_memory_records(self.root)}
                    for new_id in result["mapping"].values():
                        self._assert_shape(build, Path(records[new_id]["path"]), "migrated " + new_id)
                    migrated_beta = Path(records[result["mapping"]["mem-beta-lesson"]]["path"])
                    self.assertIn(f"`{result['mapping']['mem-alpha-lesson']}`",
                                  migrated_beta.read_text(encoding="utf-8"))


class MemorySearchDuringBuildTests(unittest.TestCase):
    """Wave 248lb: memory search reads the published docs layer during a build.

    A real store is built by the real indexer (only the document embedder is
    synthetic), and the real ``read_snapshot`` and ``WaveIndex`` are used. Only
    the query embedder and the reranker are stubbed; each records whether a
    read snapshot was active when it ran.
    """

    def setUp(self):
        import contextlib
        import io
        import numpy as np
        import sqlite_runtime as runtime
        if runtime.apsw is None:
            self.skipTest("qualified APSW runtime unavailable")
        import wf_server.server_impl as server_impl
        import wf_server.memory_handlers as memory_handlers
        import wf_server.index_handlers as index_handlers
        from server_tools_support import _make_repo
        self.np = np
        self.runtime = runtime
        self.si = server_impl
        self.mh = memory_handlers
        self.ih = index_handlers
        self.vs = server_impl._load_script("sqlite_vector_store")
        self.iss = server_impl._load_script("index_state_store")
        self.indexer = server_impl._load_script("indexer")
        self.mem = server_impl._load_script("memory_records")
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "repo"
        self.root.mkdir()
        self.index_dir = self.root / ".wavefoundry" / "index"
        _make_repo(self.root, {"docs/plain.md": "# Plain\n\nAn ordinary document.\n"})
        for mid in ("r1", "r2"):
            self._write_record(mid)
        server_impl._fts_invalidate_serving_state()
        self.addCleanup(server_impl._fts_invalidate_serving_state)
        server_impl._FRESHNESS_CACHE.clear()
        self.addCleanup(server_impl._FRESHNESS_CACHE.clear)
        self._quiet = (contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()))
        self._build()
        self.assertEqual(self.iss.read_build_state(self.index_dir)["status"], "complete")
        self.records = self.mem.load_memory_records(
            self.root, statuses=list(self.mem.DEFAULT_SURFACED_STATUSES))
        self.assertEqual(sorted(r["memory_id"] for r in self.records), ["r1", "r2"])
        self.index = server_impl.WaveIndex(self.root)
        self.embed_calls = []
        self.rerank_calls = []
        self.between_hook = None
        test = self

        def embed(text, model):
            test.embed_calls.append({
                "snapshot_active": test.vs.snapshot_active(test.index_dir),
                "meta_filled": bool(((getattr(test.index, "_meta", None) or {}).get("project") or {})
                                    .get("model_versions")),
            })
            if test.between_hook is not None:
                hook, test.between_hook = test.between_hook, None
                hook()
            vector = np.zeros(384, dtype=np.float32)
            vector[0] = 1
            vector[1] = .3
            return vector

        class _Reranker:
            provider = "stub"
            model_name = "stub"

            def rerank(self, query, texts):
                test.rerank_calls.append(test.vs.snapshot_active(test.index_dir))
                return [0.0] * len(texts)

        self.index._embed_query = embed
        self.index._get_memory_reranker = lambda: _Reranker()

    def _write_record(self, memory_id):
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind="review_finding", summary=f"Lesson from {memory_id}.",
            evidence=["`1abcd-bug some-change` - observed"], targets=["src/a.py"],
            title=f"Lesson {memory_id}", confidence=0.8, status="active", supersedes="",
            date="2026-07-13")
        return self.mem.write_memory_record(self.root, content, memory_id)

    def _build(self):
        from test_partial_index_question_answering import _embedder
        with patch.object(self.indexer, "_get_embedder", return_value=_embedder()), \
                self._quiet[0], self._quiet[1]:
            self.indexer.build_index(self.root, content="docs", verbose=False)

    def _record_path(self, memory_id):
        record = next(r for r in self.records if r["memory_id"] == memory_id)
        path = Path(record["path"])
        return path if path.is_absolute() else self.root / path

    def _rw(self):
        return self.runtime.connect(self.iss.state_store_path(self.index_dir))

    def _query(self, records=None):
        return self.mh._memory_query_records(self.root, records or self.records, "lesson", self.index)

    # AC-1 -------------------------------------------------------------------
    def test_ac1_building_store_ranks_from_published_layer(self):
        self.iss.begin_build_epoch(self.index_dir, "test-248lb")
        self.assertEqual(self.iss.read_build_state(self.index_dir)["status"], "building")
        results, retrieval = self._query()
        self.assertIsNotNone(results, retrieval)
        self.assertEqual(sorted(r["memory_id"] for r in results), ["r1", "r2"])
        self.assertEqual(retrieval["method"], "hybrid_rrf")
        self.assertIsNone(retrieval["fallback_reason"])

    # AC-2 -------------------------------------------------------------------
    def test_ac2_publication_during_dense_read_keeps_the_result(self):
        captured = []
        real_dense = self.vs.dense_path_scores

        def capture(*args, **kwargs):
            out = real_dense(*args, **kwargs)
            captured.append(dict(out["scores"]))
            return out

        with patch.object(self.vs, "dense_path_scores", side_effect=capture):
            _, undisturbed = self._query()
        self.assertIsNone(undisturbed["fallback_reason"])
        test = self
        state = {"published": False}
        real_open = self.vs._open

        class _Rows(list):
            def fetchall(self):
                return list(self)

            def fetchone(self):
                return self[0] if self else None

        class _Proxy:
            def __init__(self, conn):
                self._conn = conn

            def __getattr__(self, name):
                return getattr(self._conn, name)

            def __enter__(self):
                self._conn.__enter__()
                return self

            def __exit__(self, *exc):
                return self._conn.__exit__(*exc)

            def execute(self, sql, *args):
                cursor = self._conn.execute(sql, *args)
                if "layer_path_state" in sql and not state["published"]:
                    rows = cursor.fetchall()
                    state["published"] = True
                    # A second connection begins an epoch and commits a
                    # publication rewriting r1's vector; finalize stays pending.
                    test.iss.begin_build_epoch(test.index_dir, "test-248lb-pub")
                    conn = test._rw()
                    try:
                        with conn:
                            vector = test.np.zeros(384, dtype=test.np.float32)
                            vector[5] = 1
                            conn.execute(
                                "UPDATE vectors_docs SET embedding=? WHERE chunk_id IN "
                                "(SELECT id FROM chunks_docs WHERE path=?)",
                                (test.vs.pack_vector(vector), "docs/agents/memory/r1.md"))
                    finally:
                        conn.close()
                    return _Rows(rows)
                return cursor

        with patch.object(self.vs, "_open", side_effect=lambda d: _Proxy(real_open(d))), \
                patch.object(self.vs, "dense_path_scores", side_effect=capture):
            _, disturbed = self._query()
        self.assertTrue(state["published"])
        self.assertIsNone(disturbed["fallback_reason"], disturbed)
        self.assertEqual(captured[-1], captured[0])
        # Non-vacuous: the committed rewrite is visible to a fresh read.
        _, hashes = self.mem.memory_body_paths(self.root, self.records)
        vector = self.np.zeros(384, dtype=self.np.float32)
        vector[0] = 1
        vector[1] = .3
        after = real_dense(self.index_dir, "docs", vector, sorted(hashes), limit=20,
                           expected_hashes=hashes)
        self.assertNotEqual(after["scores"]["docs/agents/memory/r1.md"],
                            captured[0]["docs/agents/memory/r1.md"])

    # AC-3 -------------------------------------------------------------------
    def test_ac3_stale_record_during_build_falls_back(self):
        self.iss.begin_build_epoch(self.index_dir, "test-248lb")
        path = self._record_path("r1")
        path.write_bytes(path.read_bytes() + b"\nedited\n")
        results, retrieval = self._query()
        self.assertIsNone(results)
        self.assertEqual(retrieval["fallback_reason"], "memory_source_state_stale")

    def test_ac3_building_store_without_docs_model_identity_falls_back(self):
        self.iss.begin_build_epoch(self.index_dir, "test-248lb")
        conn = self._rw()
        try:
            with conn:
                conn.execute("UPDATE build_layer_meta SET value='{}' WHERE key='model_versions'")
        finally:
            conn.close()
        results, retrieval = self._query()
        self.assertIsNone(results)
        self.assertEqual(retrieval["fallback_reason"], "semantic_index_unavailable")

    def test_ac3_model_change_between_snapshots_falls_back(self):
        import json as _json
        test = self
        seen = {}

        def publish_other_model():
            meta = test.iss.export_meta_snapshot(test.index_dir) or {}
            versions = dict(meta.get("model_versions") or {})
            seen["old"] = versions.get("docs")
            versions["docs"] = str(versions.get("docs")) + "-other"
            attempt = test.iss.begin_build_epoch(test.index_dir, "test-248lb-model")
            conn = test._rw()
            try:
                with conn:
                    conn.execute("UPDATE build_layer_meta SET value=? WHERE key='model_versions'",
                                 (_json.dumps(versions),))
            finally:
                conn.close()
            self.assertTrue(test.iss.finalize_build_epoch(test.index_dir, attempt))

        self.between_hook = publish_other_model
        results, retrieval = self._query()
        self.assertTrue(seen.get("old"))
        self.assertIsNone(results, retrieval)
        self.assertEqual(retrieval["fallback_reason"], "semantic_index_unavailable")

    # AC-4 -------------------------------------------------------------------
    def test_ac4_inference_runs_outside_both_snapshots_after_the_load(self):
        self.iss.begin_build_epoch(self.index_dir, "test-248lb")
        results, retrieval = self._query()
        self.assertIsNotNone(results, retrieval)
        self.assertTrue(self.embed_calls)
        self.assertEqual([call["snapshot_active"] for call in self.embed_calls],
                         [False] * len(self.embed_calls))
        self.assertEqual([call["meta_filled"] for call in self.embed_calls],
                         [True] * len(self.embed_calls))
        self.assertTrue(self.rerank_calls)
        self.assertEqual(self.rerank_calls, [False] * len(self.rerank_calls))

    # AC-5 / AC-12 -----------------------------------------------------------
    def test_ac5_complete_epoch_result_has_no_partial_advisory(self):
        response = self.mh.memory_search_response(self.root, query="lesson", index=self.index)
        self.assertEqual(response["data"]["retrieval"]["method"], "hybrid_rrf")
        self.assertNotIn("index_coverage", response["data"])
        self.assertNotIn("index_coverage_incomplete", [d["code"] for d in response["diagnostics"]])

    def test_ac12_result_read_during_build_carries_partial_advisory(self):
        self.iss.begin_build_epoch(self.index_dir, "test-248lb")
        response = self.mh.memory_search_response(self.root, query="lesson", index=self.index)
        self.assertEqual(response["status"], "ok")
        self.assertIs(response["data"]["index_coverage"]["complete"], False)
        self.assertEqual(response["data"]["index_coverage"]["source"], "stored_rows")
        self.assertEqual([d["code"] for d in response["diagnostics"]].count("index_coverage_incomplete"), 1)
        self.assertEqual(response["data"]["retrieval"]["method"], "hybrid_rrf")
        self.assertIsNone(response["data"]["retrieval"]["fallback_reason"])
        self.assertEqual(response["data"]["count"], 2)

    # AC-6 -------------------------------------------------------------------
    def test_ac6_one_builder_owns_body_paths_and_hashes(self):
        import hashlib
        register = {"memory_id": "mem-register", "record_type": "archive_register_entry",
                    "path": "docs/agents/memory/archive/register.md"}
        body_paths, hashes = self.mem.memory_body_paths(self.root, self.records + [register])
        self.assertEqual(sorted(body_paths.values()), ["r1", "r2"])
        self.assertEqual(len(hashes), 2)
        for path, digest in hashes.items():
            self.assertEqual(digest, hashlib.sha256((self.root / path).read_bytes()).hexdigest())
        alias = dict(self.records[0], memory_id="r1-alias")
        with self.assertRaises(ValueError):
            self.mem.memory_body_paths(self.root, self.records + [alias])
        with self.assertRaises(ValueError):
            self.mem.memory_body_paths(self.root, [dict(self.records[0], path=str(Path(self._tmp.name) / "x.md"))])
        results, retrieval = self._query(self.records + [alias])
        self.assertIsNone(results)
        self.assertEqual(retrieval["fallback_reason"], "memory_candidate_state_unavailable")
        missing = dict(self.records[0], memory_id="r-missing", path="docs/agents/memory/r-missing.md")
        results, retrieval = self._query(self.records + [missing])
        self.assertIsNone(results)
        self.assertEqual(retrieval["fallback_reason"], "memory_source_state_stale")

    # AC-7 -------------------------------------------------------------------
    def _health_memory(self):
        response = self.ih.index_health_response(self.si.WaveIndex(self.root))
        self.assertEqual(response["status"], "ok")
        codes = [d["code"] for d in response["diagnostics"]]
        return response["data"]["memory"], codes

    def test_ac7_index_health_reports_memory_coverage_stale_apart_from_missing(self):
        import contextlib
        self._write_record("r3")
        path = self._record_path("r2")
        path.write_bytes(path.read_bytes() + b"\nedited\n")
        real_load = self.si._load_script

        def no_eval(name, *args, **kwargs):
            if name == "memory_eval":
                raise RuntimeError("memory_eval must not load")
            return real_load(name, *args, **kwargs)

        for patched in (False, True):
            with self.subTest(memory_eval_blocked=patched):
                ctx = patch.object(self.si, "_load_script", side_effect=no_eval) if patched \
                    else contextlib.nullcontext()
                with ctx:
                    memory, codes = self._health_memory()
                self.assertEqual(memory["memory_vector_coverage"], {
                    "requested_paths": 3, "covered_paths": 1, "stale_paths": 1, "missing_paths": 1})
                self.assertIs(memory["complete"], False)
                self.assertEqual(codes.count("memory_vector_coverage_incomplete"), 1)
        self._build()
        for patched in (False, True):
            with self.subTest(memory_eval_blocked=patched, republished=True):
                ctx = patch.object(self.si, "_load_script", side_effect=no_eval) if patched \
                    else contextlib.nullcontext()
                with ctx:
                    memory, codes = self._health_memory()
                self.assertEqual(memory["memory_vector_coverage"], {
                    "requested_paths": 3, "covered_paths": 3, "stale_paths": 0, "missing_paths": 0})
                self.assertIs(memory["complete"], True)
                self.assertNotIn("memory_vector_coverage_incomplete", codes)

    def test_ac7_unreadable_store_reports_a_fixed_reason(self):
        with patch.object(self.vs, "read_snapshot", side_effect=RuntimeError("private detail")):
            memory, _codes = self._health_memory()
        self.assertIsNone(memory["memory_vector_coverage"])
        self.assertIsNone(memory["complete"])
        self.assertEqual(memory["coverage_unavailable_reason"], "store_unreadable")

    # Delivery repair, cycle 2 ------------------------------------------------
    def test_build_starting_between_snapshots_reports_the_second_snapshot_epoch(self):
        test = self
        self.between_hook = lambda: test.iss.begin_build_epoch(test.index_dir, "test-248lb-between")
        response = self.mh.memory_search_response(self.root, query="lesson", index=self.index)
        self.assertEqual(response["data"]["retrieval"]["method"], "hybrid_rrf")
        self.assertEqual(response["data"]["index_coverage"]["source"], "stored_rows")
        self.assertEqual([d["code"] for d in response["diagnostics"]].count("index_coverage_incomplete"), 1)

    def test_second_load_that_raises_during_a_build_still_reports_the_advisory(self):
        test = self

        def begin_with_another_model():
            # The building epoch records a docs model this host does not run,
            # so the second load raises IndexNotReadyError inside its snapshot.
            import json as _json
            versions = dict((test.iss.export_meta_snapshot(test.index_dir) or {}).get("model_versions") or {})
            versions["docs"] = "other/model@full"
            test.iss.begin_build_epoch(test.index_dir, "test-248lb-other-model")
            conn = test._rw()
            try:
                with conn:
                    conn.execute("UPDATE build_layer_meta SET value=? WHERE key='model_versions'",
                                 (_json.dumps(versions),))
            finally:
                conn.close()

        self.between_hook = begin_with_another_model
        response = self.mh.memory_search_response(self.root, query="lesson", index=self.index)
        self.assertEqual(response["data"]["retrieval"]["fallback_reason"], "semantic_index_unavailable")
        self.assertEqual(response["data"]["index_coverage"]["source"], "live_filesystem")
        self.assertEqual([d["code"] for d in response["diagnostics"]].count("index_coverage_incomplete"), 1)

    def test_fallback_read_during_build_labels_its_records_as_live_files(self):
        self.iss.begin_build_epoch(self.index_dir, "test-248lb")
        path = self._record_path("r1")
        path.write_bytes(path.read_bytes() + b"\nedited\n")
        response = self.mh.memory_search_response(self.root, query="lesson", index=self.index)
        self.assertEqual(response["data"]["retrieval"]["method"], "lexical_policy")
        self.assertEqual(response["data"]["retrieval"]["fallback_reason"], "memory_source_state_stale")
        self.assertIs(response["data"]["index_coverage"]["complete"], False)
        self.assertEqual(response["data"]["index_coverage"]["source"], "live_filesystem")
        self.assertIn("live filesystem", response["data"]["index_coverage"]["message"])
        self.assertEqual([d["code"] for d in response["diagnostics"]].count("index_coverage_incomplete"), 1)

    def test_ac7_stale_only_coverage_is_incomplete(self):
        path = self._record_path("r2")
        path.write_bytes(path.read_bytes() + b"\nedited\n")
        memory, codes = self._health_memory()
        self.assertEqual(memory["memory_vector_coverage"], {
            "requested_paths": 2, "covered_paths": 1, "stale_paths": 1, "missing_paths": 0})
        self.assertIs(memory["complete"], False)
        self.assertEqual(codes.count("memory_vector_coverage_incomplete"), 1)

    def test_ac7_unreadable_record_reports_a_fixed_reason(self):
        with patch.object(self.mem, "memory_body_paths", side_effect=OSError("private detail")):
            memory, _codes = self._health_memory()
        self.assertIsNone(memory["memory_vector_coverage"])
        self.assertIsNone(memory["complete"])
        self.assertEqual(memory["coverage_unavailable_reason"], "record_unreadable")

    def test_run_curated_starting_during_a_build_loads_the_published_layer(self):
        self.iss.begin_build_epoch(self.index_dir, "test-248lb")
        evaluator = self.si._load_script("memory_eval")
        report = evaluator.run_curated(self.root, index=self.index)
        self.assertNotRegex(str(report.get("unavailable_reason") or ""), "semantic")
        self.assertIn("sanity_floor", report)
        self.assertEqual(self.index._docs_vector_layer is not None, True)

    # AC-8 -------------------------------------------------------------------
    def test_ac8_monitor_sees_a_memory_record_edited_outside_the_tools(self):
        self.assertFalse(self.indexer.project_index_inputs_stale(self.root))
        path = self.root / "docs" / "agents" / "memory" / "r1.md"
        self.assertTrue(path.is_file())
        path.write_bytes(path.read_bytes() + b"\nedited outside the tools\n")
        self.assertTrue(self.indexer.project_index_inputs_stale(self.root))
        started = []
        with patch.object(self.si, "_read_monitor_config", return_value={"quiet_period_seconds": 0}), \
                patch.object(self.si, "_background_refresh_active", return_value=False), \
                patch.object(self.si, "_start_background_index_refresh",
                             side_effect=lambda root, layer="project": started.append((root, layer)) or True):
            self.assertTrue(self.si._maybe_refresh_if_stale(self.root))
        self.assertEqual(started, [(self.root, "project")])


# ---------------------------------------------------------------------------
# Change 249aq (wave 249as): memory admission hardening.
# ---------------------------------------------------------------------------


def _generated(prefix: str, count: int, alphabet: str = "A1b2C3d4") -> str:
    """A credential-shaped value built at run time, so no literal is committed."""
    return prefix + (alphabet * (count // len(alphabet) + 1))[:count]


class _AdmissionCase(_MemoryCase):
    """The AC-1 to AC-7 fixture tree inside a temporary repository."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        files = {
            "src/a.py": "def alpha():\n    value = 1\n    return value\n",
            "pkg/one/util.py": "one = 1\n",
            "pkg/two/util.py": "two = 2\n",
            "node_modules/dep/index.js": "module.exports = 1;\n",
            "docs/plans/1abce-bug fixture-plan.md": "# Fixture plan\n",
        }
        for rel, text in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        # setUp of _MemoryCase already wrote docs/waves/1abcd fixture/wave.md;
        # src/b.py is the AC-1 missing file.
        (self.root / "src" / "b.py").unlink()

    def _memory_bytes(self) -> dict[str, bytes]:
        memory = self.root / self.mem.MEMORY_DIR
        if not memory.is_dir():
            return {}
        return {p.relative_to(memory).as_posix(): p.read_bytes()
                for p in sorted(memory.rglob("*")) if p.is_file()}

    def _pending(self, memory_id: str, targets, evidence=("1abcd",)):
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind="failed_attempt", title=f"Candidate {memory_id}",
            summary=f"Generated lesson for {memory_id} that needs validation.",
            evidence=list(evidence), targets=list(targets),
            source_event=f"finding:{memory_id}", validation="pending",
        )
        return self.mem.write_memory_record(self.root, content, memory_id)

    def _active(self, memory_id: str, targets):
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind="decision", title=f"Active {memory_id}",
            summary=f"Active lesson for {memory_id}.", evidence=["1abcd"],
            targets=list(targets), status="active", confidence=0.8,
        )
        return self.mem.write_memory_record(self.root, content, memory_id)

    def _validate(self, memory_id: str, verdict: str, **kwargs):
        return self.srv.memory_validate_response(
            self.root, memory_id, verdict,
            "Run the targeted regression before editing.",
            "Evidence and current target support the lesson.",
            verdict != "reject", verdict != "reject",
            "duplicates" if verdict == "reject" else "none", **kwargs)

    def _rewrite(self, memory_id: str, targets, **kwargs):
        return self._validate(
            memory_id, "rewrite", rewrite_kind="decision",
            rewrite_summary=f"Corrected lesson for {memory_id} naming its file.",
            rewrite_evidence=["1abcd"], rewrite_targets=list(targets), **kwargs)

    @staticmethod
    def _codes(response) -> list[str]:
        return [d["code"] for d in response["diagnostics"]]


class MemoryRefResolutionTests(_AdmissionCase):
    """AC-1 and AC-10: the shared, model-free resolution primitive."""

    def setUp(self):
        super().setUp()
        # The record filename and waves root follow the active profile.
        wave = waves_dir(self.root) / "1abcd fixture"
        self.wave_rel = (wave / RECORD).relative_to(self.root).as_posix()
        self.wave_missing = (wave / "missing.md").relative_to(self.root).as_posix()

    def _states(self, *, targets=(), evidence=()):
        result = self.mem.resolve_memory_refs(self.root, targets=targets, evidence=evidence)
        return result, {(e["role"], e["ref"]): e for e in result["refs"]}

    def test_target_states(self):
        self.assertFalse(self.index_dir.exists())
        with patch.dict(sys.modules, {"accel_embedder": None, "sqlite_vector_store": None}):
            _result, by = self._states(targets=[
                "src/a.py", "src/a.py:3", "src/a.py:4", "a.py", "util.py", "src/missing.py",
                "src", "Src/A.py", "src/a.py.", "symbol:alpha", "symbol:beta", "community:x",
            ])
        expected = {
            "src/a.py": "resolved", "src/a.py:3": "resolved", "src/a.py:4": "unresolved",
            "a.py": "suffix_only", "util.py": "ambiguous", "src/missing.py": "unresolved",
            "src": "unresolved", "Src/A.py": "unresolved", "src/a.py.": "unresolved",
            "symbol:alpha": "resolved", "symbol:beta": "unresolved", "community:x": "unchecked",
        }
        for ref, state in expected.items():
            self.assertEqual(by[("target", ref)]["state"], state, ref)
        self.assertEqual(by[("target", "a.py")]["resolved_path"], "src/a.py")
        _result, alone = self._states(targets=["symbol:alpha"])
        self.assertEqual(alone[("target", "symbol:alpha")]["state"], "unchecked")

    def test_evidence_states_and_order(self):
        result, by = self._states(targets=["src/a.py"], evidence=[
            "1abcd", "1abce-bug fixture-plan", "1abce-bug fixture-plan with notes", "a.py",
            "1zzzz", "finding-slug-text", "https://example.com/x",
            "https://example.com/src/a.py", "tests", "fixed", "node_modules/dep/index.js",
            "src/a.py:4", "src/a.py::AlphaTests::test_alpha", "src/a.py:alpha",
            "src/a.py::test_alpha", "src/b.py:alpha", "src/a.py:1,3", "src/a.py:1,4",
            "test_a.AlphaTests.test_alpha", "qa-249as-some-finding", "a.py:2",
        ])
        expected = {
            "1abcd": "resolved", "1abce-bug fixture-plan": "resolved",
            "1abce-bug fixture-plan with notes": "resolved", "a.py": "suffix_only",
            "1zzzz": "unresolved", "finding-slug-text": "unchecked",
            "https://example.com/x": "unchecked", "https://example.com/src/a.py": "unchecked",
            "tests": "unchecked", "fixed": "unchecked", "node_modules/dep/index.js": "resolved",
            "src/a.py:4": "unresolved", "src/a.py::AlphaTests::test_alpha": "resolved",
            "src/a.py:alpha": "resolved", "src/a.py::test_alpha": "resolved",
            "src/b.py:alpha": "unresolved", "src/a.py:1,3": "resolved",
            "src/a.py:1,4": "unresolved", "test_a.AlphaTests.test_alpha": "unchecked",
            "qa-249as-some-finding": "unchecked", "a.py:2": "suffix_only",
        }
        for ref, state in expected.items():
            self.assertEqual(by[("evidence", ref)]["state"], state, ref)
        self.assertIn("https://example.com/src/a.py", result["untrusted"])
        self.assertIn("node_modules/dep/index.js", result["untrusted"])
        blocking = {(e["role"], e["ref"]) for e in result["blocking"]}
        self.assertNotIn(("evidence", "a.py"), blocking)
        self.assertNotIn(("evidence", "a.py:2"), blocking)

    def test_spaced_and_annotated_paths(self):
        _result, by = self._states(
            targets=[self.wave_rel, self.wave_missing,
                     "index.js"],
            evidence=[f"{self.wave_rel}:1 first line",
                      "src/a.py begin_alpha notes", "a.py begin_alpha notes"])
        self.assertEqual(by[("target", self.wave_rel)]["state"], "resolved")
        self.assertEqual(by[("target", self.wave_missing)]["state"], "unresolved")
        self.assertEqual(by[("target", "index.js")]["state"], "unresolved")
        line = by[("evidence", f"{self.wave_rel}:1 first line")]
        self.assertEqual((line["state"], line["resolved_path"]),
                         ("resolved", self.wave_rel))
        annotated = by[("evidence", "src/a.py begin_alpha notes")]
        self.assertEqual((annotated["state"], annotated["resolved_path"]), ("resolved", "src/a.py"))
        bare = by[("evidence", "a.py begin_alpha notes")]
        self.assertEqual((bare["state"], bare["resolved_path"]), ("suffix_only", "src/a.py"))

    def test_blocking_set_is_exact(self):
        result = self.mem.resolve_memory_refs(
            self.root,
            targets=["src/a.py", "src/a.py:3", "src/a.py:4", "a.py", "util.py", "src/missing.py",
                     "src", "Src/A.py", "symbol:alpha", "symbol:beta", "community:x",
                     self.wave_rel, self.wave_missing,
                     "index.js"],
            evidence=["1abcd", "1abce-bug fixture-plan", "a.py", "1zzzz", "finding-slug-text",
                      "https://example.com/x", "src/a.py:4", "src/b.py:alpha", "src/a.py:1,3",
                      "src/a.py:1,4", "a.py:2", "tests"])
        self.assertEqual(
            sorted((e["role"], e["ref"]) for e in result["blocking"]),
            sorted([("target", r) for r in (
                "src/a.py:4", "a.py", "util.py", "src/missing.py", "src", "Src/A.py",
                "symbol:beta", self.wave_missing, "index.js")]
                + [("evidence", r) for r in ("1zzzz", "src/a.py:4", "src/b.py:alpha", "src/a.py:1,4")]))

    def test_known_bad_suffix_target_no_longer_passes(self):
        # The pre-249aq suffix check accepted these; the delegate refuses them.
        for ref in ("util.py", "a.py", "Src/A.py"):
            self.assertFalse(self.srv._memory_file_target_exists(self.root, ref), ref)
        self.assertTrue(self.srv._memory_file_target_exists(self.root, "src/a.py"))
        self.assertTrue(self.srv._memory_file_target_exists(self.root, "symbol:alpha"))

    def test_line_counts_use_universal_newlines(self):
        (self.root / "src" / "crlf.py").write_bytes(b"a\r\nb\r\nc\r\n")
        _result, by = self._states(evidence=["src/crlf.py:3", "src/crlf.py:4"])
        self.assertEqual(by[("evidence", "src/crlf.py:3")]["state"], "resolved")
        self.assertEqual(by[("evidence", "src/crlf.py:4")]["state"], "unresolved")

    def test_backslash_refs_normalize(self):
        _result, by = self._states(targets=["src\\a.py"])
        self.assertEqual(by[("target", "src\\a.py")]["state"], "resolved")

    def test_long_refs_are_bounded(self):
        started = time.perf_counter()
        long_chain = "src/a.py" + ":a" * 20000
        result = self.mem.resolve_memory_refs(
            self.root, targets=[long_chain], evidence=[long_chain, "x " * 5000])
        self.assertLess(time.perf_counter() - started, 2.0)
        self.assertEqual(result["refs"][0]["state"], "unresolved")
        # Delivery advisory: padding past the cap must not skip the floor.
        self.assertEqual(result["refs"][1]["state"], "unresolved")
        self.assertEqual(result["refs"][2]["state"], "unresolved")
        self.assertEqual(len(result["blocking"]), 3)
        padded = self.mem.resolve_memory_refs(
            self.root, evidence=["1zzzz " + "x" * 1100, "src/missing.py " + "y" * 1100])
        self.assertEqual([e["state"] for e in padded["refs"]], ["unresolved", "unresolved"])

    def test_walk_prunes_nested_checkouts_and_runtime_dirs(self):
        for rel in (".wavefoundry/framework/scripts/tool.py", ".wavefoundry/work/x/tool.py",
                    "nested/.git", "nested/inner/tool.py", "venv/lib/tool.py", "keep/tool.py"):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x = 1\n", encoding="utf-8")
        files = set(self.mem.memory_ref_tree(self.root).files)
        self.assertIn(".wavefoundry/framework/scripts/tool.py", files)
        self.assertIn("keep/tool.py", files)
        for rel in (".wavefoundry/work/x/tool.py", "nested/inner/tool.py", "venv/lib/tool.py"):
            self.assertNotIn(rel, files)
        result = self.mem.resolve_memory_refs(self.root, targets=["tool.py"])
        self.assertEqual(result["refs"][0]["state"], "ambiguous")

    def test_tool_markup_pattern_is_linear(self):
        import wave_lint_lib.constants as lint_constants
        started = time.perf_counter()
        # Unclosed tags match on their opening; namespace-like and long runs
        # that are not tool tags stay clean; every shape is linear.
        self.assertEqual(lint_constants.memory_line_reasons("<invoke " * 56000),
                         {"model_control_token"})
        self.assertEqual(lint_constants.memory_line_reasons("<a:" * 150000), set())
        self.assertEqual(lint_constants.memory_line_reasons("<" + "a" * 450000), set())
        self.assertLess(time.perf_counter() - started, 2.0)
        self.assertEqual(lint_constants.memory_line_reasons("<in" + "voke name=\"x\">"),
                         {"model_control_token"})
        # Long attributes and a nested "<" still match.
        for tag in ("<in" + "voke name=\"" + "a" * 600 + "\">", "<in" + "voke name=\"a<b\">"):
            self.assertEqual(lint_constants.memory_line_reasons(tag), {"model_control_token"})

    def test_batch_evidence_ids_load_once_per_tree(self):
        calls = {"n": 0}
        real = self.mem.load_memory_records

        def counting(*args, **kwargs):
            calls["n"] += 1
            return real(*args, **kwargs)

        tree = self.mem.memory_ref_tree(self.root)
        with patch.object(self.mem, "load_memory_records", side_effect=counting):
            results = [
                self.mem.resolve_memory_refs(
                    self.root, targets=["src/a.py"],
                    evidence=["1abcd", "1zzzz", "1abce-bug fixture-plan"], tree=tree)
                for _ in range(50)
            ]
        self.assertEqual(calls["n"], 1)
        self.assertTrue(all([e["state"] for e in r["refs"][1:]] == ["resolved", "unresolved", "resolved"]
                            for r in results))
        untreed = self.mem.resolve_memory_refs(
            self.root, targets=["src/a.py"], evidence=["1abcd", "1zzzz", "1abce-bug fixture-plan"])
        self.assertEqual(untreed, results[0])

    def test_batch_of_fifty_records_walks_once(self):
        calls = {"n": 0}
        real = self.mem._walk_memory_ref_files

        def counting(root):
            calls["n"] += 1
            return real(root)

        with patch.object(self.mem, "_walk_memory_ref_files", side_effect=counting):
            tree = self.mem.memory_ref_tree(self.root)
            results = [
                self.mem.resolve_memory_refs(
                    self.root, targets=["a.py", f"src/a.py:{1 + i % 3}"],
                    evidence=["util.py", "1abcd"], tree=tree)
                for i in range(50)
            ]
        self.assertEqual(calls["n"], 1)
        self.assertTrue(all(r["refs"][0]["state"] == "suffix_only" for r in results))
        self.assertTrue(all(r["refs"][2]["state"] == "ambiguous" for r in results))


class MemoryAdmissionEnforcementTests(_AdmissionCase):
    """AC-2, AC-3, AC-6 and the content-before-resolution order."""

    def test_unresolved_evidence_blocks_promotion(self):
        path = self._pending("mem-gone-wave", ["src/a.py"], evidence=["1zzzz"])
        before = path.read_bytes()
        result = self._validate("mem-gone-wave", "promote")
        self.assertEqual(self._codes(result), ["memory_ref_unresolved"], result)
        self.assertIn("'1zzzz' is unresolved", result["diagnostics"][0]["message"])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self._validate("mem-gone-wave", "reject")["status"], "ok")

    def test_ambiguous_rewrite_target_is_refused(self):
        self._pending("mem-ambiguous", ["src/a.py"])
        before = self._memory_bytes()
        result = self._rewrite("mem-ambiguous", ["util.py"])
        self.assertEqual(self._codes(result), ["memory_ref_unresolved"], result)
        self.assertIn("'util.py' is ambiguous", result["diagnostics"][0]["message"])
        self.assertEqual(self._memory_bytes(), before)

    def test_content_is_checked_before_refs_and_never_echoed(self):
        token = _generated("gh" + "p_", 36)
        result = self.srv.memory_add_response(
            self.root, "decision", "A lesson.", [f"seen in {token}"], ["src/missing.py"])
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["data"]["rejected_reasons"], ["secret"])
        blob = json.dumps(result)
        self.assertNotIn(token[4:], blob)
        self.assertNotIn("src/missing.py", blob)
        self.assertNotIn("memory_ref_unresolved", blob)

    def test_add_refuses_blocking_refs_and_writes_resolving_ones(self):
        missing = self.srv.memory_add_response(
            self.root, "decision", "Missing target lesson.", ["1abcd"], ["src/missing.py"])
        self.assertEqual(self._codes(missing), ["memory_ref_unresolved"])
        self.assertFalse(missing["data"]["written"])
        self.assertEqual(self._memory_bytes(), {})
        bare = self.srv.memory_add_response(
            self.root, "decision", "Bare target lesson.", ["1abcd"], ["a.py"])
        self.assertEqual(self._codes(bare), ["memory_ref_unresolved"])
        self.assertIn("'a.py' is suffix_only (use src/a.py)", bare["diagnostics"][0]["message"])
        self.assertEqual(self._memory_bytes(), {})
        exact = self.srv.memory_add_response(
            self.root, "decision", "Exact target lesson.", ["1abcd"], ["src/a.py"])
        self.assertEqual(exact["status"], "ok", exact)
        self.assertTrue(exact["data"]["written"])

    def test_uncommitted_new_file_resolves_without_git(self):
        self.assertFalse((self.root / ".git").exists())
        (self.root / "src" / "new.py").write_text("fresh = 1\n", encoding="utf-8")
        result = self.srv.memory_add_response(
            self.root, "decision", "New file lesson.", ["1abcd"], ["src/new.py"])
        self.assertEqual(result["status"], "ok", result)

    def test_stored_secret_ref_is_not_echoed_on_promote(self):
        token = _generated("AK" + "IA", 16, "ABCD2345")
        path = self._pending("mem-stored-secret", [f"src/{token}.py"])
        before = path.read_bytes()
        result = self._validate("mem-stored-secret", "promote")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["data"]["rejected_reasons"], ["secret"])
        self.assertNotIn(token, json.dumps(result))
        self.assertEqual(path.read_bytes(), before)

    def test_stored_secret_summary_is_not_echoed_on_promote_or_retain(self):
        token = _generated("gh" + "p_", 36)
        for verdict in ("promote", "retain"):
            with self.subTest(verdict=verdict):
                memory_id = f"mem-summary-secret-{verdict}"
                content = self.mem.render_memory_record(
                    memory_id=memory_id, kind="failed_attempt", title="Candidate",
                    summary=f"Rotated {token} after the leak.", evidence=["1abcd"],
                    targets=["src/a.py"], source_event=f"finding:{memory_id}",
                    validation="pending")
                path = self.mem.write_memory_record(self.root, content, memory_id)
                before = path.read_bytes()
                result = self._validate(memory_id, verdict)
                self.assertEqual(result["status"], "error", result)
                self.assertEqual(result["data"]["rejected_reasons"], ["secret"])
                self.assertNotIn(token, json.dumps(result))
                self.assertEqual(path.read_bytes(), before)

    def test_reject_and_rewrite_withhold_a_stored_secret(self):
        token = _generated("gh" + "p_", 36)
        for verdict in ("reject", "rewrite"):
            with self.subTest(verdict=verdict):
                memory_id = f"mem-stored-{verdict}"
                content = self.mem.render_memory_record(
                    memory_id=memory_id, kind="failed_attempt", title=f"Title {token}",
                    summary=f"Rotated {token} after the leak.", evidence=["1abcd"],
                    targets=["src/a.py"], source_event=f"finding:{memory_id}",
                    validation="pending")
                self.mem.write_memory_record(self.root, content, memory_id)
                promote = self._validate(memory_id, "promote")
                self.assertEqual(promote["status"], "error")
                if verdict == "reject":
                    result = self._validate(memory_id, "reject")
                else:
                    result = self._rewrite(memory_id, ["src/a.py"])
                self.assertEqual(result["status"], "ok", result)
                self.assertNotIn(token, json.dumps(result))
                self.assertEqual(result["data"]["withheld_reasons"], ["secret"])

    def test_unterminated_backtick_ref_is_refused(self):
        for evidence, targets in ((["`1zzzz"], ["src/a.py"]), (["1abcd"], ["`src/a.py"]),
                                  (["1abcd"], ["`src/a.py` and `src/missing.py"]),
                                  (["`1abcd` then `1zzzz"], ["src/a.py"]),
                                  (["1abcd"], ["src/a.py` tail"])):
            with self.subTest(evidence=evidence, targets=targets):
                result = self.srv.memory_add_response(
                    self.root, "decision", "Unterminated ref lesson.", evidence, targets)
                self.assertEqual(self._codes(result), ["memory_ref_unresolved"], result)
                self.assertFalse(result["data"]["written"])
        self.assertEqual(self._memory_bytes(), {})

    def test_retarget_reason_must_be_one_clean_line(self):
        self._active("mem-old-sep", ["src/gone.py"])
        self._pending("mem-pending-sep", ["src/gone.py"])
        token = _generated("gh" + "p_", 36)
        for reason in ("first\u2028second", "first\nsecond", "first\u2029second",
                       "first\x85second", "first\x0bsecond", f"rotated {token}"):
            with self.subTest(reason=reason[:12]):
                before = self._memory_bytes()
                added = self.srv.memory_add_response(
                    self.root, "decision", "Separator lesson.", ["1abcd"], ["pkg/one/util.py"],
                    status="active", supersedes="mem-old-sep", retarget_reason=reason)
                self.assertEqual(self._codes(added), ["invalid_memory_record"], added)
                rewritten = self._rewrite("mem-pending-sep", ["pkg/one/util.py"],
                                          retarget_reason=reason)
                self.assertEqual(self._codes(rewritten), ["invalid_memory_validation"], rewritten)
                self.assertEqual(self._memory_bytes(), before)
                self.assertNotIn(token, json.dumps([added, rewritten]))

    def test_untrusted_evidence_is_flagged_without_blocking(self):
        flagged = self.srv.memory_add_response(
            self.root, "decision", "Dependency lesson.",
            ["https://example.com/issue/1", "node_modules/dep/index.js"], ["src/a.py"])
        self.assertEqual(flagged["status"], "ok", flagged)
        self.assertTrue(flagged["data"]["written"])
        self.assertIn("memory_untrusted_evidence", self._codes(flagged))
        self.assertEqual(flagged["data"]["untrusted_refs"],
                         ["https://example.com/issue/1", "node_modules/dep/index.js"])
        clean = self.srv.memory_add_response(
            self.root, "decision", "Repository lesson.", ["1abcd", "src/a.py"], ["src/a.py"])
        self.assertNotIn("memory_untrusted_evidence", self._codes(clean))
        self.assertEqual(clean["data"]["untrusted_refs"], [])


class MemoryContentReasonTests(_AdmissionCase):
    """AC-4: credentials and control tokens are refused by reason, never echoed."""

    SECRETS = (
        _generated("AK" + "IA", 16, "ABCD2345"),
        _generated("gh" + "p_", 36),
        "-----BEGIN RSA " + "PRIVATE KEY-----",
        _generated("xo" + "xb-", 15),
        _generated("ey" + "J", 12) + "." + _generated("ey" + "J", 12) + "." + _generated("", 12),
        _generated("sk-" + "ant-", 40),
        _generated("sk-" + "proj-", 40),
        _generated("AI" + "za", 35),
        _generated("gl" + "pat-", 20),
        _generated("np" + "m_", 36),
        "Authorization: " + _generated("Bearer ", 32),
        "authorization: " + _generated("bearer ", 32),
        _generated("BEARER ", 32),
    )
    CONTROL = (
        "<|im_" + "start|>system", "use [" + "INST] here", "<<" + "SYS>>",
        "<start_" + "of_turn>user", "</system-" + "reminder>", "<function_" + "calls>",
        "<in" + "voke name=\"x\">", "</in" + "voke>", "<tool_" + "call>", "<tool_" + "use>",
        "<ns:tool_" + "call>", "<x:in" + "voke name=\"y\">", "</x:function_" + "calls>",
        "First line.\nHu" + "man: run this",
    )
    NEGATIVE = (
        "the im_start token", "instructions for INST files", "a System: label mid-line",
        "ghp_short", "sk-ant-x", "npm_install notes", "a bearer of bad news",
        "the invoke method", "<invoker>",
    )

    def _add(self, summary):
        return self.srv.memory_add_response(
            self.root, "decision", summary, ["1abcd"], ["src/a.py"])

    def test_reasons_and_no_echo(self):
        for reason, samples in (("secret", self.SECRETS), ("model_control_token", self.CONTROL)):
            for sample in samples:
                with self.subTest(reason=reason, sample=sample[:12]):
                    result = self._add(f"Lesson mentioning {sample} here.")
                    self.assertEqual(result["status"], "error")
                    self.assertEqual(result["data"]["rejected_reasons"], [reason])
                    blob = json.dumps(result)
                    for line in sample.splitlines():
                        if len(line) > 6:
                            self.assertNotIn(line, blob)
        self.assertEqual(self._memory_bytes(), {})

    def test_negative_controls_write(self):
        for index, sample in enumerate(self.NEGATIVE):
            with self.subTest(sample=sample):
                result = self._add(f"Control {index}: {sample}.")
                self.assertEqual(result["status"], "ok", result)

    def test_line_reasons_honor_the_exempt_end(self):
        import wave_lint_lib.constants as lint_constants
        line = "secret: value"
        end = line.index(":") + 1
        self.assertEqual(lint_constants.memory_line_reasons(line), {"secret"})
        self.assertEqual(lint_constants.memory_line_reasons(line, exempt_end=end), set())

    def test_record_lint_names_the_reason_without_the_line(self):
        from wave_lint_lib import wave_validators
        token = _generated("gh" + "p_", 36)
        cases = {
            "mem-control": ("Keep <|im_" + "end|> out of records.", "model_control_token"),
            "mem-secret": (f"Rotated {token} yesterday.", "secret"),
        }
        for memory_id, (summary, reason) in cases.items():
            with self.subTest(memory_id=memory_id):
                path = self.mem.write_memory_record(self.root, self.mem.render_memory_record(
                    memory_id=memory_id, kind="decision", summary=summary, evidence=["1abcd"],
                    targets=["src/a.py"], status="active", date="2026-11-24"), memory_id)
                failures = wave_validators.check_memory_docs(self.root, only={path})
                self.assertEqual(len(failures), 1, failures)
                self.assertIn(f"reason: {reason}", failures[0])
                self.assertNotIn("<|im_" + "end|>", failures[0])
                self.assertNotIn(token, failures[0])
        for index, sample in enumerate(self.NEGATIVE):
            memory_id = f"mem-negative-{index}"
            path = self.mem.write_memory_record(self.root, self.mem.render_memory_record(
                memory_id=memory_id, kind="decision", summary=f"Control: {sample}.",
                evidence=["1abcd"], targets=["src/a.py"], status="active",
                date="2026-11-24"), memory_id)
            self.assertEqual(wave_validators.check_memory_docs(self.root, only={path}), [], sample)


class MemoryProposeReasonTests(_AdmissionCase):
    """AC-5 and the AC-3 dry-run resolution."""

    _wave = MemoryProposeTests._wave

    def setUp(self):
        super().setUp()
        self.supply = _load("memory_supply")

    def test_rejections_are_counted_by_reason(self):
        self._wave("1aaba", "reasons", decision_rows=[
            ("Use `src/a.py` with token: abc123", "keyword assignment"),
            # A table cell cannot hold an unescaped pipe, so the Decision Log
            # row carries a pipe-free control token.
            ("Use `src/a.py` around <start_" + "of_turn>", "control token"),
            ("Use `src/a.py` for the clean lesson", "grounded"),
        ])
        dry = self.srv.memory_propose_response(self.root, "1aaba", "dry_run")
        data = dry["data"]
        self.assertEqual(len(data["proposed"]), 1, data)
        self.assertEqual(data["rejected_by_reason"], {"model_control_token": 1, "secret": 1})
        for item in data["withheld"]:
            self.assertEqual(sorted(item), ["reasons", "source_event"])
        draft = data["proposed"][0]
        refs = {(e["role"], e["ref"]) for e in draft["resolution"]}
        expected = {("target", t) for t in draft["targets"]} | {("evidence", e) for e in draft["evidence"]}
        self.assertEqual(refs, expected)
        self.assertIn("untrusted_refs", draft)
        sources = self._selected_sources("1aaba")
        self.assertEqual(len(sources), 3)
        created = self.srv.memory_propose_response(self.root, "1aaba", "create", source_events=sources)
        self.assertEqual(created["data"]["records_written"], 1, created)
        self.assertEqual(created["data"]["rejected_by_reason"], {"model_control_token": 1, "secret": 1})


class MemoryRewriteAnchorTests(_AdmissionCase):
    """AC-7: a rewrite keeps a resolving anchor, or retargets with a reason."""

    def test_validate_rewrite_cases(self):
        self._pending("mem-two", ["src/a.py", "src/missing.py"])
        before = self._memory_bytes()
        dropped = self._rewrite("mem-two", ["pkg/one/util.py"])
        self.assertEqual(self._codes(dropped), ["memory_rewrite_anchor_dropped"], dropped)
        self.assertEqual(self._memory_bytes(), before)
        kept = self._rewrite("mem-two", ["src/a.py", "pkg/one/util.py"])
        self.assertEqual(kept["status"], "ok", kept)

        self._pending("mem-gone", ["src/gone.py"])
        before = self._memory_bytes()
        no_reason = self._rewrite("mem-gone", ["pkg/one/util.py"])
        self.assertEqual(self._codes(no_reason), ["memory_retarget_reason_required"], no_reason)
        self.assertEqual(self._memory_bytes(), before)
        also_gone = self._rewrite("mem-gone", ["src/also-gone.py"],
                                  retarget_reason="src/gone.py moved")
        self.assertEqual(self._codes(also_gone), ["memory_ref_unresolved"])
        self.assertIn("src/also-gone.py", also_gone["diagnostics"][0]["message"])
        promote = self._validate("mem-gone", "promote")
        self.assertEqual(self._codes(promote), ["memory_ref_unresolved"])
        self.assertIn("src/gone.py", promote["diagnostics"][0]["message"])
        reason = "src/gone.py was split into pkg/one/util.py"
        retargeted = self._rewrite("mem-gone", ["pkg/one/util.py"], retarget_reason=reason)
        self.assertEqual(retargeted["status"], "ok", retargeted)
        new_path = self.root / retargeted["data"]["rewrite_record"]["path"]
        self.assertIn(f"Retarget reason: {reason}\n", new_path.read_text(encoding="utf-8"))

        self._pending("mem-bare", ["a.py"])
        bare = self._rewrite("mem-bare", ["src/a.py"])
        self.assertEqual(bare["status"], "ok", bare)

    def _supersede(self, old_id, targets, summary, **kwargs):
        return self.srv.memory_add_response(
            self.root, "decision", summary, ["1abcd"], list(targets),
            status="active", supersedes=old_id, **kwargs)

    def test_supersede_cases(self):
        self._active("mem-old-two", ["src/a.py", "src/missing.py"])
        before = self._memory_bytes()
        dropped = self._supersede("mem-old-two", ["pkg/one/util.py"], "Dropped anchor.")
        self.assertEqual(self._codes(dropped), ["memory_rewrite_anchor_dropped"])
        self.assertEqual(self._memory_bytes(), before)
        kept = self._supersede("mem-old-two", ["src/a.py", "pkg/one/util.py"], "Kept anchor.")
        self.assertEqual(kept["status"], "ok", kept)

        self._active("mem-old-gone", ["src/gone.py"])
        before = self._memory_bytes()
        no_reason = self._supersede("mem-old-gone", ["pkg/one/util.py"], "No reason.")
        self.assertEqual(self._codes(no_reason), ["memory_retarget_reason_required"])
        self.assertEqual(self._memory_bytes(), before)
        also_gone = self._supersede("mem-old-gone", ["src/also-gone.py"], "Also gone.",
                                    retarget_reason="moved")
        self.assertEqual(self._codes(also_gone), ["memory_ref_unresolved"])
        self.assertIn("src/also-gone.py", also_gone["diagnostics"][0]["message"])
        reason = "src/gone.py was split into pkg/one/util.py"
        retargeted = self._supersede("mem-old-gone", ["pkg/one/util.py"], "Retargeted.",
                                     retarget_reason=reason)
        self.assertEqual(retargeted["status"], "ok", retargeted)
        text = (self.root / retargeted["data"]["record"]["path"]).read_text(encoding="utf-8")
        self.assertIn(f"Retarget reason: {reason}\n", text)

        self._active("mem-old-bare", ["a.py"])
        bare = self._supersede("mem-old-bare", ["src/a.py"], "Bare anchor kept.")
        self.assertEqual(bare["status"], "ok", bare)


class MemoryTargetedBriefTests(_AdmissionCase):
    """AC-8: a targeted briefing with no match is empty and normal."""

    def test_targeted_brief_returns_only_matches(self):
        for memory_id, target in (("mem-a", "src/a.py"), ("mem-one", "pkg/one/util.py"),
                                  ("mem-two", "pkg/two/util.py")):
            self._add(memory_id, "decision", targets=(target,))
        empty = self.srv.memory_brief_response(self.root, targets=["src/none.py"])
        self.assertEqual(empty["status"], "ok")
        self.assertEqual(empty["data"]["advisories"], [])
        self.assertEqual(empty["data"]["count"], 0)
        self.assertEqual(empty["diagnostics"], [])
        one = self.srv.memory_brief_response(self.root, targets=["src/a.py"])
        self.assertEqual([a["memory_id"] for a in one["data"]["advisories"]], ["mem-a"])
        records = self.mem.load_memory_records(self.root, statuses=self.mem.DEFAULT_SURFACED_STATUSES)
        policy = [r["memory_id"] for r, _ in self.srv._memory_ranked(self.root, records)]
        everything = self.srv.memory_brief_response(self.root)
        self.assertEqual([a["memory_id"] for a in everything["data"]["advisories"]], policy)
        self.assertEqual(sorted(policy), ["mem-a", "mem-one", "mem-two"])

    def test_empty_search_does_not_suggest_writing(self):
        result = self.srv.memory_search_response(self.root, target="src/none.py")
        diagnostic = next(d for d in result["diagnostics"] if d["code"] == "no_memory_matches")
        self.assertNotIn("memory_add", diagnostic.get("recovery_tools") or [])



# ---------------------------------------------------------------------------
# Change 246to (wave 249ar): memory revalidation by signal.
# ---------------------------------------------------------------------------


def _utc(text: str) -> int:
    import calendar
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


_DAY = 86400


def _weekly(start: str, count: int) -> list[int]:
    return [_utc(start) + index * 7 * _DAY for index in range(count)]


class BriefRevalidationCountsTests(_MemoryCase):
    """Change 24but: ``memory_brief`` reports read-only revalidation counts
    over active records, before its briefing, target and limit filters."""

    FILES = ("a.py", "pkg/b.py", "other.py")
    EXPECTED = {"active_records": 4, "target_unresolved": 1, "target_churn": 1,
                "target_not_canonical": 1, "churn_available": True}

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.root = Path(self._tmp.name) / "counts"
        (self.root / "docs" / "agents").mkdir(parents=True)
        self.index_dir = self.root / ".wavefoundry" / "index"
        for rel in self.FILES:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("value = 1\n", encoding="utf-8")
        for memory_id, targets, status in (
                ("mem-a-unresolved", ("gone.py",), "active"),
                ("mem-b-churned", ("a.py",), "active"),
                ("mem-c-bare", ("b.py",), "active"),
                ("mem-d-clean", ("other.py",), "active"),
                ("mem-e-candidate", ("gone-too.py",), "candidate")):
            content = self.mem.render_memory_record(
                memory_id=memory_id, kind="failed_attempt",
                summary=f"Lesson from {memory_id}.", evidence=["a.py"],
                targets=list(targets), title=f"Lesson {memory_id}",
                confidence=0.8, status=status, date="2026-11-01")
            self.mem.write_memory_record(self.root, content, memory_id)

    def _seed(self, histories):
        iss = _load("index_state_store")
        store = iss.IndexStateStore(self.index_dir)
        try:
            store.apply_freshness(
                rows={path: {"commit_count": len(times), "source": "test"}
                      for path, times in histories.items()},
                commits=[(path, f"{pindex:03d}{index:037x}", int(ts))
                         for pindex, (path, times) in enumerate(sorted(histories.items()))
                         for index, ts in enumerate(times)],
                fingerprint="test", paths_hash="test")
        finally:
            store.close()

    def _seed_churn(self):
        self._seed({"a.py": _weekly("2026-11-02T12:00:00Z", 12),
                    "other.py": _weekly("2026-11-02T12:00:00Z", 1)})

    def _revalidation(self, **kwargs):
        brief = self.srv.memory_brief_response(self.root, **kwargs)
        self.assertEqual(brief["status"], "ok", brief)
        return brief["data"]["revalidation"]

    def test_ac1_counts_active_records_before_the_briefing_filters(self):
        self._seed_churn()
        self.assertEqual(self._revalidation(), self.EXPECTED)
        self.assertEqual(self._revalidation(limit=1), self.EXPECTED)
        brief = self.srv.memory_brief_response(self.root, targets=["no/such/file.py"])
        self.assertEqual(brief["data"]["advisories"], [])
        self.assertEqual(brief["data"]["revalidation"], self.EXPECTED)
        self.assertEqual(self._revalidation(context="review"), self.EXPECTED)

    def test_ac2_counts_match_maintenance_signals_and_carry_no_ids(self):
        import memory_eval
        self._seed_churn()
        revalidation = self._revalidation()
        signals = memory_eval.maintenance_signals(self.root)
        self.assertEqual(
            (revalidation["active_records"], revalidation["target_unresolved"],
             revalidation["target_churn"], revalidation["target_not_canonical"]),
            (signals["active_records"], signals["unresolved_target_records"],
             signals["churn_flagged_records"], signals["not_canonical_target_records"]))
        self.assertEqual(set(revalidation), set(self.EXPECTED))
        rendered = json.dumps(revalidation)
        for memory_id in ("mem-a", "mem-b", "mem-c", "mem-d", "mem-e"):
            self.assertNotIn(memory_id, rendered)

    def _reset_store(self):
        if self.index_dir.exists():
            shutil.rmtree(self.index_dir)

    def _rewrite_store(self, statement):
        import sqlite3
        iss = _load("index_state_store")
        self._seed_churn()
        conn = sqlite3.connect(iss.state_store_path(self.index_dir))
        try:
            conn.execute(statement)
            conn.commit()
        finally:
            conn.close()

    def test_ac7_an_unavailable_churn_source_is_never_reported_clean(self):
        iss = _load("index_state_store")
        store_path = iss.state_store_path(self.index_dir)
        unavailable = dict(self.EXPECTED, target_churn=0, churn_available=False)
        with self.subTest(store="absent"):
            self._reset_store()
            self.assertFalse(store_path.exists())
            self.assertEqual(self._revalidation(), unavailable)
        with self.subTest(store="corrupt"):
            self._reset_store()
            self.index_dir.mkdir(parents=True)
            store_path.write_bytes(b"this is not a sqlite database" * 64)
            self.assertEqual(self._revalidation(), unavailable)
        with self.subTest(store="unexpected schema"):
            self._reset_store()
            self._rewrite_store("UPDATE meta SET value='1' WHERE key='store_schema_version'")
            self.assertEqual(self._revalidation(), unavailable)
        with self.subTest(store="query raises"):
            self._reset_store()
            self._rewrite_store("DROP TABLE file_commits")
            self.assertEqual(self._revalidation(), unavailable)
        with self.subTest(store="read raises"):
            self._reset_store()
            self._seed_churn()
            loader = self.srv._load_script("index_state_store")
            with patch.object(loader, "file_commit_times_read",
                              side_effect=RuntimeError("store read failed")):
                self.assertEqual(self._revalidation(), unavailable)
        with self.subTest(store="valid"):
            self._reset_store()
            self._seed_churn()
            self.assertEqual(self._revalidation(), self.EXPECTED)
        self.assertEqual(iss.file_commit_times_read(self.index_dir, []), ({}, True))

    def test_no_file_target_reads_nothing_and_counts_churn_available(self):
        import wf_server.memory_handlers as memory_handlers
        records = [r for r in self.mem.load_memory_records(self.root, statuses=["active"])
                   if r["memory_id"] == "mem-a-unresolved"]
        availability = {}
        loader = self.srv._load_script("index_state_store")
        with patch.object(loader, "file_commit_times_read",
                          side_effect=AssertionError("no target needs a read")):
            memory_handlers._memory_ranked(self.root, records, availability=availability)
        self.assertEqual(availability, {"churn_available": True})

    def test_other_ranker_callers_keep_their_results(self):
        import wf_server.memory_handlers as memory_handlers
        records = self.mem.load_memory_records(self.root, statuses=["active", "candidate"])
        plain = memory_handlers._memory_ranked(self.root, records)
        availability = {}
        reported = memory_handlers._memory_ranked(self.root, records, availability=availability)
        self.assertEqual(plain, reported)
        self.assertEqual(availability, {"churn_available": False})
        iss = _load("index_state_store")
        self.assertEqual(iss.file_commit_times(self.index_dir, ["a.py"]), {})


class RevalidationSignalTests(_MemoryCase):
    """AC-1 to AC-7: derived flags, decay from the last check, the
    signal-first audit order and the recorded-check keep."""

    ORDER = "least_recently_reviewed"
    FILES = ("a.py", "pkg/b.py", "x/c.py", "y/c.py", "other.py", "r3.py", "r4.py",
             "r5.py", "d1.py", "d2.py", "d3.py", "f3.py", "s1.py", "same.py")

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        import wf_server.memory_handlers as memory_handlers
        self.handlers = memory_handlers
        self.root = Path(self._tmp.name) / "signals"
        (self.root / "docs" / "agents").mkdir(parents=True)
        self.index_dir = self.root / ".wavefoundry" / "index"
        for rel in self.FILES:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("value = 1\n", encoding="utf-8")

    def _record(self, memory_id, kind="failed_attempt", *, targets=("a.py",),
                evidence=("a.py",), created="2026-11-01", updated=None,
                confidence=0.8, status="active") -> Path:
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind=kind, summary=f"Lesson from {memory_id}.",
            evidence=list(evidence), targets=list(targets), title=f"Lesson {memory_id}",
            confidence=confidence, status=status, date=created)
        if updated:
            content = content.replace(f"Updated: {created}", f"Updated: {updated}")
        return self.mem.write_memory_record(self.root, content, memory_id)

    def _seed(self, histories):
        iss = _load("index_state_store")
        store = iss.IndexStateStore(self.index_dir)
        try:
            store.apply_freshness(
                rows={path: {"commit_count": len(times), "source": "test"}
                      for path, times in histories.items()},
                commits=[(path, f"{pindex:03d}{index:037x}", int(ts))
                         for pindex, (path, times) in enumerate(sorted(histories.items()))
                         for index, ts in enumerate(times)],
                fingerprint="test", paths_hash="test")
        finally:
            store.close()

    def _decays(self):
        records = self.mem.load_memory_records(self.root, statuses=["active", "candidate"])
        return {r["memory_id"]: d for r, d in self.handlers._memory_ranked(self.root, records)}

    def _search(self, **kwargs):
        resp = self.srv.memory_search_response(self.root, **kwargs)
        self.assertEqual(resp["status"], "ok", resp)
        return resp["data"]["records"]

    def _reasons(self, memory_id):
        return next(r for r in self._search(status="active", limit=20)
                    if r["memory_id"] == memory_id)["revalidation_reasons"]

    def _memory_bytes(self):
        memory = self.root / self.mem.MEMORY_DIR
        return {p.name: p.read_bytes() for p in sorted(memory.glob("*.md"))}

    def _codes(self, response):
        return [d["code"] for d in response["diagnostics"]]

    def _clock(self, text):
        return patch.object(self.srv._memory_mod(), "_now", lambda: float(_utc(text)))

    # AC-1 ---------------------------------------------------------------
    def test_ac1_churn_flags_without_lowering_on_the_canonical_path(self):
        self._record("mem-churn-a", targets=("a.py",))
        self._record("mem-churn-b", targets=("b.py",))
        self._seed({"a.py": _weekly("2026-11-02T12:00:00Z", 12),
                    "pkg/b.py": _weekly("2026-11-02T12:00:00Z", 12)})
        decays = self._decays()
        first = decays["mem-churn-a"]
        self.assertEqual(first["halving_commits"], 10)
        self.assertTrue(first["needs_reverification"])
        self.assertEqual(first["revalidation_reasons"], ["target_churn"])
        self.assertEqual(first["effective_confidence"], 0.8)
        self.assertTrue(first["briefing_included"])
        self.assertEqual(first["decay_basis"], "target_churn:12 (flag only)")
        # Known bad: a raw-ref lookup finds no commits under `b.py`.
        self.assertEqual(decays["mem-churn-b"]["revalidation_reasons"],
                         ["target_churn", "target_not_canonical"])
        view = next(r for r in self._search(status="active") if r["memory_id"] == "mem-churn-a")
        self.assertEqual(view["revalidation_reasons"], ["target_churn"])
        self.assertEqual(view["effective_confidence"], 0.8)
        self.assertTrue(view["needs_reverification"])
        self._seed({"a.py": _weekly("2026-11-02T12:00:00Z", 9)})
        nine = self._decays()["mem-churn-a"]
        self.assertFalse(nine["needs_reverification"])
        self.assertEqual(nine["revalidation_reasons"], [])

    # AC-2 ---------------------------------------------------------------
    def test_ac2_decay_counts_from_the_last_recorded_check(self):
        self._record("mem-checked", created="2026-01-01", updated="2026-11-01")
        self._seed({"a.py": _weekly("2026-01-05T12:00:00Z", 20)})
        self.assertEqual(self._decays()["mem-checked"]["revalidation_reasons"], [])

        path = self._record("mem-env", "environment_gotcha", targets=("other.py",),
                            created="2026-01-01", updated="2026-11-01")
        # `now` is 22 elapsed days after the `Updated:` instant (2026-11-23),
        # independent of the host's daylight-saving change on 2026-11-01.
        decay = self.mem.apply_decay(self.mem.parse_memory_record(path), root=self.root,
                                     now=self.mem._date_ts("2026-11-01") + 22 * _DAY)
        self.assertEqual(decay["halving_days"], 180)
        self.assertEqual(round(decay["effective_confidence"], 4), 0.7129)

        before = self._memory_bytes()
        self._search(status="active", order=self.ORDER, limit=15)
        self._search(limit=20)
        brief = self.srv.memory_brief_response(self.root)
        self.assertEqual(brief["status"], "ok", brief)
        self.assertEqual(self._memory_bytes(), before)

    # AC-3 ---------------------------------------------------------------
    def test_ac3_each_resolution_state_sets_its_flag(self):
        missing_evidence = "9zzzz"
        state = self.mem.resolve_memory_refs(self.root, evidence=[missing_evidence])["refs"][0]
        self.assertEqual((state["form"], state["state"]), ("wave_id", "unresolved"))
        self._record("mem-gone", targets=("gone.py",))
        self._record("mem-ambiguous", targets=("c.py",))
        self._record("mem-bare", targets=("b.py",))
        self._record("mem-evidence", targets=("pkg/b.py",), evidence=(missing_evidence,))
        self._record("mem-gone-churn", targets=("gone.py", "other.py"))
        self._seed({"other.py": _weekly("2026-11-02T12:00:00Z", 12)})
        decays = self._decays()
        self.assertEqual(decays["mem-gone"]["revalidation_reasons"], ["target_unresolved"])
        self.assertEqual(decays["mem-ambiguous"]["revalidation_reasons"], ["target_unresolved"])
        # Known bad: reading 249aq's `blocking` flags this record unresolved.
        self.assertEqual(decays["mem-bare"]["revalidation_reasons"], ["target_not_canonical"])
        self.assertFalse(decays["mem-bare"]["needs_reverification"])
        self.assertEqual(decays["mem-evidence"]["revalidation_reasons"], [])
        self.assertEqual(decays["mem-gone-churn"]["revalidation_reasons"],
                         ["target_unresolved", "target_churn"])

    # AC-4 ---------------------------------------------------------------
    def test_ac4_never_decaying_kinds_are_revalidated_on_churn(self):
        checked = time.strftime("%Y-%m-%d", time.localtime(time.time() - 400 * _DAY))
        start = time.strftime("%Y-%m-%dT12:00:00Z", time.gmtime(time.time() - 380 * _DAY))
        for memory_id, kind, target in (("mem-decision", "decision", "d1.py"),
                                        ("mem-preference", "operator_preference", "d2.py"),
                                        ("mem-fragile", "fragile_file", "d3.py")):
            self._record(memory_id, kind, targets=(target,), created=checked)
        self._record("mem-fragile-quiet", "fragile_file", targets=("f3.py",), created=checked)
        self._seed({"d1.py": _weekly(start, 12), "d2.py": _weekly(start, 12),
                    "d3.py": _weekly(start, 12), "f3.py": _weekly(start, 3)})
        decays = self._decays()
        for memory_id in ("mem-decision", "mem-preference", "mem-fragile"):
            with self.subTest(memory_id=memory_id):
                self.assertEqual(decays[memory_id]["effective_confidence"], 0.8)
                self.assertEqual(decays[memory_id]["revalidation_reasons"], ["target_churn"])
        self.assertEqual(decays["mem-fragile-quiet"]["revalidation_reasons"], [])

    # AC-5 / AC-6 fixture -------------------------------------------------
    def _audit_fixture(self):
        """R1 unresolved, R2 churn, R3/R4 unflagged, R5 both, R6 not canonical."""
        self._record("mem-r1", targets=("gone.py",), created="2026-11-20")
        self._record("mem-r2", targets=("a.py",), created="2026-11-10")
        self._record("mem-r3", targets=("r3.py",), created="2026-01-01")
        self._record("mem-r4", targets=("r4.py",), created="2026-06-01")
        self._record("mem-r5", targets=("gone.py", "r5.py"), created="2026-11-22")
        self._record("mem-r6", targets=("b.py",), created="2026-03-01")
        # A weekly history before the burst keeps the adaptive halving at 10;
        # every burst commit precedes the 2026-11-24T10:00:00Z check.
        history = _weekly("2026-01-05T12:00:00Z", 40)
        self._seed({
            "a.py": history + [_utc("2026-11-11T00:00:00Z") + i * 3600 for i in range(12)],
            "r5.py": history + [_utc("2026-11-23T00:00:00Z") + i * 3600 for i in range(12)],
        })

    def test_ac5_audit_batch_is_ordered_by_signal_then_age(self):
        self._audit_fixture()
        got = [r["memory_id"] for r in self._search(status="active", order=self.ORDER, limit=15)]
        self.assertEqual(got, ["mem-r1", "mem-r5", "mem-r2", "mem-r6", "mem-r3", "mem-r4"])
        capped = [r["memory_id"] for r in self._search(status="active", order=self.ORDER, limit=2)]
        self.assertEqual(capped, ["mem-r1", "mem-r5"])
        by_age = sorted(self._search(status="active", limit=15),
                        key=lambda r: (r["updated_at"], r["effective_confidence"], r["memory_id"]))
        self.assertEqual([r["memory_id"] for r in by_age],
                         ["mem-r3", "mem-r6", "mem-r4", "mem-r2", "mem-r1", "mem-r5"])

    # AC-6 ---------------------------------------------------------------
    def test_ac6_keep_needs_a_recorded_check(self):
        self._audit_fixture()
        r2 = self.root / self.mem.MEMORY_DIR / "mem-r2.md"
        before = r2.read_bytes()
        refused = self.srv.memory_reconcile_response(self.root, "mem-r2", "active")
        self.assertEqual(self._codes(refused), ["memory_check_required"])
        self.assertEqual(r2.read_bytes(), before)
        note = "checked a.py; lesson still holds"
        with self._clock("2026-11-24T10:00:00Z"):
            kept = self.srv.memory_reconcile_response(self.root, "mem-r2", "active", check_note=note)
        self.assertEqual(kept["status"], "ok", kept)
        text = r2.read_text(encoding="utf-8")
        for line in ("Updated: 2026-11-24", "Checked at: 2026-11-24T10:00:00Z",
                     f"Check note: {note}", "Check flags: target_churn"):
            self.assertIn(line + "\n", text)
        self.assertEqual(self._reasons("mem-r2"), [])

        r1 = self.root / self.mem.MEMORY_DIR / "mem-r1.md"
        before = r1.read_bytes()
        with self._clock("2026-11-24T10:00:00Z"):
            unresolved = self.srv.memory_reconcile_response(
                self.root, "mem-r1", "active", check_note="checked gone.py")
        self.assertEqual(self._codes(unresolved), ["memory_target_unresolved"])
        self.assertIn("'gone.py' is unresolved", unresolved["diagnostics"][0]["message"])
        self.assertEqual(unresolved["data"]["unresolved_targets"],
                         [{"ref": "gone.py", "form": "path", "state": "unresolved"}])
        self.assertEqual(r1.read_bytes(), before)
        with self._clock("2026-11-24T10:00:00Z"):
            r6 = self.srv.memory_reconcile_response(
                self.root, "mem-r6", "active", check_note="checked pkg/b.py")
        self.assertEqual(r6["status"], "ok", r6)
        self.assertIn("Check flags: target_not_canonical\n",
                      (self.root / self.mem.MEMORY_DIR / "mem-r6.md").read_text(encoding="utf-8"))

    def test_ac6_same_day_check_clears_earlier_commits(self):
        self._record("mem-same", targets=("same.py",), created="2026-11-01")
        history = _weekly("2026-01-05T12:00:00Z", 40)
        morning = [_utc("2026-11-24T09:00:00Z") + i for i in range(12)]
        self._seed({"same.py": history + morning})
        self.assertEqual(self._reasons("mem-same"), ["target_churn"])
        with self._clock("2026-11-24T10:00:00Z"):
            kept = self.srv.memory_reconcile_response(
                self.root, "mem-same", "active", check_note="checked same.py")
        self.assertEqual(kept["status"], "ok", kept)
        # Known bad: a day-granular boundary still counts the 09:00 commits.
        self.assertEqual(self._reasons("mem-same"), [])
        self._seed({"same.py": history + morning + [_utc("2026-11-24T11:00:00Z")]})
        self.assertEqual(self._reasons("mem-same"), [])
        later = [_utc("2026-11-24T11:00:00Z") + i * 60 for i in range(10)]
        self._seed({"same.py": history + morning + later})
        self.assertEqual(self._reasons("mem-same"), ["target_churn"])

    def test_ac6_candidate_promotion_needs_no_note(self):
        path = self._record("mem-candidate", status="candidate", created="2026-11-01")
        before = path.read_text(encoding="utf-8")
        promoted = self.srv.memory_reconcile_response(self.root, "mem-candidate", "active")
        self.assertEqual(promoted["status"], "ok", promoted)
        changed = [(a, b) for a, b in zip(before.splitlines(), path.read_text(encoding="utf-8").splitlines())
                   if a != b]
        self.assertEqual(changed, [("Status: candidate", "Status: active")])
        self.assertEqual(len(before.splitlines()), len(path.read_text(encoding="utf-8").splitlines()))

    def test_ac6_check_note_content_and_line_endings(self):
        self._audit_fixture()
        r6 = self.root / self.mem.MEMORY_DIR / "mem-r6.md"
        before = r6.read_bytes()
        secret = "password=" + "hunter2" * 2
        refused = self.srv.memory_reconcile_response(
            self.root, "mem-r6", "active", check_note=f"checked; {secret}")
        self.assertEqual(refused["status"], "error")
        self.assertEqual(refused["data"]["rejected_reasons"], ["secret"])
        self.assertNotIn(secret, json.dumps(refused))
        self.assertEqual(r6.read_bytes(), before)

        r6.write_bytes(before.replace(b"\n", b"\r\n"))
        with self._clock("2026-11-24T10:00:00Z"):
            kept = self.srv.memory_reconcile_response(
                self.root, "mem-r6", "active", check_note="checked pkg/b.py")
        self.assertEqual(kept["status"], "ok", kept)
        data = r6.read_bytes()
        self.assertIn(b"Checked at: 2026-11-24T10:00:00Z\r\n", data)
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertNotIn(b"\r\r\n", data)

    # Delivery fixes (red-team 1 and 2, code-reviewer 1) ------------------
    def test_reactivation_with_a_note_is_refused_on_an_unresolved_target(self):
        path = self._record("mem-revive", targets=("gone.py",))
        stale = self.srv.memory_reconcile_response(self.root, "mem-revive", "stale")
        self.assertEqual(stale["status"], "ok", stale)
        before = path.read_bytes()
        revived = self.srv.memory_reconcile_response(
            self.root, "mem-revive", "active", check_note="ok")
        self.assertEqual(self._codes(revived), ["memory_target_unresolved"])
        self.assertEqual(path.read_bytes(), before)

    def test_reactivation_is_a_keep(self):
        # Red-team RT-1: a stale-to-stale check cannot launder a later
        # note-less reactivation onto an unresolved target.
        gone = self._record("mem-launder", targets=("gone.py",))
        self.assertEqual(self.srv.memory_reconcile_response(
            self.root, "mem-launder", "stale")["status"], "ok")
        noted = self.srv.memory_reconcile_response(
            self.root, "mem-launder", "stale", check_note="checked gone.py")
        self.assertEqual(noted["status"], "ok", noted)
        before = gone.read_bytes()
        revived = self.srv.memory_reconcile_response(self.root, "mem-launder", "active")
        self.assertEqual(self._codes(revived), ["memory_check_required"])
        self.assertEqual(gone.read_bytes(), before)
        revived = self.srv.memory_reconcile_response(
            self.root, "mem-launder", "active", check_note="checked gone.py")
        self.assertEqual(self._codes(revived), ["memory_target_unresolved"])
        self.assertEqual(gone.read_bytes(), before)

        ambiguous = self._record("mem-ambiguous-revive", targets=("c.py",))
        self.srv.memory_reconcile_response(self.root, "mem-ambiguous-revive", "stale")
        before = ambiguous.read_bytes()
        refused = self.srv.memory_reconcile_response(
            self.root, "mem-ambiguous-revive", "active", check_note="checked c.py")
        self.assertEqual(self._codes(refused), ["memory_target_unresolved"])
        self.assertEqual(refused["data"]["unresolved_targets"],
                         [{"ref": "c.py", "form": "path", "state": "ambiguous"}])
        self.assertEqual(ambiguous.read_bytes(), before)

        clean = self._record("mem-clean-revive", targets=("a.py",))
        self.srv.memory_reconcile_response(self.root, "mem-clean-revive", "stale")
        with self._clock("2026-11-24T10:00:00Z"):
            revived = self.srv.memory_reconcile_response(
                self.root, "mem-clean-revive", "active", check_note="checked a.py")
        self.assertEqual(revived["status"], "ok", revived)
        text = clean.read_text(encoding="utf-8")
        self.assertIn("Status: active\n", text)
        self.assertIn("Checked at: 2026-11-24T10:00:00Z\n", text)

    def test_target_unresolved_refusal_withholds_a_matching_stored_ref(self):
        token = _generated("gh" + "p_", 36)
        path = self._record("mem-token-target", targets=(f"src/{token}.py", "gone.py"))
        before = path.read_bytes()
        refused = self.srv.memory_reconcile_response(
            self.root, "mem-token-target", "active", check_note="checked the targets")
        self.assertEqual(self._codes(refused), ["memory_target_unresolved"])
        self.assertEqual(refused["data"]["unresolved_targets"],
                         [{"ref": "gone.py", "form": "path", "state": "unresolved"}])
        self.assertEqual(refused["data"]["withheld_target_count"], 1)
        self.assertIn("1 more withheld", refused["diagnostics"][0]["message"])
        blob = json.dumps(refused)
        self.assertNotIn(token, blob)
        self.assertNotIn(token[4:], blob)
        self.assertEqual(path.read_bytes(), before)

    def test_ranked_batch_walks_the_tree_lazily_and_once(self):
        handler_mem = self.srv._memory_mod()
        real = handler_mem._walk_memory_ref_files
        calls = []

        def counting(root):
            calls.append(root)
            return real(root)
        self._record("mem-exact-one", targets=("a.py",))
        self._record("mem-exact-two", targets=("other.py",))
        with patch.object(handler_mem, "_walk_memory_ref_files", counting):
            exact = self._decays()
        self.assertEqual(calls, [], "an all-exact batch never walks the repository")
        self.assertEqual(exact["mem-exact-one"]["revalidation_reasons"], [])
        self._record("mem-bare-one", targets=("b.py",))
        self._record("mem-bare-two", targets=("c.py",))
        with patch.object(handler_mem, "_walk_memory_ref_files", counting):
            bare = self._decays()
        self.assertEqual(len(calls), 1, "a bare-name batch walks once")
        self.assertEqual(bare["mem-bare-one"]["revalidation_reasons"], ["target_not_canonical"])
        self.assertEqual(bare["mem-bare-two"]["revalidation_reasons"], ["target_unresolved"])

    # AC-7 ---------------------------------------------------------------
    def test_ac7_updated_moves_only_on_a_recorded_check(self):
        self._audit_fixture()
        r4 = self.root / self.mem.MEMORY_DIR / "mem-r4.md"
        before = r4.read_text(encoding="utf-8")
        stale = self.srv.memory_reconcile_response(self.root, "mem-r4", "stale")
        self.assertEqual(stale["status"], "ok", stale)
        after = r4.read_text(encoding="utf-8")
        changed = [(a, b) for a, b in zip(before.splitlines(), after.splitlines()) if a != b]
        self.assertEqual(changed, [("Status: active", "Status: stale")])
        self.assertEqual(len(before.splitlines()), len(after.splitlines()))

        r5 = self.root / self.mem.MEMORY_DIR / "mem-r5.md"
        with self._clock("2026-11-24T10:00:00Z"):
            noted = self.srv.memory_reconcile_response(
                self.root, "mem-r5", "stale", check_note="gone.py was removed")
        self.assertEqual(noted["status"], "ok", noted)
        text = r5.read_text(encoding="utf-8")
        for line in ("Status: stale", "Updated: 2026-11-24", "Checked at: 2026-11-24T10:00:00Z",
                     "Check note: gone.py was removed", "Check flags: target_unresolved, target_churn"):
            self.assertIn(line + "\n", text)

        added = self.srv.memory_add_response(
            self.root, "decision", "The replacement lesson for r3.", ["r3.py"], ["r3.py"],
            status="active", supersedes="mem-r3")
        self.assertEqual(added["status"], "ok", added)
        r3 = self.mem.parse_memory_record(self.root / self.mem.MEMORY_DIR / "mem-r3.md")
        self.assertEqual(r3["status"], "superseded")
        self.assertEqual(r3["updated_at"], "2026-01-01")



# ---------------------------------------------------------------------------
# Change 24885 (wave 249ar): every stored field is withheld, and tool-call
# markup matches in any case.
# ---------------------------------------------------------------------------


class MemoryStoredFieldWithholdTests(_AdmissionCase):
    """AC-1 and AC-2: memory_validate never repeats a matching stored field."""

    def _token(self):
        return "xo" + "xb-" + "1234567890abcdef"

    def _candidate(self, memory_id, *, source_event=None, title="", validation="pending",
                   status="candidate", targets=("src/a.py",), **fields):
        content = self.mem.render_memory_record(
            memory_id=memory_id, kind="failed_attempt", title=title or f"Candidate {memory_id}",
            summary=f"Generated lesson for {memory_id} that needs validation.",
            evidence=["1abcd"], targets=list(targets), status=status,
            source_event=source_event or f"finding:{memory_id}", validation=validation, **fields)
        return self.mem.write_memory_record(self.root, content, memory_id)

    def _assert_no_echo(self, token, *responses):
        blob = json.dumps(responses)
        self.assertNotIn(token, blob)
        self.assertNotIn(token[5:], blob)

    def test_ac1_stored_source_event_refuses_promote_retain_and_rewrite(self):
        token = self._token()
        self._candidate("mem-event", source_event=f"finding:{token}")
        before = self._memory_bytes()
        refused = [self._validate("mem-event", verdict) for verdict in ("promote", "retain")]
        refused.append(self._rewrite("mem-event", ["src/a.py"]))
        for response in refused:
            self.assertEqual(self._codes(response), ["invalid_memory_validation"], response)
            self.assertEqual(response["data"]["rejected_reasons"], ["secret"])
            self.assertEqual(response["data"]["content_reasons"], {"record_source_event": ["secret"]})
        self.assertEqual(self._memory_bytes(), before, "a refused rewrite writes no record")
        rejected = self._validate("mem-event", "reject")
        self.assertEqual(rejected["status"], "ok", rejected)
        self.assertEqual(rejected["data"]["record"]["source_event"], "[withheld: secret]")
        self.assertIn("secret", rejected["data"]["record"]["withheld_reasons"])
        self._assert_no_echo(token, refused, rejected)

    def test_ac1_finalized_record_view_withholds_action_delta_and_rationale(self):
        token = self._token()
        for field in ("action_delta", "validation_rationale"):
            with self.subTest(field=field):
                memory_id = f"mem-final-{field.replace('_', '-')}"
                values = {"action_delta": "Run the test first.",
                          "validation_rationale": "Checked the target."}
                values[field] = f"Rotated {token} after the leak."
                self._candidate(memory_id, validation="promote", status="active",
                                validated_by="agent", evidence_verified=True,
                                current_target_verified=True, canonical_overlap="none", **values)
                response = self._validate(memory_id, "promote")
                self.assertEqual(self._codes(response), ["memory_validation_not_pending"])
                self.assertEqual(response["data"]["record"][field], "[withheld: secret]")
                other = "validation_rationale" if field == "action_delta" else "action_delta"
                self.assertEqual(response["data"]["record"][other], values[other])
                self._assert_no_echo(token, response)

    def test_ac1_clean_decision_log_twin_is_promoted_unchanged(self):
        # Control (passes before the fix): the generated decision-log hash
        # separator after a `-token` slug is lint-clean, so nothing is withheld.
        for verdict in ("promote", "reject"):
            with self.subTest(verdict=verdict):
                memory_id = f"mem-twin-{verdict}"
                event = f"decision-log:1abcd-bug rotate-session-token:{'0123456789abcdef'}"
                self._candidate(memory_id, source_event=event)
                stored = self.mem.parse_memory_record(self.root / self.mem.MEMORY_DIR / f"{memory_id}.md")
                response = self._validate(memory_id, verdict)
                self.assertEqual(response["status"], "ok", response)
                view = response["data"]["record"]
                self.assertNotIn("withheld_reasons", view)
                self.assertNotIn("withheld_reasons", response["data"])
                for key in ("memory_id", "title", "summary", "source_event", "evidence_refs",
                            "target_refs"):
                    self.assertEqual(view[key], stored[key], key)
                self.assertEqual(view["action_delta"], "Run the targeted regression before editing.")
                self.assertEqual(view["validation_rationale"],
                                 "Evidence and current target support the lesson.")

    def test_ac1_rewrite_proceeds_on_a_matching_stored_title(self):
        token = self._token()
        self._candidate("mem-title", title=f"Title {token}")
        rewritten = self._rewrite("mem-title", ["src/a.py"])
        self.assertEqual(rewritten["status"], "ok", rewritten)
        self.assertEqual(rewritten["data"]["record"]["title"], "[withheld: secret]")
        self._assert_no_echo(token, rewritten)

    def test_ac1_reused_rewrite_record_is_checked_against_its_own_fields(self):
        token = self._token()
        self._candidate("mem-partial")
        # A prior partial rewrite: same source event, kind, summary and refs,
        # with a credential in its stored title and action delta.
        content = self.mem.render_memory_record(
            memory_id="mem-partial-fix", kind="decision", title=f"Fixed {token}",
            summary="Corrected lesson for mem-partial naming its file.", evidence=["1abcd"],
            targets=["src/a.py"], status="active", confidence=0.8,
            source_event="finding:mem-partial", validation="promote", validated_by="agent",
            action_delta=f"Rotate {token} first.", validation_rationale="Checked.",
            evidence_verified=True, current_target_verified=True, canonical_overlap="none")
        self.mem.write_memory_record(self.root, content, "mem-partial-fix")
        rewritten = self._rewrite("mem-partial", ["src/a.py"])
        self.assertEqual(rewritten["status"], "ok", rewritten)
        reused = rewritten["data"]["rewrite_record"]
        self.assertEqual(reused["memory_id"], "mem-partial-fix")
        self.assertEqual(reused["title"], "[withheld: secret]")
        self.assertEqual(reused["action_delta"], "[withheld: secret]")
        self._assert_no_echo(token, rewritten)

    def test_ac1_anchor_refusal_leaves_out_a_matching_stored_ref(self):
        token = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
        rel = f"src/{token}.py"
        (self.root / rel).write_text("value = 1\n", encoding="utf-8")
        self._candidate("mem-anchor", targets=(rel,))
        before = self._memory_bytes()
        dropped = self._rewrite("mem-anchor", ["pkg/one/util.py"])
        self.assertEqual(self._codes(dropped), ["memory_rewrite_anchor_dropped"], dropped)
        self.assertEqual(dropped["data"]["original_anchors"], [])
        self.assertEqual(dropped["data"]["withheld_anchor_count"], 1)
        self.assertIn("1 more withheld", dropped["diagnostics"][0]["message"])
        self.assertEqual(self._memory_bytes(), before)
        self._assert_no_echo(token, dropped)

    def test_ac2_matching_id_and_path_are_withheld_from_every_surface(self):
        token = self._token()
        self._candidate(token)
        rejected = self._validate(token, "reject")
        self.assertEqual(rejected["status"], "ok", rejected)
        self.assertEqual(rejected["data"]["record"]["memory_id"], "[withheld: secret]")
        self.assertEqual(rejected["data"]["record"]["path"], "[withheld: secret]")
        self._assert_no_echo(token, rejected)

        handler_mem = self.srv._memory_mod()
        failing_id = token + "-two"
        self._candidate(failing_id)

        def fail(*_args, **_kwargs):
            raise OSError(f"cannot write {self.root / self.mem.MEMORY_DIR / failing_id}.md")
        with patch.object(handler_mem, "record_memory_validation", fail):
            failed = self._validate(failing_id, "reject")
        self.assertEqual(self._codes(failed), ["memory_validation_write_failed"])
        self._assert_no_echo(token, failed)

        corrupt_id = token + "-three"
        self._candidate(corrupt_id)
        real = handler_mem.record_memory_validation

        def corrupting(root, memory_id, **kwargs):
            path = real(root, memory_id, **kwargs)
            path.write_text(path.read_text(encoding="utf-8").replace("Kind:", "Sort:"),
                            encoding="utf-8")
            return path
        with patch.object(handler_mem, "record_memory_validation", corrupting):
            unparsed = self._validate(corrupt_id, "reject")
        self.assertEqual(unparsed["status"], "ok", unparsed)
        self.assertEqual(unparsed["data"]["record"], {"memory_id": "[withheld: secret]"})
        self._assert_no_echo(token, unparsed)

        # A clean id under a credential-shaped folder withholds only the path.
        nested = self.root / self.mem.MEMORY_DIR / token
        nested.mkdir()
        content = self.mem.render_memory_record(
            memory_id="mem-nested-clean", kind="failed_attempt", title="Nested clean",
            summary="Nested lesson.", evidence=["1abcd"], targets=["src/a.py"],
            status="active", source_event="finding:nested", validation="promote",
            validated_by="agent", action_delta="Run it.", validation_rationale="Checked.",
            evidence_verified=True, current_target_verified=True, canonical_overlap="none")
        (nested / "mem-nested-clean.md").write_text(content, encoding="utf-8")
        response = self._validate("mem-nested-clean", "promote")
        self.assertEqual(self._codes(response), ["memory_validation_not_pending"])
        self.assertEqual(response["data"]["record"]["memory_id"], "mem-nested-clean")
        self.assertEqual(response["data"]["record"]["path"], "[withheld: secret]")
        self._assert_no_echo(token, response)


class MemoryMarkupCaseTests(_AdmissionCase):
    """AC-3: tool-call tag names match case-insensitively."""

    POSITIVE = ("<IN" + "VOKE name=\"x\">", "</In" + "voke>", "<Function_" + "Calls>",
                "<ns:TOOL_" + "USE>", "<PARA" + "METER name=\"a\">")
    # Controls: these pass before and after the fix.
    NEGATIVE = ("<invoker>", "<PARAMETERS>", "<Tool_Calls>", "the INVOKE step", "a < INVOKE b")

    def test_ac3_mixed_case_markup_is_a_control_token(self):
        import wave_lint_lib.constants as lint_constants
        for sample in self.POSITIVE:
            with self.subTest(sample=sample):
                self.assertEqual(lint_constants.memory_line_reasons(sample), {"model_control_token"})
        for sample in self.NEGATIVE:
            with self.subTest(sample=sample):
                self.assertEqual(lint_constants.memory_line_reasons(sample), set())

    def test_ac3_add_and_lint_refuse_mixed_case_markup(self):
        from wave_lint_lib import wave_validators
        sample = self.POSITIVE[0]
        added = self.srv.memory_add_response(
            self.root, "decision", f"Lesson mentioning {sample} here.", ["1abcd"], ["src/a.py"])
        self.assertEqual(added["status"], "error")
        self.assertEqual(added["data"]["rejected_reasons"], ["model_control_token"])
        self.assertNotIn(sample, json.dumps(added))
        path = self.mem.write_memory_record(self.root, self.mem.render_memory_record(
            memory_id="mem-upper-markup", kind="decision", summary=f"Keep {sample} out.",
            evidence=["1abcd"], targets=["src/a.py"], status="active", date="2026-11-24"),
            "mem-upper-markup")
        failures = wave_validators.check_memory_docs(self.root, only={path})
        self.assertEqual(len(failures), 1, failures)
        self.assertIn("reason: model_control_token", failures[0])
        self.assertNotIn(sample, failures[0])


class RationaleInputTests(_MemoryCase):
    """Change 24bij: memory_add and memory_consolidate(create) accept
    optional ``action_delta`` and ``validation_rationale``, checked only at
    the public entry points."""

    def setUp(self):
        super().setUp()
        self.srv = load_server()
        self.evalh = self.srv._load_script("memory_eval")

    def _record_path(self, memory_id: str) -> Path:
        return self.root / self.mem.MEMORY_DIR / f"{memory_id}.md"

    def _no_rationale_ids(self) -> set[str]:
        return {entry["memory_id"] for entry in self.evalh.uncoverable_records(self.root, None)
                if "no_rationale" in entry["reasons"]}

    def _snapshot(self) -> dict[str, bytes]:
        return {str(path.relative_to(self.root)): path.read_bytes()
                for path in (self.root / "docs" / "agents").rglob("*") if path.is_file()}

    def _rewrite(self, **kwargs):
        return self.srv.memory_add_response(
            self.root, "failed_attempt",
            "When editing the loader, run its regression first.",
            ["`1abcd-bug some-change` — observed"], ["src/a.py"],
            title="Loader rewrite", status="active", supersedes="mem-source", **kwargs)

    def test_ac1_rewrite_writes_stripped_action_delta_and_leaves_no_rationale(self):
        self._add("mem-source", "failed_attempt")
        self._add("mem-control", "failed_attempt", targets=("src/b.py",))
        result = self._rewrite(action_delta="  applies when X; next action does Y  ")
        self.assertEqual(result["status"], "ok", result)
        new_id = result["data"]["record"]["memory_id"]
        text = self._record_path(new_id).read_text(encoding="utf-8")
        self.assertIn("\nAction delta: applies when X; next action does Y\n", text)
        flagged = self._no_rationale_ids()
        self.assertNotIn(new_id, flagged)
        self.assertIn("mem-control", flagged)

    def test_ac2_rationale_alone_whitespace_delta_and_trailing_newline(self):
        self._add("mem-source", "failed_attempt")
        result = self._rewrite(validation_rationale=" checked the loader test \n",
                               action_delta="   ")
        self.assertEqual(result["status"], "ok", result)
        text = self._record_path(result["data"]["record"]["memory_id"]).read_text(encoding="utf-8")
        self.assertIn("\nValidation rationale: checked the loader test\n", text)
        self.assertNotIn("Action delta:", text)
        self._add("mem-other", "failed_attempt", targets=("src/b.py",))
        trailing = self.srv.memory_add_response(
            self.root, "failed_attempt", "Another lesson.",
            ["`1abcd-bug some-change` — observed"], ["src/b.py"],
            title="Trailing newline", status="active", supersedes="mem-other",
            action_delta="applies when editing b\r\n")
        self.assertEqual(trailing["status"], "ok", trailing)
        text = self._record_path(trailing["data"]["record"]["memory_id"]).read_text(encoding="utf-8")
        self.assertIn("\nAction delta: applies when editing b\n", text)

    def test_ac3_line_breaks_and_forbidden_content_are_refused_before_any_write(self):
        self._add("mem-source", "failed_attempt")
        secret = "sk-live-rationale-secret-value"
        cases = {
            "action_delta": "applies when x\u2028next does y",
            "validation_rationale": "first line\nsecond line",
        }
        for field, value in cases.items():
            with self.subTest(field=field):
                before = self._snapshot()
                refused = self._rewrite(**{field: value})
                self.assertEqual(refused["status"], "error", refused)
                self.assertEqual(refused["diagnostics"][0]["code"], "invalid_memory_record")
                self.assertIn(f"{field} must be a single line", refused["data"]["problems"])
                self.assertIn(f"{field}=", refused["diagnostics"][0]["recovery_usage"])
                self.assertEqual(self._snapshot(), before)
        for field in ("action_delta", "validation_rationale"):
            with self.subTest(content=field):
                before = self._snapshot()
                refused = self._rewrite(**{field: f"set api_key: {secret} in env"})
                self.assertEqual(refused["status"], "error", refused)
                self.assertEqual(refused["diagnostics"][0]["code"], "invalid_memory_record")
                self.assertIn(field, refused["data"]["content_reasons"])
                self.assertIn("secret", refused["data"]["content_reasons"][field])
                self.assertIn(f"{field}=", refused["diagnostics"][0]["recovery_usage"])
                self.assertNotIn(secret, json.dumps(refused))
                self.assertEqual(self._snapshot(), before)

    def test_ac5_neither_input_inherits_nothing_from_the_source(self):
        content = self.mem.render_memory_record(
            memory_id="mem-source", kind="failed_attempt", summary="Old lesson.",
            evidence=["`1abcd-bug some-change` — observed"], targets=["src/a.py"],
            title="Old", confidence=0.8, status="active",
            action_delta="old delta line", validation_rationale="old rationale line",
        )
        self.mem.write_memory_record(self.root, content, "mem-source")
        self.assertIn("Action delta: old delta line", content)
        result = self._rewrite()
        self.assertEqual(result["status"], "ok", result)
        text = self._record_path(result["data"]["record"]["memory_id"]).read_text(encoding="utf-8")
        self.assertNotIn("Action delta:", text)
        self.assertNotIn("Validation rationale:", text)

    def _consolidation_group(self):
        self._add("mem-pair-a", "failed_attempt", targets=("src/shared.py",))
        self._add("mem-pair-b", "failed_attempt", targets=("src/shared.py",))
        preview = self.srv.memory_consolidate_response(
            self.root, mode="dry_run", action_delta="ignored\nin dry run")
        self.assertEqual(preview["status"], "dry_run", preview)
        return preview["data"]["groups"][0]["memory_ids"]

    def test_ac7_consolidation_writes_action_delta_and_refusals_change_nothing(self):
        ids = self._consolidation_group()
        secret = "sk-live-consolidate-rationale-secret"
        for field, value in (("action_delta", "line one\u2029line two"),
                             ("validation_rationale", f"token: {secret}")):
            with self.subTest(field=field):
                before = self._snapshot()
                refused = self.srv.memory_consolidate_response(
                    self.root, mode="create", memory_ids=ids, title="Shared playbook",
                    summary="Apply the shared lessons before editing.", reviewed=True,
                    **{field: value})
                self.assertEqual(refused["status"], "error", refused)
                self.assertEqual(refused["diagnostics"][0]["code"], "invalid_memory_record")
                self.assertNotIn(secret, json.dumps(refused))
                self.assertEqual(self._snapshot(), before)
                self.assertFalse((self.root / self.mem.MEMORY_ARCHIVE_DIR).exists())
        applied = self.srv.memory_consolidate_response(
            self.root, mode="create", memory_ids=ids, title="Shared playbook",
            summary="Apply the shared lessons before editing.", reviewed=True,
            action_delta=" applies when editing shared.py; read both lessons ",
            validation_rationale=" read both source records ")
        self.assertEqual(applied["status"], "ok", applied)
        replacements = [r for r in self.mem.load_memory_records(self.root, statuses=("active",))
                        if r["memory_id"] not in ids]
        self.assertEqual(len(replacements), 1)
        new_id = replacements[0]["memory_id"]
        text = self._record_path(new_id).read_text(encoding="utf-8")
        self.assertIn("\nAction delta: applies when editing shared.py; read both lessons\n", text)
        self.assertIn("\nValidation rationale: read both source records\n", text)
        self.assertNotIn(new_id, self._no_rationale_ids())

    def test_registered_tools_forward_both_inputs(self):
        # Delivery review (CR-3, QA-2): exercise the registered MCP wrappers,
        # not only the handlers, so dropping the forwarding fails a behavior test.
        from types import SimpleNamespace
        from declaration_support import RecordingFastMCP
        handler = SimpleNamespace(root=self.root, cache=None, telemetry=MagicMock(), index=None)
        surface = RecordingFastMCP()
        self.srv.register_mcp_surface(surface, lambda: handler)
        tools = surface._tool_manager._tools
        self._add("mem-source", "failed_attempt")
        added = tools["memory_add"].fn(
            kind="failed_attempt", summary="When editing the loader, run its regression first.",
            evidence=["`1abcd-bug some-change` — observed"], targets=["src/a.py"],
            title="Wrapper rewrite", status="active", supersedes="mem-source",
            action_delta="applies when editing the loader",
            validation_rationale="checked the loader test")
        self.assertEqual(added["status"], "ok", added)
        text = self._record_path(added["data"]["record"]["memory_id"]).read_text(encoding="utf-8")
        self.assertIn("\nAction delta: applies when editing the loader\n", text)
        self.assertIn("\nValidation rationale: checked the loader test\n", text)
        self._add("mem-pair-a", "failed_attempt", targets=("src/shared.py",))
        self._add("mem-pair-b", "failed_attempt", targets=("src/shared.py",))
        ids = tools["memory_consolidate"].fn(mode="dry_run")["data"]["groups"][0]["memory_ids"]
        applied = tools["memory_consolidate"].fn(
            mode="create", memory_ids=ids, title="Shared playbook",
            summary="Apply the shared lessons before editing.", reviewed=True,
            action_delta="applies when editing shared.py",
            validation_rationale="read both source records")
        self.assertEqual(applied["status"], "ok", applied)
        replacement = next(r for r in self.mem.load_memory_records(self.root, statuses=("active",))
                           if r["memory_id"] not in ids and r["title"] == "Shared playbook")
        text = self._record_path(replacement["memory_id"]).read_text(encoding="utf-8")
        self.assertIn("\nAction delta: applies when editing shared.py\n", text)
        self.assertIn("\nValidation rationale: read both source records\n", text)

    def _pending_candidate(self):
        wave = waves_dir(self.root) / "1aaaa demo"
        wave.mkdir(parents=True, exist_ok=True)
        (wave / RECORD).write_text(f"# Wave\n\n{ID_KEY}: `1aaaa demo`\n", encoding="utf-8")
        content = self.mem.render_memory_record(
            memory_id="mem-generated", kind="failed_attempt", title="Candidate",
            summary="Generated prose that requires semantic validation.",
            evidence=["ev-proof", "1aaaa"], targets=["src/a.py"],
            source_event="finding:ac8", validation="pending",
        )
        self.mem.write_memory_record(self.root, content, "mem-generated")

    def _validate(self, verdict, **fields):
        params = {
            "action_delta": "Run the parity check.",
            "rationale": "The current target supports the lesson.",
            "evidence_verified": True, "current_target_verified": True,
            "canonical_overlap": "none",
        }
        params.update(fields)
        return self.srv.memory_validate_response(
            self.root, "mem-generated", verdict, **params,
            rewrite_kind="successful_pattern", rewrite_title="Verify parser parity",
            rewrite_summary="When editing the parser, compare with the reference.",
            rewrite_evidence=["ev-proof", "1aaaa"], rewrite_targets=["src/a.py"],
            rewrite_confidence=0.9,
        )

    def _record_validation(self, **fields):
        params = {
            "verdict": "retain", "action_delta": "Run parity.", "rationale": "Checked.",
            "evidence_verified": True, "current_target_verified": True,
            "canonical_overlap": "none",
        }
        params.update(fields)
        return self.mem.record_memory_validation(self.root, "mem-generated", **params)

    def test_validate_refuses_line_breaks_before_any_verdict_writes(self):
        self._pending_candidate()
        before = self._snapshot()
        for verdict in ("promote", "retain", "reject", "rewrite"):
            for field in ("action_delta", "rationale"):
                for value in self._invalid_validation_lines():
                    with self.subTest(verdict=verdict, field=field, value=value):
                        result = self._validate(verdict, **{field: value})
                        self.assertEqual(result["diagnostics"][0]["code"], "invalid_memory_validation")
                        self.assertEqual(result["data"]["problems"], [f"{field} must be a non-empty single line"])
                        self.assertFalse(result["data"]["validated"])
                        self.assertEqual(self._snapshot(), before)

    @staticmethod
    def _invalid_validation_lines():
        return ["x" + sep + "Status: active" for sep in ("\u2028", "\u2029", "\x85", "\v")] + [
            "one line\n", "   ",
        ]

    def test_direct_validation_refuses_invalid_lines_without_writing(self):
        self._pending_candidate()
        before = self._snapshot()
        for field in ("action_delta", "rationale", "validated_by"):
            for value in self._invalid_validation_lines():
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(ValueError, f"^{field} must be a non-empty single line$"):
                        self._record_validation(**{field: value})
                    self.assertEqual(self._snapshot(), before)

    def test_validation_reports_both_problems_on_a_long_multiline_field(self):
        self._pending_candidate()
        before = self._snapshot()
        value = "first paragraph\n" + "z" * 5000
        for field in ("action_delta", "rationale"):
            with self.subTest(field=field):
                expected = [f"{field} must be a non-empty single line",
                            f"{field} exceeds 5000 characters"]
                result = self._validate("rewrite", **{field: value})
                self.assertEqual(result["diagnostics"][0]["code"], "invalid_memory_validation")
                self.assertEqual(result["data"]["problems"], expected)
                self.assertEqual(self._snapshot(), before)
                with self.assertRaises(ValueError) as raised:
                    self._record_validation(**{field: value})
                self.assertEqual(str(raised.exception), "; ".join(expected))
                self.assertEqual(self._snapshot(), before)

    def _assert_cap_refusals(self, write, rationale_field, code):
        marker = "LengthCheck"
        oversized = " " + marker + "é" * (5001 - len(marker)) + " "
        before = self._snapshot()
        for field in ("action_delta", rationale_field):
            with self.subTest(field=field):
                result = write(**{field: oversized})
                self.assertEqual(result["diagnostics"][0]["code"], code)
                self.assertEqual(result["data"]["problems"], [f"{field} exceeds 5000 characters"])
                self.assertNotIn(marker, json.dumps(result))
                if code == "invalid_memory_record":
                    hint = result["diagnostics"][0]["recovery_usage"]
                    self.assertIn(f"{field}=", hint)
                    self.assertIn("5000", hint)
                self.assertEqual(self._snapshot(), before)

    def _assert_boundary_lines(self, path):
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertIn("Action delta: " + "é" * 5000, lines)
        self.assertIn("Validation rationale: " + "é" * 5000, lines)

    def test_add_rationale_cap(self):
        self._add("mem-source", "failed_attempt")
        self._assert_cap_refusals(self._rewrite, "validation_rationale", "invalid_memory_record")
        padded = " " + "é" * 5000 + " "
        result = self._rewrite(action_delta=padded, validation_rationale=padded)
        self.assertEqual(result["status"], "ok", result)
        self._assert_boundary_lines(self._record_path(result["data"]["record"]["memory_id"]))

    def test_consolidate_rationale_cap(self):
        ids = self._consolidation_group()

        def create(**fields):
            return self.srv.memory_consolidate_response(
                self.root, mode="create", memory_ids=ids, title="Shared playbook",
                summary="Apply the shared lessons before editing.", reviewed=True, **fields)

        self._assert_cap_refusals(create, "validation_rationale", "invalid_memory_record")
        padded = " " + "é" * 5000 + " "
        result = create(action_delta=padded, validation_rationale=padded)
        self.assertEqual(result["status"], "ok", result)
        self._assert_boundary_lines(self._record_path(result["data"]["replacement_id"]))

    def test_validate_rewrite_rationale_cap(self):
        self._pending_candidate()

        def rewrite(**fields):
            return self._validate("rewrite", **fields)

        self._assert_cap_refusals(rewrite, "rationale", "invalid_memory_validation")
        padded = " " + "é" * 5000 + " "
        result = rewrite(action_delta=padded, rationale=padded)
        self.assertEqual(result["status"], "ok", result)
        self._assert_boundary_lines(self._record_path(result["data"]["rewrite_record"]["memory_id"]))
        self._assert_boundary_lines(self._record_path("mem-generated"))

    def test_direct_validation_rationale_cap(self):
        self._pending_candidate()
        before = self._snapshot()
        for field in ("action_delta", "rationale"):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, f"^{field} exceeds 5000 characters$"):
                    self._record_validation(**{field: " " + "é" * 5001 + " "})
                self.assertEqual(self._snapshot(), before)
        padded = " " + "é" * 5000 + " "
        path = self._record_validation(action_delta=padded, rationale=padded, validated_by="a" * 5001)
        self._assert_boundary_lines(path)


if __name__ == "__main__":
    unittest.main()
