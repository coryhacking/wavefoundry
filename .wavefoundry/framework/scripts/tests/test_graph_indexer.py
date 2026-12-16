from __future__ import annotations

import io
import importlib.util
import json
import os
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import closing, redirect_stdout
from unittest.mock import patch


SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
from framework_files import source_path  # wf_server-aware source locations (wave 1yzd0)
TESTS_ROOT = Path(__file__).resolve().parent
for _p in (str(SCRIPTS_ROOT), str(TESTS_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
GRAPH_INDEXER_PATH = SCRIPTS_ROOT / "graph_indexer.py"


def load_graph_indexer():
    spec = importlib.util.spec_from_file_location("graph_indexer", GRAPH_INDEXER_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["graph_indexer"] = mod
    spec.loader.exec_module(mod)
    return mod


def load_graph_di_signals():
    path = SCRIPTS_ROOT / "graph_di_signals.py"
    spec = importlib.util.spec_from_file_location("graph_di_signals", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["graph_di_signals"] = mod
    spec.loader.exec_module(mod)
    return mod



def open_graph_state(mod, index_dir: Path, **kwargs):
    """Read graph state the way a caller does: on the shared index connection.

    Wave 1xny6 moved graph extraction state into the shared index database, so
    a reader opens ``IndexStateStore`` and hands its connection over. Returns
    ``(state_store, graph_state_store)``; close the state store when done.
    """
    import index_state_store

    defaults = {"layer": "project", "walker_version": "1", "chunker_version": "1"}
    defaults.update(kwargs)
    state = index_state_store.IndexStateStore(index_dir)
    return state, mod.GraphStateStore(state._conn, **defaults)


class PublishedGraphSnapshotTests(unittest.TestCase):
    """Wave 1v08w receipt authority, re-expressed on ROWS (wave 1xny6 L6b).

    The derived ``project-graph.json`` file and its stat binding are retired,
    so ``read_published_graph_snapshot`` reads the payload header, the nodes,
    the edges and the extraction manifest from the published rows in ONE
    read-only snapshot. The fail-closed matrix is what survives: no published
    generation, an unreadable or corrupt store, an unsupported layer and a
    missing source receipt all still return "no exact answer".
    """

    def setUp(self):
        self.mod = load_graph_indexer()
        import index_state_store

        self.iss = index_state_store

    def _fixture(self, *, source_hash: str = "source-hash", publish: bool = True):
        import graph_fixture_support as gfs

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        index_dir = root / ".wavefoundry" / "index"
        index_dir.mkdir(parents=True)
        node = {"id": "src/defs.py::defined", "label": "defined", "kind": "function",
                "source_file": "src/defs.py", "source_location": "1:0", "layer": "project"}
        if publish:
            gfs.publish_graph(root, nodes=[node], edges=[], communities=[])
        store = self.iss.IndexStateStore(index_dir)
        try:
            with store._conn:
                store._conn.execute(
                    "INSERT INTO graph_file_state(path, layer, source_hash, record, extracted_at) "
                    "VALUES (?,?,?,?,?)",
                    ("src/defs.py", "project", source_hash, b"record", 0.0),
                )
        finally:
            store.close()
        return root, index_dir, node

    def test_published_snapshot_returns_payload_and_source_hash_without_state_store(self):
        root, _, node = self._fixture()
        with patch.object(
            self.mod,
            "GraphStateStore",
            side_effect=AssertionError("mutable store must not be constructed"),
        ) as mutable_store:
            result = self.mod.read_published_graph_snapshot(root, "project")
        self.assertIsNotNone(result)
        self.assertEqual(result["source_hash"]["src/defs.py"], "source-hash")
        self.assertEqual(result["builder_version"], self.mod.GRAPH_BUILDER_VERSION)
        self.assertEqual([n["id"] for n in result["payload"]["nodes"]], [node["id"]])
        mutable_store.assert_not_called()

    def test_no_published_generation_reads_as_absent(self):
        root, index_dir, _ = self._fixture(publish=False)
        self.assertIsNone(self.mod.read_published_graph_snapshot(root, "project"))

    def test_unpublished_rows_state_reads_as_absent(self):
        """The rows' own proof: anything but ``published`` is no generation."""
        root, index_dir, _ = self._fixture()
        store = self.iss.IndexStateStore(index_dir)
        try:
            with store._conn:
                store._conn.execute(
                    "UPDATE meta SET value='pending' WHERE key=?",
                    (self.mod.GRAPH_META_PREFIX + "graph_rows_state",),
                )
        finally:
            store.close()
        self.assertIsNone(self.mod.read_published_graph_snapshot(root, "project"))

    def test_unsupported_layer_reads_as_absent(self):
        root, _, _ = self._fixture()
        self.assertIsNone(self.mod.read_published_graph_snapshot(root, "framework"))

    def test_missing_and_corrupt_stores_read_as_absent(self):
        for label in ("missing", "corrupt"):
            with self.subTest(case=label):
                root, index_dir, _ = self._fixture()
                store_path = self.iss.state_store_path(index_dir)
                for suffix in ("-wal", "-shm"):
                    Path(str(store_path) + suffix).unlink(missing_ok=True)
                if label == "missing":
                    store_path.unlink(missing_ok=True)
                else:
                    store_path.write_bytes(b"not sqlite")
                self.assertIsNone(self.mod.read_published_graph_snapshot(root, "project"))

    def test_absent_source_receipt_leaves_the_hash_out_rather_than_inventing_one(self):
        root, index_dir, _ = self._fixture()
        store = self.iss.IndexStateStore(index_dir)
        try:
            with store._conn:
                store._conn.execute("DELETE FROM graph_file_state")
        finally:
            store.close()
        result = self.mod.read_published_graph_snapshot(root, "project")
        self.assertIsNotNone(result)
        self.assertEqual(result["source_hash"], {})


class RemainingCodeProfileDeclarationTests(unittest.TestCase):
    """AC-1 profile census: Bash and Objective-C emit declaration nodes too."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.session = self.mod.GraphIndexSession(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=[],
            current_file_meta={},
            walker_version="test",
            chunker_version="test",
        )

    def _assert_declaration(self, language, path, source, symbol):
        if self.mod._ts_get_parser(language) is None:
            self.skipTest(f"tree-sitter {language} grammar unavailable")
        artifact = self.session._extract_code_artifact(path, source)
        matches = [
            node for node in artifact["nodes"]
            if node.get("label") == symbol
            and node.get("kind") in self.mod.DECLARATION_NODE_KINDS
        ]
        self.assertTrue(matches)

    def test_bash_function_is_declaration_capable(self):
        self._assert_declaration(
            "bash", "scripts/tool.sh", "function run_task() { echo ok; }\n", "run_task"
        )

    def test_objective_c_function_is_declaration_capable(self):
        self._assert_declaration(
            "objc", "src/Widget.m", "void render_widget(void) { }\n", "render_widget"
        )


class DiSignalPrecheckTests(unittest.TestCase):
    """Wave 1p9q8: the DI-collector raw-source pre-check must skip the walk for
    a DI-free file WITHOUT ever dropping a real signal (superset property)."""

    def setUp(self):
        self.di = load_graph_di_signals()

    def test_python_precheck_skips_di_free_source(self):
        import ast
        src = "def run():\n    return 1\n\nclass Foo:\n    def bar(self):\n        return self\n"
        tree = ast.parse(src)
        self.assertEqual(
            self.di.collect_python_di_signals("f.py", tree, {}, {"run", "Foo"}, src),
            [],
        )

    def test_python_precheck_no_false_negative_on_real_depends(self):
        import ast
        src = (
            "from fastapi import Depends\n"
            "def prov():\n    return 1\n"
            "def handler(x=Depends(prov)):\n    return x\n"
        )
        tree = ast.parse(src)
        sigs = self.di.collect_python_di_signals(
            "f.py", tree, {"Depends": "fastapi.Depends"}, {"prov", "handler"}, src
        )
        self.assertEqual(
            [(s["kind"], s["consumer_type"], s["dependency_type"]) for s in sigs],
            [("injects", "handler", "prov")],
        )

    def test_python_trigger_absent_from_di_free_source(self):
        # Pin the superset contract: the trigger token is genuinely absent, so
        # the fast path (not a walk that happens to find nothing) fires.
        self.assertNotIn(self.di._PY_DI_TRIGGER, "def run():\n    return 1\n")

    def test_ts_trigger_tokens_absent_from_di_free_source(self):
        di_free = b"export function add(a: number, b: number) { return a + b; }\n"
        self.assertFalse(any(t in di_free for t in self.di._TS_DI_TRIGGER_TOKENS))

    def test_ts_trigger_tokens_superset_of_collector_idioms(self):
        """Wave 1p9q8 (delivery-council fix round): the prior version of this
        test re-checked `_TS_DI_TRIGGER_TOKENS` against a hand-copied tuple
        that was IDENTICAL to the trigger-token definition itself — a
        tautology that would never catch a future collector idiom added
        without a matching trigger token. This version derives the reference
        set from REAL fixtures that functionally exercise each idiom through
        `collect_ts_di_signals` (proving each is genuine collector-emitting
        behavior, not a hand-typed string), then asserts every fixture's raw
        source is covered by a trigger-token substring — the same
        no-false-negative property the pre-check relies on. A collector idiom
        added without a corresponding trigger token would fail here because
        its fixture's source would not contain any `_TS_DI_TRIGGER_TOKENS`
        entry.
        """
        try:
            import tree_sitter_typescript  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_typescript not available in test env")
        mod = load_graph_indexer()
        fixtures = {
            "Injectable": (
                "import { Injectable } from '@nestjs/common';\n"
                "@Injectable()\nexport class Foo { constructor(private real: Real) {} }\n"
            ),
            "injectable": (
                "import { injectable } from 'inversify';\n"
                "@injectable()\nexport class Foo { constructor(private real: Real) {} }\n"
            ),
            "Inject": (
                "import { Injectable, Inject } from '@nestjs/common';\n"
                "@Injectable()\nexport class Foo { constructor(@Inject('TOKEN') private real: any) {} }\n"
            ),
            "inject": (
                "import { injectable, inject } from 'inversify';\n"
                "@injectable()\nexport class Foo { constructor(@inject('TOKEN') private real: any) {} }\n"
            ),
            "Module": (
                "import { Module } from '@nestjs/common';\n"
                "@Module({ providers: [{ provide: 'IFoo', useClass: Foo }] })\nexport class AppModule {}\n"
            ),
            "bind": (
                "import { Container } from 'inversify';\n"
                "const c = new Container();\nc.bind(IFoo).to(Foo);\n"
            ),
        }
        for idiom, source_text in fixtures.items():
            tree = mod._ts_parse("typescript", source_text)
            self.assertIsNotNone(tree, f"tree-sitter parse unavailable for the {idiom!r} fixture")
            source_bytes = source_text.encode("utf-8")
            signals = self.di.collect_ts_di_signals("f.ts", tree.root_node, source_bytes)
            self.assertTrue(
                signals, f"{idiom!r} fixture must be genuine collector-emitting behavior; got no signals")
            self.assertTrue(
                any(t in source_bytes for t in self.di._TS_DI_TRIGGER_TOKENS),
                f"{idiom!r} fixture's source must be covered by a trigger-token substring (no false negative)",
            )


def _make_repo(root: Path) -> None:
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "workflow-config.json").write_text(
        json.dumps({"lifecycle_id_policy": {"epoch_utc": "2020-02-02T02:02:00Z", "hour_offset": 0}}),
        encoding="utf-8",
    )


class GraphIndexerTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, source: str, doc: str, *, changed: set[str] | None = None):
        src = self.root / "src" / "tools.py"
        doc_path = self.root / "docs" / "guide.md"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(source, encoding="utf-8")
        doc_path.write_text(doc, encoding="utf-8")
        files = [src, doc_path]
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=files,
            current_file_meta={
                "src/tools.py": {"hash": "src-hash"},
                "docs/guide.md": {"hash": "doc-hash"},
            },
            changed=changed or {"src/tools.py", "docs/guide.md"},
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _build_file(self, rel_path: str, source: str):
        file_path = self.root / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(source, encoding="utf-8")
        payload = self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=[file_path],
            current_file_meta={rel_path.replace("\\", "/"): {"hash": "src-hash"}},
            changed={rel_path.replace("\\", "/")},
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )
        return payload

    def test_update_graph_index_writes_code_and_doc_edges(self):
        payload = self._build(
            "import os\n\n\ndef process():\n    return os.path.join('a', 'b')\n",
            "Call `process` from the guide.\n",
        )
        self.assertEqual(payload["layer"], "project")
        # Wave 1xny6 lane L6b: the standalone publication commits ROWS and
        # writes no derived artifact, so the retired folder must not appear.
        self.assertFalse((self.root / ".wavefoundry" / "index" / "graph").exists())
        self.assertIsNotNone(
            self.mod.read_published_graph_snapshot(self.root, "project"))
        self.assertGreaterEqual(payload["counts"]["nodes"], 3)
        relations = {edge["relation"] for edge in payload["edges"]}
        self.assertIn("defines", relations)
        self.assertIn("imports", relations)
        self.assertIn("calls", relations)
        self.assertIn("doc_references_code", relations)
        node_ids = {node["id"] for node in payload["nodes"]}
        self.assertIn("src/tools.py::process", node_ids)

    def test_fresh_graph_state_reextracts_full_corpus_not_only_changed(self):
        self._build(
            "import os\n\n\ndef process():\n    return os.path.join('a', 'b')\n",
            "Call `process` from the guide.\n",
        )
        state_path = self.root / ".wavefoundry" / "index" / "graph" / "project-graph-state.json"
        # The retired folder no longer exists after a build (lane L6b), so the
        # legacy-state fixture creates the directory it seeds into.
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(
            json.dumps(
                {
                    "schema_version": self.mod.GRAPH_SCHEMA_VERSION,
                    "builder_version": self.mod.GRAPH_BUILDER_VERSION,
                    "layer": "project",
                    "walker_version": "1",
                    "chunker_version": "1",
                    "files": {},
                }
            ),
            encoding="utf-8",
        )
        src = self.root / "src" / "tools.py"
        doc_path = self.root / "docs" / "guide.md"
        payload = self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=[src, doc_path],
            current_file_meta={
                "src/tools.py": {"hash": "src-hash"},
                "docs/guide.md": {"hash": "doc-hash"},
            },
            changed={"docs/guide.md"},
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )
        node_ids = {node["id"] for node in payload["nodes"]}
        self.assertIn("src/tools.py::process", node_ids)

    def test_update_graph_index_drops_doc_reference_when_symbol_is_removed(self):
        self._build(
            "import os\n\n\ndef process():\n    return os.path.join('a', 'b')\n",
            "Call `process` from the guide.\n",
        )
        payload = self._build(
            "import os\n\n\ndef handler():\n    return os.path.join('a', 'b')\n",
            "Call `process` from the guide.\n",
            changed={"src/tools.py"},
        )
        relations = {edge["relation"] for edge in payload["edges"]}
        self.assertNotIn("doc_references_code", relations)
        node_ids = {node["id"] for node in payload["nodes"]}
        self.assertNotIn("src/tools.py::process", node_ids)
        self.assertIn("src/tools.py::handler", node_ids)

    def test_update_graph_index_logs_graph_phase_boundaries(self):
        src = self.root / "src" / "tools.py"
        doc_path = self.root / "docs" / "guide.md"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text("def process():\n    return 1\n", encoding="utf-8")
        doc_path.write_text("Call `process` from the guide.\n", encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.mod.update_graph_index(
                root=self.root,
                index_dir=self.root / ".wavefoundry" / "index",
                layer="project",
                files=[src, doc_path],
                current_file_meta={
                    "src/tools.py": {"hash": "src-hash"},
                    "docs/guide.md": {"hash": "doc-hash"},
                },
                changed={"src/tools.py", "docs/guide.md"},
                removed=set(),
                walker_version="1",
                chunker_version="1",
                verbose=True,
            )
        output = buf.getvalue()
        self.assertIn("graph extraction inputs for project layer", output)
        self.assertIn("graph extraction wrote project graph", output)

    def test_tree_sitter_code_languages_extract_symbols(self):
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("java") is None:
            self.skipTest("tree-sitter java grammar unavailable")
        payload = self._build_file(
            "src/Example.java",
            """
            import java.util.List;

            public class Example {
                public void run() {
                    helper();
                }

                private void helper() {}
            }
            """.strip(),
        )
        node_ids = {node["id"] for node in payload["nodes"]}
        relations = {edge["relation"] for edge in payload["edges"]}
        # Wave 13190: Java class with basename match (Example.java + class Example)
        # merges into the file node — `src/Example.java::Example` is no longer
        # registered; the file node takes on the class identity.
        self.assertIn("src/Example.java", node_ids)
        self.assertNotIn("src/Example.java::Example", node_ids)
        file_node = next(n for n in payload["nodes"] if n["id"] == "src/Example.java")
        self.assertEqual(file_node["label"], "Example")
        self.assertEqual(file_node["kind"], "class")
        self.assertTrue(file_node.get("collapsed_pair"))
        # Methods remain as separate nodes under the merged class.
        self.assertIn("src/Example.java::Example.run", node_ids)
        self.assertIn("src/Example.java::Example.helper", node_ids)
        node_kinds = {node["id"]: node["kind"] for node in payload["nodes"]}
        self.assertEqual(node_kinds["src/Example.java::Example.run"], "function")
        self.assertEqual(node_kinds["src/Example.java::Example.helper"], "function")
        self.assertNotIn("method", {node["kind"] for node in payload["nodes"]})
        self.assertIn("defines", relations)
        self.assertIn("calls", relations)
        self.assertIn("imports", relations)

    def test_ts_type_members_and_aliases_are_not_function(self):
        # Wave 1p61v Issue 1: a pure-type TS file must produce ZERO kind="function"
        # nodes — data members are `property`, type aliases are `type`, and only a
        # method signature stays callable.
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("typescript") is None:
            self.skipTest("tree-sitter typescript grammar unavailable")
        payload = self._build_file(
            "report.types.ts",
            "export interface Report {\n"
            "  run_key: string;\n"
            "  updated_at: string;\n"
            "  describe(): string;\n"
            "}\n"
            "export type AppSource = {\n"
            "  appKey: string;\n"
            "};\n"
            "export type Status = 'a' | 'b';\n",
        )
        kinds = {n["id"]: n["kind"] for n in payload["nodes"] if "::" in n["id"]}
        # Data members → property (NOT function).
        self.assertEqual(kinds.get("report.types.ts::Report.run_key"), "property")
        self.assertEqual(kinds.get("report.types.ts::Report.updated_at"), "property")
        self.assertEqual(kinds.get("report.types.ts::appKey"), "property")
        # Type aliases → type (NOT function).
        self.assertEqual(kinds.get("report.types.ts::AppSource"), "type")
        self.assertEqual(kinds.get("report.types.ts::Status"), "type")
        # The interface itself stays class; its method signature stays callable.
        self.assertEqual(kinds.get("report.types.ts::Report"), "class")
        self.assertEqual(kinds.get("report.types.ts::Report.describe"), "function")
        # The core invariant: no data field / type alias leaked as `function`.
        self.assertNotIn(
            "function",
            {kinds[k] for k in kinds if k.rsplit(".", 1)[-1] not in ("describe",)},
        )

    def test_ts_real_callables_still_emitted(self):
        # Wave 1p61v faithfulness (AC-2): the fix must not drop real callables.
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("typescript") is None:
            self.skipTest("tree-sitter typescript grammar unavailable")
        payload = self._build_file(
            "app.ts",
            "export const makeLogger = (name: string) => name;\n"
            "export function helper(x: number): number {\n"
            "  return x + 1;\n"
            "}\n"
            "const computeTotal = () => 1;\n",
        )
        kinds = {n["id"]: n["kind"] for n in payload["nodes"] if "::" in n["id"]}
        self.assertEqual(kinds.get("app.ts::makeLogger"), "function")
        self.assertEqual(kinds.get("app.ts::helper"), "function")
        # Arrow-const callable still emitted (the v21/v22 arrow-const path).
        self.assertEqual(kinds.get("app.ts::computeTotal"), "function")

    def test_ts_anonymous_function_keyword_not_registered(self):
        # Wave 1p61v Issue 2: a parser-artifact name (`function`, `/`) is never
        # registered as a symbol. The guard is construct-agnostic.
        self.assertFalse(self.mod._ts_is_emittable_symbol_name("function", "code"))
        self.assertFalse(self.mod._ts_is_emittable_symbol_name("/", "code"))
        self.assertFalse(self.mod._ts_is_emittable_symbol_name("/users", "code"))
        self.assertFalse(self.mod._ts_is_emittable_symbol_name("", "code"))
        # Real identifiers (incl. contextual keywords) are kept — no callable dropped.
        for ok in ("myFn", "fn", "func", "type", "async", "await", "Type.Method"):
            self.assertTrue(self.mod._ts_is_emittable_symbol_name(ok, "code"), ok)
        # Markup names legitimately contain non-identifier characters.
        self.assertTrue(self.mod._ts_is_emittable_symbol_name("my-element", "markup"))
        # Integration: no graph node is literally named `function`.
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("javascript") is not None:
            payload = self._build_file(
                "anon.js",
                "export default function () { return 1; }\n"
                "[1, 2].map(function (x) { return x + 1; });\n",
            )
            labels = {n.get("label") for n in payload["nodes"]}
            self.assertNotIn("function", labels)

    def test_tree_sitter_markup_and_sql_extract_symbols(self):
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("html") is None:
            self.skipTest("tree-sitter html grammar unavailable")
        html_payload = self._build_file(
            "web/index.html",
            """
            <html>
              <head>
                <script src="app.js"></script>
                <link rel="stylesheet" href="styles.css">
              </head>
              <body>
                <a id="home" href="/home">Home</a>
              </body>
            </html>
            """.strip(),
        )
        html_node_ids = {node["id"] for node in html_payload["nodes"]}
        self.assertTrue(any("home" in node_id for node_id in html_node_ids))
        self.assertIn("imports", {edge["relation"] for edge in html_payload["edges"]})

        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("sql") is None:
            self.skipTest("tree-sitter sql grammar unavailable")
        sql_payload = self._build_file(
            "db/schema.sql",
            """
            CREATE TABLE users (
                id INT PRIMARY KEY
            );

            SELECT * FROM users;
            """.strip(),
        )
        sql_node_ids = {node["id"] for node in sql_payload["nodes"]}
        self.assertTrue(any("users" in node_id for node_id in sql_node_ids))
        self.assertIn("defines", {edge["relation"] for edge in sql_payload["edges"]})

    # ------------------------------------------------------------------
    # Wave 1p9qi (1p9qc): SQL keyword/column-token noise suppression.
    # These exact-edge-set expectations are the CLEAN baseline the rest of
    # the SQL wave (1p9qd structured extraction, 1p9qe recovery, 1p9qf/1p9qg
    # binds) builds on — they deliberately encode NO keyword or column noise.
    # ------------------------------------------------------------------

    def _build_files(self, files: dict[str, str]):
        paths = []
        meta = {}
        for rel_path, source in files.items():
            file_path = self.root / rel_path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(source, encoding="utf-8")
            paths.append(file_path)
            meta[rel_path.replace("\\", "/")] = {"hash": f"hash-{rel_path}"}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _require_sql_parser(self):
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("sql") is None:
            self.skipTest("tree-sitter sql grammar unavailable")

    def test_sql_deep_expression_references_and_parallel_graph(self):
        self._require_sql_parser()
        limit = sys.getrecursionlimit()
        files = {}
        expected_edges = set()

        def add_case(path, sql, expected):
            files[path] = sql
            unit = self.mod.sql_statement_references(sql)
            self.assertEqual(unit["error_regions"], 0, path)
            # Statement references preserve repeated occurrences in source order.
            self.assertEqual([
                (r["owner"], r["name"], r["direction"], r["clause"])
                for r in unit["references"]
            ], expected, path)
            for owner, name, direction, clause in expected:
                source = f"{path}::{owner}" if owner else path
                expected_edges.add((source, f"external::{name}", direction + "s", clause))

        for count in (8, 1200):
            predicate = " AND ".join(["id=1"] * count)
            add_case(f"terms{count}.sql", f"SELECT id FROM items WHERE {predicate};",
                     [(None, "items", "read", "from")])

        # Alternate IN and EXISTS. The innermost read must survive descent,
        # and the graph must collapse repeated reads without losing the owner.
        pair = "SELECT id FROM odd_rows WHERE EXISTS (SELECT id FROM even_rows WHERE id IN ("
        add_case(
            "nested.sql",
            "CREATE VIEW summary_v AS SELECT id FROM roots WHERE id IN ("
            + pair * 250 + "SELECT id FROM leaf" + "))" * 250 + ");",
            [("summary_v", name, "read", "from")
             for name in ["roots"] + ["odd_rows", "even_rows"] * 250 + ["leaf"]],
        )
        add_case(
            "cte.sql",
            "WITH recent AS (SELECT * FROM orders) SELECT * FROM recent "
            "JOIN users u ON u.id = recent.uid;",
            [(None, "orders", "read", "from"), (None, "users", "read", "join")],
        )
        add_case(
            "routine.sql",
            "CREATE FUNCTION refresh_stats() RETURNS void AS $$ BEGIN "
            "INSERT INTO audit_log SELECT id FROM items; END; $$ LANGUAGE plpgsql;",
            [("refresh_stats", "audit_log", "write", "insert_into"),
             ("refresh_stats", "items", "read", "from")],
        )
        add_case("rows.sql", "INSERT INTO audit_log VALUES " + ",".join(["(1)"] * 1200) + ";",
                 [(None, "audit_log", "write", "insert_into")])
        tables = ["items", "others"] * 600
        add_case("union.sql", " UNION ALL ".join(f"SELECT id FROM {t}" for t in tables) + ";",
                 [(None, t, "read", "from") for t in tables])

        with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 1):
            serial = self._build_files(files)
        self.assertEqual(sys.getrecursionlimit(), limit)
        self.assertCountEqual([
            (e["source"], e["target"], e["relation"], e.get("evidence"))
            for e in serial["edges"] if e["relation"] != "defines"
        ], expected_edges)

        for backend in ("threads", "processes"):
            with self.subTest(backend=backend):
                if backend == "processes" and self.mod.subprocess_util.windowless_mp_context("spawn") is None:
                    self.skipTest("windowless spawn unavailable")
                with (
                    patch.object(self.mod, "_PARALLEL_EXTRACTION_THRESHOLD", 2),
                    patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 2),
                    patch.object(self.mod, "_PARALLEL_EXTRACTION_BACKEND", backend),
                    patch.object(self.mod, "_record_files_with_progress",
                                 wraps=self.mod._record_files_with_progress) as sequential,
                ):
                    parallel = self._build_files(files)
                # A worker failure followed by successful serial retry is not parity.
                self.assertFalse(any(c.args[1] for c in sequential.call_args_list))
                for key in ("nodes", "edges", "counts"):
                    self.assertEqual(parallel[key], serial[key], key)
                self.assertEqual(sys.getrecursionlimit(), limit)

    def test_sql_keyword_and_column_noise_suppressed_exact_edge_set(self):
        """1p9qc AC-1 + AC-2 baseline, restated on 1p9qd's clause-aware model.

        Both flip directions: every genuine table reference is PRESENT — now
        as direction-aware `reads`/`writes` edges (cross-file `users`/`orders`
        binds still land at RECEIVER_RESOLVED) — and every keyword/column
        token is ABSENT. 1p9qd upgrades over the 1p9qc baseline pinned here:
        the schema-qualified reference is a single consolidated
        `external::analytics.events` read (no `analytics`+`events` field-name
        split), SQL emits no `imports`/`calls` edges at all, and write
        statements (INSERT/UPDATE/DELETE) carry the `writes` relation.
        """
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/schema.sql": (
                    "CREATE TABLE users (\n"
                    "    id INT PRIMARY KEY,\n"
                    "    active INT\n"
                    ");\n"
                    "\n"
                    "CREATE TABLE orders (\n"
                    "    id INT PRIMARY KEY,\n"
                    "    user_id INT\n"
                    ");\n"
                ),
                "db/queries.sql": (
                    "SELECT * FROM users JOIN orders ON users.id = orders.user_id"
                    " WHERE users.active = 1;\n"
                    "\n"
                    "INSERT INTO audit_log (event) VALUES ('login');\n"
                    "\n"
                    "UPDATE users SET active = 0 WHERE users.id = 5;\n"
                    "\n"
                    "DELETE FROM orders WHERE orders.user_id = 5;\n"
                    "\n"
                    "SELECT * FROM analytics.events;\n"
                ),
            }
        )
        edges = {
            (edge["relation"], edge["source"], edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
        }
        expected = {
            ("defines", "db/schema.sql", "db/schema.sql::users", "EXTRACTED"),
            ("defines", "db/schema.sql", "db/schema.sql::orders", "EXTRACTED"),
            ("reads", "db/queries.sql", "db/schema.sql::users", "RECEIVER_RESOLVED"),
            ("reads", "db/queries.sql", "db/schema.sql::orders", "RECEIVER_RESOLVED"),
            ("reads", "db/queries.sql", "external::analytics.events", "EXTRACTED"),
            ("writes", "db/queries.sql", "external::audit_log", "EXTRACTED"),
            ("writes", "db/queries.sql", "db/schema.sql::users", "RECEIVER_RESOLVED"),
            ("writes", "db/queries.sql", "db/schema.sql::orders", "RECEIVER_RESOLVED"),
        }
        self.assertEqual(edges, expected)
        # Explicit absence sweeps (readable failures + fixture-drift guards).
        target_labels = {edge["target"].split("::")[-1] for edge in payload["edges"]}
        stoplisted = {
            label for label in target_labels
            if label.casefold() in self.mod._SQL_RELATION_KEYWORD_STOPLIST
        }
        self.assertEqual(stoplisted, set(), "SQL keyword tokens leaked into edge targets")
        column_tokens = {"users.id", "orders.user_id", "users.active", "active", "event", "user_id", "id"}
        self.assertEqual(target_labels & column_tokens, set(), "column tokens leaked into edge targets")
        # 1p9qc finding (a) flip: string-literal contents (`'login'`) never
        # become reference candidates in the clause-aware model.
        self.assertNotIn("login", target_labels)

    def test_sql_create_table_does_not_import_its_own_name(self):
        """1p9qc origin: CREATE TABLE's own name node re-emitted as a
        self-referential import. Under 1p9qd's clause-aware extraction SQL
        emits no `imports` edges at all, and a definition's own name (incl.
        a self-FK) never becomes a reads/writes self-loop."""
        self._require_sql_parser()
        payload = self._build_file(
            "db/schema.sql",
            "CREATE TABLE users (\n"
            "    id INT PRIMARY KEY,\n"
            "    manager_id INT REFERENCES users(id)\n"
            ");\n",
        )
        import_edges = [edge for edge in payload["edges"] if edge["relation"] == "imports"]
        self.assertEqual(import_edges, [])
        self_loops = [e for e in payload["edges"] if e["source"] == e["target"]]
        self.assertEqual(self_loops, [], "self-FK must not emit a self-loop edge")
        # The definition itself is untouched.
        self.assertIn(
            ("defines", "db/schema.sql", "db/schema.sql::users"),
            {(e["relation"], e["source"], e["target"]) for e in payload["edges"]},
        )

    def test_sql_stoplist_never_touches_non_sql_candidates(self):
        """AC-3 flip direction: identifiers named like SQL keywords remain
        first-class call candidates in host languages (the filter is SQL-gated).
        The Kotlin/C#/Go/TS import-candidate baselines pinned in
        SharedImportCandidateBaselineTests cover the import relation."""
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("javascript") is None:
            self.skipTest("tree-sitter javascript grammar unavailable")
        payload = self._build_file(
            "src/app.js",
            "function select() { return 1; }\n"
            "function update() { return 2; }\n"
            "select();\n"
            "update();\n"
            "from();\n",
        )
        call_targets = {
            (edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
            if edge["relation"] == "calls"
        }
        self.assertIn(("src/app.js::select", "RECEIVER_RESOLVED"), call_targets)
        self.assertIn(("src/app.js::update", "RECEIVER_RESOLVED"), call_targets)
        self.assertIn(("external::from", "EXTRACTED"), call_targets)

    # ------------------------------------------------------------------
    # Wave 1p9qi (1p9qd): clause-aware SQL statement extraction.
    # Exact-edge-set tests over the real grammar for every statement family;
    # the statement-analysis unit contract (AC-5) is what 1p9qe/1p9qf consume.
    # ------------------------------------------------------------------

    def _load_graph_query(self):
        path = SCRIPTS_ROOT / "graph_query.py"
        spec = importlib.util.spec_from_file_location("graph_query_under_test", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["graph_query_under_test"] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_sql_merge_statement_directions_exact_edge_set(self):
        """AC-1 (MERGE family): INTO target is a write, USING source is a read;
        aliases (`u`, `e`) and WHEN-clause field qualifiers never mint nodes."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY, active INT);\n",
                "db/merge.sql": (
                    "MERGE INTO users u USING analytics.events e ON u.id = e.user_id"
                    " WHEN MATCHED THEN UPDATE SET u.active = 1;\n"
                ),
            }
        )
        edges = {
            (edge["relation"], edge["source"], edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
        }
        expected = {
            ("defines", "db/schema.sql", "db/schema.sql::users", "EXTRACTED"),
            ("writes", "db/merge.sql", "db/schema.sql::users", "RECEIVER_RESOLVED"),
            ("reads", "db/merge.sql", "external::analytics.events", "EXTRACTED"),
        }
        self.assertEqual(edges, expected)
        node_ids = {n["id"] for n in payload["nodes"]}
        self.assertNotIn("db/merge.sql::u", node_ids, "MERGE alias must not register a symbol")

    def test_sql_qualified_name_resolution_three_tiers(self):
        """AC-2: schema-qualified references resolve to the schema-qualified
        object when defined; unqualified references fall back to a UNIQUE
        bare-name match; ambiguity (two `users` tables in different schemas)
        refuses and stays external."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/analytics.sql": "CREATE TABLE analytics.users (id INT);\n",
                "db/sales.sql": (
                    "CREATE TABLE sales.users (id INT);\n"
                    "CREATE TABLE sales.orders (id INT);\n"
                ),
                "db/queries.sql": (
                    "SELECT * FROM analytics.users;\n"   # qualified -> exact object
                    "SELECT * FROM users;\n"             # unqualified + ambiguous -> refuse
                    "SELECT * FROM orders;\n"            # unqualified + unique -> bind
                ),
            }
        )
        edges = {
            (edge["relation"], edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
            if edge["source"] == "db/queries.sql"
        }
        self.assertEqual(edges, {
            ("reads", "db/analytics.sql::analytics.users", "RECEIVER_RESOLVED"),
            ("reads", "external::users", "EXTRACTED"),
            ("reads", "db/sales.sql::sales.orders", "RECEIVER_RESOLVED"),
        })

    def test_sql_view_lineage_chain_traversable_and_impact(self):
        """AC-3: CREATE VIEW chains emit traversable `reads` lineage edges and
        `code_impact` on a base table includes the dependent views (the
        data-layer default-traversal exception in graph_query)."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY, active INT);\n",
                "db/views.sql": (
                    "CREATE VIEW active_users AS SELECT id FROM users WHERE active = 1;\n"
                    "CREATE VIEW recent_active AS SELECT id FROM active_users;\n"
                ),
            }
        )
        edges = {
            (edge["relation"], edge["source"], edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
            if edge["relation"] in ("reads", "writes")
        }
        self.assertEqual(edges, {
            ("reads", "db/views.sql::active_users", "db/schema.sql::users", "RECEIVER_RESOLVED"),
            ("reads", "db/views.sql::recent_active", "db/views.sql::active_users", "RECEIVER_RESOLVED"),
        })
        gq = self._load_graph_query()
        idx = gq.GraphQueryIndex(payload)
        impact = idx.graph_impact("users")
        self.assertTrue(impact["resolved"])
        affected = {row["node_id"] for row in impact["affected"]} if impact["affected"] and isinstance(impact["affected"][0], dict) else set(impact["affected"])
        affected_ids = {str(a.get("node_id") if isinstance(a, dict) else a) for a in impact["affected"]}
        self.assertIn("db/views.sql::active_users", affected_ids)
        self.assertIn("db/views.sql::recent_active", affected_ids, "lineage must be transitive")
        # Explicit relations opt OUT of the data-layer exception.
        impact_calls_only = idx.graph_impact("users", relations=("calls",))
        calls_ids = {str(a.get("node_id") if isinstance(a, dict) else a) for a in impact_calls_only["affected"]}
        self.assertEqual(calls_ids & {"db/views.sql::active_users", "db/views.sql::recent_active"}, set())

    def test_sql_kind_property_and_report_labels(self):
        """AC-4: tables and views are distinguishable (`sql_kind` node
        property; both keep kind "class" so existing consumers ingest without
        error) and `wf_graph_report`'s ranked rows surface `sql_kind`."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY);\n",
                "db/views.sql": "CREATE VIEW v_users AS SELECT id FROM users;\n",
                "db/q1.sql": "SELECT * FROM users;\n",
                "db/q2.sql": "SELECT * FROM users JOIN v_users ON 1 = 1;\n",
            }
        )
        by_id = {n["id"]: n for n in payload["nodes"]}
        self.assertEqual(by_id["db/schema.sql::users"]["kind"], "class")
        self.assertEqual(by_id["db/schema.sql::users"]["sql_kind"], "table")
        self.assertEqual(by_id["db/views.sql::v_users"]["kind"], "class")
        self.assertEqual(by_id["db/views.sql::v_users"]["sql_kind"], "view")
        gq = self._load_graph_query()
        idx = gq.GraphQueryIndex(payload)
        report = idx.report()
        fan_in = {row["node_id"]: row for row in report["fan_in"]}
        self.assertIn("db/schema.sql::users", fan_in, "table references count toward fan_in")
        self.assertEqual(fan_in["db/schema.sql::users"]["sql_kind"], "table")
        self.assertEqual(fan_in["db/schema.sql::users"]["kind"], "class")
        # Neighbor traversal ingests the new edges without error; `writes` is
        # not opt-in, `reads` inherits the 1p4ls opt-in policy.
        neighbors = idx.one_hop_neighbors(["db/schema.sql::users"], relations=["reads", "writes"])
        self.assertTrue(any(n["id"] == "db/q1.sql" for n in neighbors["nodes"]))

    def test_sql_statement_unit_parity_with_file_path(self):
        """AC-5: the standalone statement-analysis unit returns the same
        reference list the file extraction path derives its edges from — the
        frozen 1p9qe/1p9qf contract (name, direction; exclusions applied)."""
        self._require_sql_parser()
        sql_text = (
            "CREATE TABLE users (id INT PRIMARY KEY, org_id INT REFERENCES orgs(id));\n"
            "CREATE VIEW v1 AS SELECT id FROM users;\n"
            "WITH recent AS (SELECT * FROM orders) SELECT * FROM recent JOIN users u ON u.id = recent.uid;\n"
            "INSERT INTO audit_log (event) SELECT id FROM users;\n"
            "UPDATE users SET active = 0;\n"
            "DELETE FROM orders;\n"
            "CREATE TEMPORARY TABLE staging_x (id INT);\n"
            "SELECT * FROM staging_x;\n"
        )
        unit = self.mod.sql_statement_references(sql_text)
        self.assertIsNotNone(unit)
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["temporary"]) for d in unit["definitions"]],
            [("users", "table", False), ("v1", "view", False)],
        )
        unit_refs = {(r["owner"], r["name"], r["direction"]) for r in unit["references"]}
        self.assertEqual(unit_refs, {
            ("users", "orgs", "read"),        # FK REFERENCES
            ("v1", "users", "read"),          # view lineage
            (None, "orders", "read"),         # CTE body
            (None, "users", "read"),          # outer JOIN (CTE name `recent` excluded)
            (None, "audit_log", "write"),     # INSERT INTO
            (None, "orders", "write"),        # DELETE FROM
            (None, "users", "write"),         # UPDATE
        })
        # Parity: the file path emits exactly one edge per (source, name,
        # direction) — same reference list, mapped through registration.
        payload = self._build_file("db/all.sql", sql_text)
        file_edges = {
            (edge["source"], edge["target"].split("::")[-1], edge["relation"])
            for edge in payload["edges"]
            if edge["relation"] in ("reads", "writes")
        }
        expected_edges = set()
        owner_to_source = {"users": "db/all.sql::users", "v1": "db/all.sql::v1", None: "db/all.sql"}
        for owner, name, direction in unit_refs:
            relation = "writes" if direction == "write" else "reads"
            expected_edges.add((owner_to_source[owner], name, relation))
        self.assertEqual(file_edges, expected_edges)

    def test_sql_scalar_invocation_names_never_become_references(self):
        """Wave 1p9qi integration: a scalar function invocation's name
        (`invocation > object_reference` — `NOW()`, `UPPER(x)`, `IFNULL(a,b)`)
        is a routine name, never a table reference; the generic walk minted
        `reads external::NOW`-style noise (1p9qe Progress Log finding,
        pre-existing from the 1p9qd walk; 4.4% of unit references on the
        Fineract census corpus). Argument subtrees are still walked, so a
        genuine table read inside a function-argument subquery is preserved.
        Flip-verified: pre-fix the unit returned `NOW`/`UPPER` read refs."""
        self._require_sql_parser()
        cases = {
            # (sql, expected {(name, direction)})
            "SELECT * FROM users WHERE created < NOW();": {("users", "read")},
            "SELECT COALESCE(name, 'x'), UPPER(email) FROM users;": {("users", "read")},
            "UPDATE users SET updated_at = NOW() WHERE id = 1;": {("users", "write")},
            "SELECT * FROM users WHERE id IN (SELECT user_id FROM bans WHERE ends > NOW());": {
                ("users", "read"), ("bans", "read"),
            },
            # Genuine table read inside a scalar invocation's argument
            # subquery is PRESERVED (only the function NAME is skipped).
            "SELECT COALESCE((SELECT name FROM orgs WHERE id = 1), 'x') FROM users;": {
                ("orgs", "read"), ("users", "read"),
            },
            # Nested invocations: neither name leaks, argument subquery reads survive.
            "SELECT IFNULL(UPPER((SELECT code FROM refs_tbl LIMIT 1)), 'x') FROM users;": {
                ("refs_tbl", "read"), ("users", "read"),
            },
            # Relation-position invocation (table-valued function): unchanged
            # behavior — a routine call emits no table reference (recorded
            # routine-invocation stance; a `call` clause is future work).
            "SELECT * FROM generate_series(1, 10) g;": set(),
            "SELECT * FROM users u JOIN generate_series(1, 5) s ON u.id = s.n;": {
                ("users", "read"),
            },
        }
        for sql, expected in cases.items():
            unit = self.mod.sql_statement_references(sql)
            self.assertIsNotNone(unit, sql)
            got = {(r["name"], r["direction"]) for r in unit["references"]}
            self.assertEqual(got, expected, sql)

    def test_sql_routine_return_type_never_becomes_a_reference(self):
        """1p9qi review fix (adversarial finding 3): `CREATE FUNCTION f()
        RETURNS <type> AS ...` parses the return type as a SECOND top-level
        `object_reference` sibling of the routine name (`handle_create_
        routine` previously treated the routine name as the only exclusion,
        so the return type fell to the generic walk and minted a
        `reads external::void`-style reference — same class as the landed
        NOW()/invocation-name fix above, but for a routine's declared return
        type rather than a call expression). A named dollar-tag body
        (`$tag$...$tag$`, distinct from the bare-`$$` case already covered
        by the dialect-forms test) is the reproducing shape: the return type
        must never appear as a reference regardless of body form."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references(
            "CREATE FUNCTION f() RETURNS void AS $tag$\n"
            "  SELECT 1;\n"
            "$tag$ LANGUAGE plpgsql;\n"
        )
        ref_names = {r["name"] for r in unit["references"]}
        self.assertNotIn("void", ref_names)
        self.assertEqual(
            [(d["name"], d["sql_kind"]) for d in unit["definitions"]],
            [("f", "function")],
        )
        # A non-void return type on the trusted bare-`$$` path (already
        # covered indirectly by the dialect-forms test) must also stay clean.
        unit2 = self.mod.sql_statement_references(
            "CREATE FUNCTION count_users() RETURNS integer AS $$\n"
            "BEGIN\n  RETURN (SELECT count(*) FROM users);\nEND;\n$$ LANGUAGE plpgsql;\n"
        )
        ref_names2 = {r["name"] for r in unit2["references"]}
        self.assertNotIn("integer", ref_names2)
        self.assertEqual(ref_names2, {"users"})

    def test_sql_in_body_routine_statements_get_correct_direction(self):
        """1p9qi faithfulness fix: a natively-parsed PL/pgSQL routine body (the
        TRUSTED `$$` path — ``error_regions: 0``, NOT the recovery tier) routes
        each nested `statement` node through analyze_statement instead of
        flattening the whole body through the generic read walk, which
        hard-codes ``direction="read"`` at every object_reference. Before the
        fix this was a systematic in-body write-direction loss: in-body
        INSERT/UPDATE/DELETE were writes emitted as READS (direction inverted →
        wrong writes/writers bucket), a nested CREATE TABLE minted a phantom
        read, and a bare CREATE TEMP TABLE minted a phantom read that bypassed
        the AC-6 temp exclusion. This test pins the flipped, exact reference
        set over the real grammar; a genuine subquery read inside an
        unparseable `IF (...)` (which lands in a nested ERROR region, no
        enclosing `statement`) must still be preserved, and in-body creates
        must never mint module-scope definitions (the recovery tier's stance
        for recovered bodies, now matched on the native path)."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references(
            "CREATE FUNCTION refresh_stats() RETURNS void AS $$\n"
            "BEGIN\n"
            "  CREATE TABLE ghost_in_body (id int);\n"           # nested create: no read, no def
            "  CREATE TEMP TABLE staging (id int);\n"            # in-body temp: AC-6 exclusion, no read
            "  INSERT INTO real_audit (id) VALUES (1);\n"        # write (was read)
            "  INSERT INTO staging SELECT id FROM real_src;\n"   # staging write EXCLUDED (temp); real_src read
            "  SELECT * FROM users WHERE created < NOW();\n"     # read (NOW() invocation-name skipped)
            "  UPDATE accounts SET x = 1;\n"                     # write (was read)
            "  DELETE FROM sessions;\n"                          # write (was read)
            "  IF (SELECT count(*) FROM cond_tbl) > 0 THEN\n"    # genuine subquery read in ERROR region
            "    UPDATE more SET y = 2;\n"                       # write
            "  END IF;\n"
            "END;\n"
            "$$ LANGUAGE plpgsql;\n"
        )
        self.assertIsNotNone(unit)
        # Trusted native parse: no ERROR-region recovery for the routine itself.
        self.assertEqual(unit["error_regions"], 0)
        # Only the routine is a definition — in-body CREATE TABLE / CREATE TEMP
        # TABLE never mint module-scope definitions.
        self.assertEqual(
            [(d["name"], d["sql_kind"]) for d in unit["definitions"]],
            [("refresh_stats", "function")],
        )
        # Exact reference set: each in-body statement's clause-derived direction
        # owned by the routine. `staging` (temp) and `ghost_in_body`
        # (nested-create name) never appear; NOW/count invocation names never
        # appear.
        got = {(r["owner"], r["name"], r["direction"]) for r in unit["references"]}
        self.assertEqual(got, {
            ("refresh_stats", "real_audit", "write"),   # INSERT INTO -> write (direction corrected)
            ("refresh_stats", "real_src", "read"),      # INSERT ... SELECT source -> read
            ("refresh_stats", "users", "read"),         # SELECT ... FROM -> read
            ("refresh_stats", "accounts", "write"),     # UPDATE -> write (direction corrected)
            ("refresh_stats", "sessions", "write"),     # DELETE FROM -> write (direction corrected)
            ("refresh_stats", "cond_tbl", "read"),      # subquery read inside unparseable IF (ERROR region)
            ("refresh_stats", "more", "write"),         # UPDATE inside IF -> write
        })
        # Belt-and-braces: the in-body temp object and the nested-create name
        # are NOWHERE in the reference list (no phantom read of either).
        ref_names = {r["name"] for r in unit["references"]}
        self.assertNotIn("staging", ref_names)
        self.assertNotIn("ghost_in_body", ref_names)
        # Every in-body reference retains the trusted (unmarked) extraction —
        # the native path is not the recovery tier.
        self.assertTrue(all(r.get("extraction") is None for r in unit["references"]))

    def test_sql_query_local_names_never_mint_nodes(self):
        """AC-6: CTE names, table aliases, derived-table (subquery) aliases,
        and temp-table/table-variable forms (`#t`, `##t`, `@t`, TEMPORARY/TEMP
        TABLE) mint neither external nodes nor definitions. Adversarial
        fixture; exact edge set."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/schema.sql": (
                    "CREATE TABLE users (id INT PRIMARY KEY);\n"
                    "CREATE TABLE orders (id INT, user_id INT);\n"
                ),
                "db/adversarial.sql": (
                    "WITH recent AS (SELECT * FROM orders WHERE user_id > 5)\n"
                    "SELECT * FROM recent JOIN users ON users.id = recent.user_id;\n"
                    "SELECT x.id FROM (SELECT id FROM users) x;\n"
                    "SELECT u.id FROM users u;\n"
                    "CREATE TABLE #tmpstage (id INT);\n"
                    "SELECT * FROM #tmpstage;\n"
                    "INSERT INTO ##globalstage (id) VALUES (1);\n"
                    "SELECT * FROM @tablevar;\n"
                    "CREATE TEMPORARY TABLE staging_x (id INT);\n"
                    "SELECT * FROM staging_x;\n"
                    "DROP TABLE staging_x;\n"
                ),
            }
        )
        edges = {
            (edge["relation"], edge["source"], edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
        }
        expected = {
            ("defines", "db/schema.sql", "db/schema.sql::users", "EXTRACTED"),
            ("defines", "db/schema.sql", "db/schema.sql::orders", "EXTRACTED"),
            ("reads", "db/adversarial.sql", "db/schema.sql::orders", "RECEIVER_RESOLVED"),
            ("reads", "db/adversarial.sql", "db/schema.sql::users", "RECEIVER_RESOLVED"),
        }
        self.assertEqual(edges, expected)
        node_ids = {n["id"] for n in payload["nodes"]}
        for phantom in (
            "db/adversarial.sql::recent", "db/adversarial.sql::x",
            "db/adversarial.sql::u", "db/adversarial.sql::tmpstage",
            "db/adversarial.sql::globalstage", "db/adversarial.sql::staging_x",
        ):
            self.assertNotIn(phantom, node_ids, phantom)
        self.assertFalse(
            any(nid.startswith("external::") for nid in node_ids),
            f"no external nodes expected: {sorted(nid for nid in node_ids if nid.startswith('external::'))}",
        )

    def test_sql_migration_directory_coherent_table_nodes(self):
        """AC-7: a Flyway-style numbered migration directory yields ONE node
        per table with create/alter/index/view/data references all bound."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "migrations/V1__create_users.sql": (
                    "CREATE TABLE users (id INT PRIMARY KEY, email VARCHAR(100));\n"
                ),
                "migrations/V2__create_orders.sql": (
                    "CREATE TABLE orders (id INT PRIMARY KEY, user_id INT REFERENCES users(id));\n"
                ),
                "migrations/V3__alter_users.sql": (
                    "ALTER TABLE users ADD COLUMN active INT;\n"
                    "CREATE INDEX idx_users_active ON users (active);\n"
                ),
                "migrations/V4__views_and_backfill.sql": (
                    "CREATE VIEW active_users AS SELECT id FROM users WHERE active = 1;\n"
                    "UPDATE users SET active = 1;\n"
                    "INSERT INTO orders (id, user_id) SELECT id, id FROM users;\n"
                ),
            }
        )
        users_nodes = [n["id"] for n in payload["nodes"] if n["id"].endswith("::users")]
        self.assertEqual(users_nodes, ["migrations/V1__create_users.sql::users"],
                         "exactly one node per table across the migration set")
        users_id = users_nodes[0]
        incoming = {
            (edge["relation"], edge["source"], edge.get("confidence"))
            for edge in payload["edges"]
            if edge["target"] == users_id
        }
        self.assertEqual(incoming, {
            ("defines", "migrations/V1__create_users.sql", "EXTRACTED"),
            ("reads", "migrations/V2__create_orders.sql::orders", "RECEIVER_RESOLVED"),  # FK
            ("writes", "migrations/V3__alter_users.sql", "RECEIVER_RESOLVED"),           # ALTER
            ("reads", "migrations/V3__alter_users.sql", "RECEIVER_RESOLVED"),            # CREATE INDEX ON
            ("reads", "migrations/V4__views_and_backfill.sql::active_users", "RECEIVER_RESOLVED"),
            ("writes", "migrations/V4__views_and_backfill.sql", "RECEIVER_RESOLVED"),    # UPDATE
            ("reads", "migrations/V4__views_and_backfill.sql", "RECEIVER_RESOLVED"),     # INSERT..SELECT source
        })
        externals = {n["id"] for n in payload["nodes"] if n["id"].startswith("external::")}
        self.assertEqual(externals, set(), "every migration reference binds — no externals")

    def test_sql_reads_writes_fragment_resolution_routing(self):
        """SQL table references route through the CALL machinery in cross-file
        resolution: unresolved SQL reads STAY EXTERNAL (constant reads still
        tombstone), binds require a `sql_kind` node (a same-name host-language
        twin is refused), and exact-unique binds promote to RECEIVER_RESOLVED."""
        node_map = {
            "db/schema.sql::users": {"id": "db/schema.sql::users", "kind": "class", "sql_kind": "table", "label": "users"},
            "app/users.py::users": {"id": "app/users.py::users", "kind": "class", "label": "users"},
        }
        simple_idx = {"users": ["db/schema.sql::users"], "phantom": ["app/users.py::users"]}
        ctx = {
            "node_map": node_map,
            "simple_name_index": simple_idx,
            "qualified_index": {},
            "imports_by_file": {},
            "wildcard_imports_by_file": {},
            "cs_file_ns": {},
            "java_pkg_by_file": {},
        }
        # (1) SQL read binds the unique sql_kind candidate + promotes.
        edge = {"source": "db/q.sql", "target": "external::users", "relation": "reads", "confidence": "EXTRACTED"}
        resolved = self.mod._resolve_fragment_edge(edge, ctx)
        self.assertEqual(resolved["target"], "db/schema.sql::users")
        self.assertEqual(resolved["confidence"], "RECEIVER_RESOLVED")
        # (2) Unresolved SQL read stays external — never a tombstone.
        edge = {"source": "db/q.sql", "target": "external::audit_log", "relation": "reads", "confidence": "EXTRACTED"}
        resolved = self.mod._resolve_fragment_edge(edge, ctx)
        self.assertEqual(resolved["target"], "external::audit_log")
        self.assertNotIn(self.mod._PROV_DROP, resolved)
        # (3) A non-SQL unique twin is refused (sql_kind gate).
        edge = {"source": "db/q.sql", "target": "external::phantom", "relation": "reads", "confidence": "EXTRACTED"}
        resolved = self.mod._resolve_fragment_edge(edge, ctx)
        self.assertEqual(resolved["target"], "external::phantom")
        # (4) Constant reads from non-SQL sources keep the 1p4ls contract:
        # unresolved -> tombstone.
        edge = {"source": "app/main.py::fn", "target": "external::MISSING_CONST", "relation": "reads", "confidence": "EXTRACTED"}
        resolved = self.mod._resolve_fragment_edge(edge, ctx)
        self.assertIn(self.mod._PROV_DROP, resolved)
        # (5) `writes` routes like SQL reads regardless of source suffix.
        edge = {"source": "db/q.sql", "target": "external::users", "relation": "writes", "confidence": "EXTRACTED"}
        resolved = self.mod._resolve_fragment_edge(edge, ctx)
        self.assertEqual(resolved["target"], "db/schema.sql::users")
        # (6) Lookup keys mirror the routing (scope-(b) incremental re-resolution).
        # Wave 1wpie: a qualified receiver also consults module-head membership,
        # because the head decides whether the last-segment fallback may run at
        # all. SQL table references route through the same resolver, so the head
        # key belongs to their lookup surface too -- omitting it would leave
        # these edges un-invalidated when a project module of that name appears
        # or disappears.
        keys = self.mod._edge_lookup_keys(
            {"source": "db/q.sql", "target": "external::analytics.events", "relation": "reads"}
        )
        self.assertEqual(keys, {"analytics.events", "events", "modhead:analytics"})
        keys = self.mod._edge_lookup_keys(
            {"source": "app/main.py::fn", "target": "external::SOME_CONST", "relation": "reads"}
        )
        self.assertEqual(keys, {"SOME_CONST"})

    def test_sql_error_regions_counted_on_module_node(self):
        """Unparsable DDL (e.g. a CREATE PROCEDURE header the grammar cannot
        parse) is counted loudly on the module node — 1p9qe's recovery hook —
        while parsable statements in the same file still extract."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY);\n",
                "db/procs.sql": (
                    "CREATE PROCEDURE do_thing AS BEGIN UPDATE users SET active = 0; END;\n"
                    "SELECT * FROM users;\n"
                ),
            }
        )
        module_node = next(n for n in payload["nodes"] if n["id"] == "db/procs.sql")
        self.assertGreaterEqual(int(module_node.get("sql_error_regions") or 0), 1)
        edges = {
            (edge["relation"], edge["target"])
            for edge in payload["edges"]
            if edge["source"] == "db/procs.sql"
        }
        self.assertIn(("reads", "db/schema.sql::users"), edges)

    # ------------------------------------------------------------------
    # 1p9qe: SQL ERROR-region DDL recovery tier. Pre-fix behavior was
    # live-verified (raw tree dump, venv run 2026-07-04): the CREATE
    # PROCEDURE header parses to a top-level ERROR node (no definition, no
    # `defines` edge — the procedure vanished), and the body SELECT parsed
    # as a dangling `block` whose reference emitted at MODULE scope.
    # ------------------------------------------------------------------

    def test_sql_recovery_procedure_definition_and_body_reattachment(self):
        """AC-1 (the live-repro fixture): the unparsable procedure header
        recovers as a definition node (kind function / sql_kind procedure /
        `extraction: "sql_recovery"`) with a `defines` edge, and the body's
        `users` reference attaches to the PROCEDURE node — not the module.
        Exact edge set: no dangling module-level read remains."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY);\n",
                "db/procs.sql": (
                    "CREATE PROCEDURE get_active_users()\n"
                    "BEGIN\n"
                    "  SELECT * FROM users;\n"
                    "END;\n"
                ),
            }
        )
        by_id = {n["id"]: n for n in payload["nodes"]}
        proc = by_id["db/procs.sql::get_active_users"]
        self.assertEqual(proc["kind"], "function")
        self.assertEqual(proc["sql_kind"], "procedure")
        self.assertEqual(proc["extraction"], "sql_recovery")
        module = by_id["db/procs.sql"]
        self.assertEqual(int(module.get("sql_error_regions") or 0), 1)
        self.assertEqual(int(module.get("sql_recovered_definitions") or 0), 1)
        self.assertNotIn("sql_unrecovered_regions", module)
        edges = {
            (edge["relation"], edge["source"], edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
        }
        self.assertEqual(edges, {
            ("defines", "db/schema.sql", "db/schema.sql::users", "EXTRACTED"),
            ("defines", "db/procs.sql", "db/procs.sql::get_active_users", "EXTRACTED"),
            ("reads", "db/procs.sql::get_active_users", "db/schema.sql::users", "RECEIVER_RESOLVED"),
        })
        # 1p9qi review fix: this fixture is the DANGLING-BLOCK re-attribution
        # path specifically (the header is a lone ERROR node; BEGIN...END
        # parses as a separate top-level `block` — unlike the trigger form
        # in test_sql_recovery_dialect_forms_with_loud_degradation, where the
        # body is swallowed INSIDE the same ERROR region and re-attaches via
        # the region-tail re-parse). Confirm at the unit level that the
        # dangling-block path stamps `extraction: "sql_recovery"` on both the
        # recovered definition and the re-attributed reference, matching the
        # region-tail re-parse path's marker (scan_top's owner-gated stamp,
        # graph_indexer.py ~7915-7924).
        unit = self.mod.sql_statement_references(
            "CREATE PROCEDURE get_active_users()\nBEGIN\n  SELECT * FROM users;\nEND;\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["extraction"]) for d in unit["definitions"]],
            [("get_active_users", "procedure", "sql_recovery")],
        )
        self.assertEqual(
            {(r["owner"], r["name"], r["direction"], r["extraction"]) for r in unit["references"]},
            {("get_active_users", "users", "read", "sql_recovery")},
        )

    def test_sql_recovery_dialect_forms_with_loud_degradation(self):
        """AC-2: T-SQL, MySQL-delimiter, and trigger forms each recover their
        definition through the ERROR-region scan; PL/pgSQL dollar-quoted
        functions parse natively (recovery never touches them); a MySQL
        `DELIMITER` fragment outside the vocabulary degrades to a counted
        unrecovered region — never silence. (Wave 1rvky: a trailing T-SQL `GO`
        is now recognized-benign and no longer counts as unrecovered.)"""
        self._require_sql_parser()
        # T-SQL: schema-qualified name; trailing GO is now recognized-benign (1rvky).
        unit = self.mod.sql_statement_references(
            "CREATE PROCEDURE dbo.get_users\nAS\nBEGIN\n  SELECT * FROM users;\nEND;\nGO\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["extraction"]) for d in unit["definitions"]],
            [("dbo.get_users", "procedure", "sql_recovery")],
        )
        self.assertEqual(
            {(r["owner"], r["name"], r["direction"]) for r in unit["references"]},
            {("dbo.get_users", "users", "read")},
        )
        self.assertEqual(unit["error_regions"], 2)
        self.assertEqual(unit["recovery"], {"recovered_definitions": 1, "unrecovered_regions": 0, "partial_bodies": 0, "partial_bodies_recovered": 0})
        # MySQL delimiter style: CREATE sits mid-region after DELIMITER //.
        unit = self.mod.sql_statement_references(
            "DELIMITER //\nCREATE PROCEDURE audit_cleanup()\nBEGIN\n"
            "  DELETE FROM audit_log WHERE age > 90;\nEND //\nDELIMITER ;\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["extraction"]) for d in unit["definitions"]],
            [("audit_cleanup", "procedure", "sql_recovery")],
        )
        self.assertEqual(
            {(r["owner"], r["name"], r["direction"]) for r in unit["references"]},
            {("audit_cleanup", "audit_log", "write")},
        )
        self.assertEqual(unit["recovery"], {"recovered_definitions": 1, "unrecovered_regions": 1, "partial_bodies": 0, "partial_bodies_recovered": 0})
        # PL/pgSQL dollar-quoted body: parses natively — trusted path, no marker.
        unit = self.mod.sql_statement_references(
            "CREATE FUNCTION count_users() RETURNS integer AS $$\nBEGIN\n"
            "  RETURN (SELECT count(*) FROM users);\nEND;\n$$ LANGUAGE plpgsql;\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["extraction"]) for d in unit["definitions"]],
            [("count_users", "function", None)],
        )
        self.assertEqual(unit["error_regions"], 0)
        self.assertEqual(unit["recovery"], {"recovered_definitions": 0, "unrecovered_regions": 0, "partial_bodies": 0, "partial_bodies_recovered": 0})
        # Trigger: the WHOLE statement (body included) is one ERROR region —
        # the ON-table reference and the re-parsed body INSERT both attach to
        # the recovered trigger, marked with their recovery provenance.
        unit = self.mod.sql_statement_references(
            "CREATE TRIGGER trg_users_audit AFTER INSERT ON users\nFOR EACH ROW\nBEGIN\n"
            "  INSERT INTO audit_log (event) VALUES ('insert');\nEND;\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["extraction"]) for d in unit["definitions"]],
            [("trg_users_audit", "trigger", "sql_recovery")],
        )
        self.assertEqual(
            {(r["owner"], r["name"], r["direction"], r["extraction"]) for r in unit["references"]},
            {
                ("trg_users_audit", "users", "read", "sql_recovery"),
                ("trg_users_audit", "audit_log", "write", "sql_recovery"),
            },
        )
        self.assertEqual(unit["recovery"], {"recovered_definitions": 1, "unrecovered_regions": 0, "partial_bodies": 0, "partial_bodies_recovered": 0})

    def test_sql_recovery_commented_and_string_ddl_never_mints(self):
        """AC-3 (adversarial): commented-out DDL (line + block comments,
        inside AND outside ERROR regions) and DDL text inside string literals
        (parsed statements and ERROR regions alike) emit nothing — recovering
        a ghost schema object would be worse than the hole."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references(
            "-- CREATE TABLE ghost1 (id INT);\n"
            "/* CREATE PROCEDURE ghost2() BEGIN SELECT 1; END; */\n"
            "CREATE PROCEDURE broken_proc(\n"
            "  -- CREATE TABLE ghost_a (id INT);\n"
            "  /* CREATE VIEW ghost_b AS SELECT 1; */\n"
            ") LANGUAGE whatever;\n"
            "CREATE PROCEDURE dyn_proc()\n"
            "BEGIN\n"
            "  EXECUTE 'CREATE TABLE ghost_c (id INT)';\n"
            "END;\n"
            "INSERT INTO t1 (sql_text) VALUES ('CREATE TABLE ghost_d (id INT)');\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"]) for d in unit["definitions"]],
            [("broken_proc", "procedure"), ("dyn_proc", "procedure")],
        )
        ref_names = {r["name"] for r in unit["references"]}
        self.assertEqual(ref_names, {"t1"}, "only the parsed INSERT target may reference")
        all_names = ref_names | {d["name"] for d in unit["definitions"]}
        for ghost in ("ghost1", "ghost2", "ghost_a", "ghost_b", "ghost_c", "ghost_d"):
            self.assertNotIn(ghost, all_names, ghost)
        # File path: ghosts mint neither nodes nor externals.
        payload = self._build_file(
            "db/ghosts.sql",
            "-- CREATE TABLE ghost1 (id INT);\n"
            "CREATE PROCEDURE real_proc()\n"
            "BEGIN\n"
            "  SELECT * FROM users; -- CREATE TABLE ghost5 (id INT);\n"
            "END;\n",
        )
        node_ids = {n["id"] for n in payload["nodes"]}
        self.assertIn("db/ghosts.sql::real_proc", node_ids)
        symbol_names = {nid.split("::", 1)[1] for nid in node_ids if "::" in nid}
        self.assertEqual(symbol_names & {"ghost1", "ghost5"}, set())

    def test_sql_recovery_masking_and_name_validation_units(self):
        """AC-3 unit level: the mask preserves length/newlines and handles the
        risk-table case both ways (real DDL after a same-line block comment
        recovers; DDL inside the comment does not); name validation strips
        identifier quoting, refuses garbage, and flags temp sigils."""
        text = (
            "CREATE TABLE real1 (id INT); -- CREATE TABLE ghost1\n"
            "/* CREATE TABLE ghost2 */ CREATE TABLE real2 (id INT);\n"
            "SELECT 'CREATE TABLE ghost3', \"CREATE TABLE ghost4\";\n"
            "$$ CREATE TABLE ghost5 $$\n"
            "SELECT 'it''s escaped' FROM t;\n"
        )
        masked = self.mod._sql_recovery_mask_noncode(text)
        self.assertEqual(len(masked), len(text), "masking must preserve offsets")
        self.assertEqual(
            [len(a) for a in masked.splitlines()],
            [len(a) for a in text.splitlines()],
            "masking must preserve line structure",
        )
        self.assertIn("CREATE TABLE real1", masked)
        self.assertIn("CREATE TABLE real2", masked)
        self.assertIn("FROM t", masked, "the '' escape must not swallow trailing code")
        for ghost in ("ghost1", "ghost2", "ghost3", "ghost4", "ghost5"):
            self.assertNotIn(ghost, masked, ghost)
        clean = self.mod._sql_recovery_clean_name
        self.assertEqual(clean("[dbo].[Users]"), ("dbo.Users", False))
        self.assertEqual(clean("`db`.`tbl`"), ("db.tbl", False))
        self.assertEqual(clean("analytics.events;"), ("analytics.events", False))
        self.assertEqual(clean("#tmp"), ("tmp", True))
        self.assertEqual(clean("@tablevar"), ("tablevar", True))
        self.assertEqual(clean("no//good"), (None, False))
        self.assertEqual(clean(""), (None, False))
        # Temp forms in ERROR regions stay excluded (recovery must not
        # reintroduce the 1p9qc/1p9qd-eliminated temp-object noise class).
        unit = self.mod.sql_statement_references(
            "CREATE PROCEDURE p1()\nBEGIN\n  SELECT 1;\nEND;\n"
        )
        self.assertEqual([d["name"] for d in unit["definitions"]], ["p1"])
        region = self.mod._sql_recover_error_region(
            "CREATE TEMPORARY TABLE staging_x (id INT)\nCREATE TABLE #tmpstage (id INT)", 0
        )
        self.assertEqual(region["definitions"], [])
        self.assertEqual(region["temp_names"], {"staging_x", "tmpstage"})

    def test_sql_recovery_named_dollar_tag_masking(self):
        """1p9qi review fix (adversarial finding 1): named dollar tags
        ``$tag$ ... $tag$`` mask exactly like bare ``$$`` — DDL text inside a
        ``$q$``-quoted dynamic-SQL string in an ERROR region can never mint a
        phantom schema object."""
        self._require_sql_parser()
        mask = self.mod._sql_recovery_mask_noncode
        text = "$q$ CREATE TABLE ghost_tag $q$ CREATE TABLE real_t (id INT);\n"
        masked = mask(text)
        self.assertEqual(len(masked), len(text), "masking must preserve offsets")
        self.assertNotIn("ghost_tag", masked)
        self.assertIn("CREATE TABLE real_t", masked)
        # The close tag must MATCH the open tag: $a$ ... $b$ ... $a$ spans
        # through the $b$ (PostgreSQL nested dollar-quoting semantics).
        masked2 = mask("$a$ ghost_x $b$ still_ghost $a$ live_code")
        self.assertNotIn("ghost_x", masked2)
        self.assertNotIn("still_ghost", masked2)
        self.assertIn("live_code", masked2)
        # Unterminated named tag masks to end of text (parity with bare $$).
        masked3 = mask(
            "$q$ CREATE TABLE ghost_unterm (id INT);\nCREATE TABLE ghost2 (id INT);"
        )
        self.assertNotIn("ghost_unterm", masked3)
        self.assertNotIn("ghost2", masked3)
        self.assertEqual(masked3.count("\n"), 1, "newlines preserved through the mask")
        # A lone $ that opens neither $$ nor a $tag$ is plain code text.
        self.assertEqual(mask("SELECT a $ b FROM t"), "SELECT a $ b FROM t")
        # End-to-end (the adversarial report's EXEC($q$ ... $q$) shape): the
        # recovery tier recovers ONLY the routine header — no phantom table.
        unit = self.mod.sql_statement_references(
            "CREATE PROCEDURE dbo.rebuild AS\n"
            "BEGIN\n"
            "  EXEC($q$\n"
            "CREATE TABLE ghost_tbl (id INT);\n"
            "$q$);\n"
            "END\n"
            "GO\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["extraction"]) for d in unit["definitions"]],
            [("dbo.rebuild", "procedure", "sql_recovery")],
        )

    def test_sql_recovery_parsed_extraction_untouched(self):
        """AC-4: files with zero ERROR regions produce identical extraction —
        the exact pre-1p9qe edge/node set (pinned), no recovery markers, no
        recovery module properties; recovery never runs on parsed regions."""
        self._require_sql_parser()
        sql_text = (
            "CREATE TABLE users (id INT PRIMARY KEY);\n"
            "CREATE VIEW v1 AS SELECT id FROM users;\n"
            "INSERT INTO audit_log (event) SELECT id FROM users;\n"
        )
        unit = self.mod.sql_statement_references(sql_text)
        self.assertEqual(unit["error_regions"], 0)
        self.assertEqual(unit["recovery"], {"recovered_definitions": 0, "unrecovered_regions": 0, "partial_bodies": 0, "partial_bodies_recovered": 0})
        self.assertTrue(all(d["extraction"] is None for d in unit["definitions"]))
        self.assertTrue(all(r["extraction"] is None for r in unit["references"]))
        payload = self._build_file("db/clean.sql", sql_text)
        edges = {
            (edge["relation"], edge["source"], edge["target"], edge.get("confidence"))
            for edge in payload["edges"]
        }
        self.assertEqual(edges, {
            ("defines", "db/clean.sql", "db/clean.sql::users", "EXTRACTED"),
            ("defines", "db/clean.sql", "db/clean.sql::v1", "EXTRACTED"),
            ("reads", "db/clean.sql::v1", "db/clean.sql::users", "RECEIVER_RESOLVED"),
            ("writes", "db/clean.sql", "external::audit_log", "EXTRACTED"),
            ("reads", "db/clean.sql", "db/clean.sql::users", "RECEIVER_RESOLVED"),
        })
        for node in payload["nodes"]:
            self.assertNotIn("extraction", node, node["id"])
            for prop in ("sql_error_regions", "sql_recovered_definitions", "sql_unrecovered_regions", "sql_partial_bodies"):
                self.assertNotIn(prop, node, node["id"])

    def test_sql_recovery_bounds_and_log_shape(self):
        """AC-5: per-file recovered/unrecovered counts land on the module
        node; the build-log line has a stable shape; byte/line ceilings
        degrade pathological regions to counted unrecovered — loudly."""
        self._require_sql_parser()
        payload = self._build_files(
            {
                "db/mixed.sql": (
                    "CREATE PROCEDURE dbo.get_users\nAS\nBEGIN\n"
                    "  SELECT * FROM users;\nEND;\nGO\n"
                ),
            }
        )
        module = next(n for n in payload["nodes"] if n["id"] == "db/mixed.sql")
        self.assertEqual(int(module.get("sql_error_regions") or 0), 2)
        self.assertEqual(int(module.get("sql_recovered_definitions") or 0), 1)
        # Wave 1rvky: the trailing `GO` region is now recognized-benign, so it no
        # longer counts as unrecovered (the proc recovered; the GO is not a hole).
        self.assertEqual(int(module.get("sql_unrecovered_regions") or 0), 0)
        self.assertEqual(
            self.mod._sql_recovery_log_line("db/mixed.sql", 2, 1, 0),
            "build_index: sql recovery db/mixed.sql — 2 parse-error "
            "region(s): 1 definition(s) recovered, 0 region(s) unrecovered, "
            "0 routine body(ies) partially parsed (0 loop-recovered)",
        )
        # Byte ceiling: an over-limit region degrades to truncated/unrecovered.
        original = self.mod._SQL_RECOVERY_MAX_REGION_BYTES
        self.mod._SQL_RECOVERY_MAX_REGION_BYTES = 16
        try:
            unit = self.mod.sql_statement_references(
                "CREATE PROCEDURE get_active_users()\nBEGIN\n  SELECT * FROM users;\nEND;\n"
            )
            self.assertEqual(unit["definitions"], [])
            self.assertEqual(
                unit["recovery"],
                {"recovered_definitions": 0, "unrecovered_regions": 1, "partial_bodies": 0, "partial_bodies_recovered": 0},
            )
        finally:
            self.mod._SQL_RECOVERY_MAX_REGION_BYTES = original
        region = self.mod._sql_recover_error_region(
            "CREATE PROCEDURE " + ("x" * (self.mod._SQL_RECOVERY_MAX_LINE_CHARS + 10)) + "()", 0
        )
        self.assertEqual(region["definitions"], [], "over-length lines are skipped")

    def test_sql_partial_body_loop_dml_recovery(self):
        """Wave 1rs45 (was 1p9qi loudness-only): a natively-parsed PL/pgSQL
        routine whose BODY contains an inline-query-FOR loop mangles the loop
        scaffolding into NESTED ERROR nodes; the DML absorbed after `LOOP` (the
        parser is still in SELECT/FROM state) was previously dropped SILENTLY.
        The strip-reparse now RECOVERS it: the in-loop INSERT write and the
        header-query read both surface, attributed to the routine owner with
        `sql_recovery` provenance. `sql_partial_bodies` still fires (the honest
        loudness signal), now split with `sql_partial_bodies_recovered`."""
        self._require_sql_parser()
        loop_fn = (
            "CREATE FUNCTION process_all() RETURNS void AS $$\n"
            "DECLARE r RECORD;\n"
            "BEGIN\n"
            "  FOR r IN SELECT id FROM source_tbl LOOP\n"
            "    INSERT INTO loop_audit (id) VALUES (r.id);\n"
            "  END LOOP;\n"
            "END;\n"
            "$$ LANGUAGE plpgsql;\n"
        )
        # Unit level: no top-level ERROR region; partial_bodies flags the
        # nested-in-body ERROR AND the split records that it was recovered.
        unit = self.mod.sql_statement_references(loop_fn)
        self.assertEqual(unit["error_regions"], 0)
        self.assertEqual(
            unit["recovery"],
            {"recovered_definitions": 0, "unrecovered_regions": 0,
             "partial_bodies": 1, "partial_bodies_recovered": 1},
        )
        # The routine header still extracts as a trusted (non-recovery) def.
        self.assertEqual(
            [(d["name"], d["sql_kind"], d["extraction"]) for d in unit["definitions"]],
            [("process_all", "function", None)],
        )
        # AC-1 FLIP: the in-loop INSERT write is now RECOVERED as a write to the
        # correct table, attributed to the routine, with sql_recovery provenance;
        # the header-query read survives (no-regression on the read).
        refs = {(r["name"], r["direction"]): r for r in unit["references"]}
        self.assertIn(("loop_audit", "write"), refs,
                      "1rs45: the post-LOOP INSERT is now recovered, not dropped")
        self.assertIn(("source_tbl", "read"), refs)
        self.assertEqual(refs[("loop_audit", "write")]["owner"], "process_all")
        self.assertEqual(refs[("loop_audit", "write")]["extraction"], self.mod._SQL_RECOVERY_MARKER)
        # File level: the module node carries BOTH counts so they survive worker
        # extraction and reach the verbose build log.
        payload = self._build_file("db/loop.sql", loop_fn)
        module = next(n for n in payload["nodes"] if n["id"] == "db/loop.sql")
        self.assertEqual(int(module.get("sql_partial_bodies") or 0), 1)
        self.assertEqual(int(module.get("sql_partial_bodies_recovered") or 0), 1)
        self.assertNotIn("sql_error_regions", module, "no TOP-LEVEL error region")
        # The recovered write reaches the graph as a `writes` edge to the table.
        write_edges = {
            (e["source"], e["target"]) for e in payload["edges"]
            if e.get("relation") == self.mod.GRAPH_WRITES_RELATION
        }
        self.assertIn(("db/loop.sql::process_all", "external::loop_audit"), write_edges)
        # Build-log line renders the partial-body count with the recovered split.
        self.assertEqual(
            self.mod._sql_recovery_log_line("db/loop.sql", 0, 0, 0, 1, 1),
            "build_index: sql recovery db/loop.sql — 0 parse-error "
            "region(s): 0 definition(s) recovered, 0 region(s) unrecovered, "
            "1 routine body(ies) partially parsed (1 loop-recovered)",
        )
        # Negative: a clean fully-parsed body never trips the signal.
        clean_fn = (
            "CREATE FUNCTION count_users() RETURNS integer AS $$\n"
            "BEGIN\n"
            "  RETURN (SELECT count(*) FROM users);\n"
            "END;\n"
            "$$ LANGUAGE plpgsql;\n"
        )
        clean_unit = self.mod.sql_statement_references(clean_fn)
        self.assertEqual(clean_unit["recovery"]["partial_bodies"], 0)
        self.assertEqual(clean_unit["recovery"]["partial_bodies_recovered"], 0)
        clean_payload = self._build_file("db/clean_fn.sql", clean_fn)
        clean_module = next(n for n in clean_payload["nodes"] if n["id"] == "db/clean_fn.sql")
        self.assertNotIn("sql_partial_bodies", clean_module)
        self.assertNotIn("sql_partial_bodies_recovered", clean_module)

    def _routine_refs(self, body: str) -> set:
        """Helper: wrap a PL/pgSQL body in a CREATE FUNCTION, analyze, return
        the recovered (direction, name) reference set for the routine."""
        fn = (
            "CREATE FUNCTION r() RETURNS void AS $$\nBEGIN\n"
            + body
            + "\nEND;\n$$ LANGUAGE plpgsql;\n"
        )
        unit = self.mod.sql_statement_references(fn)
        return {(r["direction"], r["name"]) for r in unit["references"]}

    def test_sql_loop_recovery_strip_robustness_and_faithfulness(self):
        """Wave 1rs45 AC-2/AC-3: the keyword/token-masked strip handles every
        loop shape without over- or under-stripping, and preserves the unit's
        faithfulness guards (header-read preservation, CTE/temp exclusion,
        no phantom reads, masked string/comment DML)."""
        self._require_sql_parser()
        # Multi-line inline-query-FOR header.
        self.assertEqual(
            self._routine_refs(
                "  FOR r IN\n    SELECT id FROM src_ml\n  LOOP\n"
                "    INSERT INTO dst_ml VALUES (r.id);\n  END LOOP;"),
            {("read", "src_ml"), ("write", "dst_ml")},
        )
        # Single-line full loop.
        self.assertEqual(
            self._routine_refs(
                "  FOR r IN SELECT id FROM src_sl LOOP INSERT INTO dst_sl VALUES (r.id); END LOOP;"),
            {("read", "src_sl"), ("write", "dst_sl")},
        )
        # Labelled loop (<<lbl>> … END LOOP lbl;).
        self.assertEqual(
            self._routine_refs(
                "  <<outer>>\n  FOR r IN SELECT id FROM src_lbl LOOP\n"
                "    UPDATE dst_lbl SET n = n + 1;\n  END LOOP outer;"),
            {("read", "src_lbl"), ("write", "dst_lbl")},
        )
        # Nested loops — both header reads + the innermost write.
        self.assertEqual(
            self._routine_refs(
                "  FOR a IN SELECT id FROM outer_src LOOP\n"
                "    FOR b IN SELECT id FROM inner_src LOOP\n"
                "      INSERT INTO pair_tbl VALUES (a.id, b.id);\n"
                "    END LOOP;\n  END LOOP;"),
            {("read", "outer_src"), ("read", "inner_src"), ("write", "pair_tbl")},
        )
        # WHILE loop (no-regression: post-LOOP DML already recovered; strip must
        # not break it) and integer-range FOR (no phantom read from `1..10`).
        self.assertEqual(
            self._routine_refs("  WHILE x < 10 LOOP\n    UPDATE counters SET n = n + 1;\n  END LOOP;"),
            {("write", "counters")},
        )
        self.assertEqual(
            self._routine_refs("  FOR i IN 1..10 LOOP\n    INSERT INTO nums VALUES (i);\n  END LOOP;"),
            {("write", "nums")},
        )
        # Identifier/column containing "loop" is NOT stripped (word boundary).
        self.assertEqual(
            self._routine_refs(
                "  FOR r IN SELECT id FROM loop_events LOOP\n"
                "    INSERT INTO loop_audit VALUES (r.id);\n  END LOOP;"),
            {("read", "loop_events"), ("write", "loop_audit")},
        )
        # CTE exclusion inherited from the unit: a loop-local WITH x does NOT
        # mint a write to the CTE name.
        self.assertEqual(
            self._routine_refs(
                "  FOR r IN SELECT id FROM feed LOOP\n"
                "    WITH x AS (SELECT r.id AS id) INSERT INTO real_tbl (id) SELECT id FROM x;\n"
                "  END LOOP;"),
            {("read", "feed"), ("write", "real_tbl")},
        )
        # Masked string DML: a `LOOP` and an INSERT-looking token inside a string
        # literal mint nothing beyond the real recovered refs.
        self.assertEqual(
            self._routine_refs(
                "  FOR r IN SELECT id FROM src_str LOOP\n"
                "    INSERT INTO note VALUES ('END LOOP; INSERT INTO ghost');\n  END LOOP;"),
            {("read", "src_str"), ("write", "note")},
        )

    def test_sql_loop_recovery_mixed_body_and_gating(self):
        """Wave 1rs45 AC-4 + security-reviewer prepare-council: a loop-bearing
        body that ALSO holds a sibling non-loop DML keeps that DML (mixed-body
        no-regression); a non-loop partial body stays on the normal walk (gate);
        no double-processing; the top-level recovery tier is untouched."""
        self._require_sql_parser()
        # MIXED body: a sibling IF-block INSERT + a FOR loop. The `\bLOOP\b` gate
        # routes the whole body through strip-reparse, and the IF-branch DML the
        # normal walk recovers today must survive.
        mixed = self._routine_refs(
            "  IF cond THEN\n    INSERT INTO branch_tbl VALUES (1);\n  END IF;\n"
            "  FOR r IN SELECT id FROM src_mix LOOP\n"
            "    INSERT INTO dst_mix VALUES (r.id);\n  END LOOP;")
        self.assertEqual(
            mixed,
            {("write", "branch_tbl"), ("read", "src_mix"), ("write", "dst_mix")},
            "mixed-body: the IF-branch write must not be dropped by loop gating",
        )
        # GATE no-regression: a NON-loop partial body (IF only) recovers its
        # in-branch DML exactly as before AND is not counted as loop-recovered.
        if_only = (
            "CREATE FUNCTION g() RETURNS void AS $$\nBEGIN\n"
            "  IF cond THEN\n    INSERT INTO only_if VALUES (1);\n  END IF;\n"
            "END;\n$$ LANGUAGE plpgsql;\n"
        )
        unit = self.mod.sql_statement_references(if_only)
        self.assertIn(
            ("write", "only_if"),
            {(r["direction"], r["name"]) for r in unit["references"]},
        )
        self.assertEqual(unit["recovery"]["partial_bodies"], 1)
        self.assertEqual(unit["recovery"]["partial_bodies_recovered"], 0,
                         "a non-loop partial body must NOT be routed through the strip")
        # NO double-processing: the header read appears exactly once.
        double = (
            "CREATE FUNCTION d() RETURNS void AS $$\nBEGIN\n"
            "  FOR r IN SELECT id FROM once_tbl LOOP\n"
            "    INSERT INTO once_dst VALUES (r.id);\n  END LOOP;\n"
            "END;\n$$ LANGUAGE plpgsql;\n"
        )
        unit_d = self.mod.sql_statement_references(double)
        reads = [r for r in unit_d["references"] if (r["direction"], r["name"]) == ("read", "once_tbl")]
        self.assertEqual(len(reads), 1, "strip-reparse REPLACES the walk; no doubled read")
        # SCOPE BOUNDARY (honest): 1rs45 covers a NATIVELY-parsed routine (its
        # header parses as a `create_*` statement — every FUNCTION form incl.
        # `CREATE OR REPLACE FUNCTION`). A `CREATE PROCEDURE` whose header falls
        # into a TOP-LEVEL ERROR region is the 1p9qe top-level-recovery tier, NOT
        # the partial-body tier — 1rs45 leaves it untouched, so its loop residual
        # stays dropped (recovers only the header read the top-level tier already
        # gets). This pins the boundary so a future extension is a conscious
        # choice, not an accident.
        proc = (
            "CREATE PROCEDURE p() AS $$\nBEGIN\n"
            "  FOR r IN SELECT id FROM feeder LOOP\n"
            "    INSERT INTO sink VALUES (r.id);\n  END LOOP;\n"
            "END;\n$$ LANGUAGE plpgsql;\n"
        )
        unit_p = self.mod.sql_statement_references(proc)
        self.assertEqual(unit_p["recovery"]["partial_bodies"], 0,
                         "a top-level-ERROR PROCEDURE is NOT a partial body")
        self.assertEqual(unit_p["recovery"]["partial_bodies_recovered"], 0)
        self.assertNotIn(
            ("write", "sink"),
            {(r["direction"], r["name"]) for r in unit_p["references"]},
            "top-level-ERROR PROCEDURE loop residual is out of 1rs45 scope",
        )

    # ------------------------------------------------------------------
    # Wave 1rvdq — SQL schema-DDL faithfulness. Column-type/DEFAULT/GENERATED
    # phantom reads suppressed by parse-position discrimination while FK/LIKE/
    # CTAS reads are preserved; CREATE TYPE/DOMAIN definition nodes; CREATE
    # OPERATOR + row-locking clauses recognized-benign; pseudo-type stoplist.
    # All fixtures use GENERIC invented schemas (the real validation corpus is
    # proprietary and stays a local-only oracle — no proprietary identifiers).
    # ------------------------------------------------------------------
    def _refs(self, sql: str) -> set:
        unit = self.mod.sql_statement_references(sql)
        return {(r["direction"], r["name"]) for r in unit["references"]}

    def test_sql_ddl_custom_type_phantom_suppression_fk_preserved(self):
        """AC-1: a custom column TYPE name (non-keyword domain/composite/enum)
        mints NO `reads`; genuine FK targets (column-level and table-level) ARE
        captured. Builtin type keywords never leak (already clean)."""
        self._require_sql_parser()
        # column type `usd`/`addr` suppressed; column-level FK `orders` kept.
        self.assertEqual(
            self._refs("CREATE TABLE t (id int primary key, amt usd, home addr, "
                       "parent_id int references orders (id));"),
            {("read", "orders")},
        )
        # table-level CONSTRAINT … FOREIGN KEY … REFERENCES parent.
        self.assertEqual(
            self._refs("CREATE TABLE t (a int, CONSTRAINT fk FOREIGN KEY (a) "
                       "REFERENCES parent (id));"),
            {("read", "parent")},
        )
        # FK capture across shapes: two column-level FKs + a suppressed type.
        self.assertEqual(
            self._refs("CREATE TABLE t (a int references p1(id), b money, "
                       "c int references p2(id), d addr_type);"),
            {("read", "p1"), ("read", "p2")},
        )
        # Column-list-less `REFERENCES parent` shorthand (references the target's
        # PK) — tree-sitter shreds it into an ERROR under column_definitions;
        # the FK read must still be captured (delivery adversarial lane 2026-07-06).
        self.assertEqual(
            self._refs("CREATE TABLE orders (cust int REFERENCES customers);"),
            {("read", "customers")},
        )
        self.assertEqual(
            self._refs("CREATE TABLE orders (a int, FOREIGN KEY (a) REFERENCES customers);"),
            {("read", "customers")},
        )
        # No-col-list FK + a suppressed custom type on the same column.
        self.assertEqual(
            self._refs("CREATE TABLE t (amt usd REFERENCES customers, home addr);"),
            {("read", "customers")},
        )
        # A table with ONLY custom-type columns (no FK) still mints nothing — the
        # ERROR-recurse must not resurrect a phantom.
        self.assertEqual(self._refs("CREATE TABLE t (amt usd, home addr);"), set())
        # A recovery-tier / graph check: the FK reads reach the graph as edges,
        # the type names do not.
        payload = self._build_file(
            "db/schema.sql",
            "CREATE TABLE t (id int primary key, amt usd, "
            "parent_id int references orders (id));",
        )
        read_targets = {
            e["target"] for e in payload["edges"]
            if e.get("relation") == self.mod.GRAPH_READS_RELATION
        }
        self.assertIn("external::orders", read_targets)
        self.assertNotIn("external::usd", read_targets)

    def test_sql_ddl_like_and_ctas_reads_preserved(self):
        """AC-1b (recall no-regression): `CREATE TABLE t (LIKE parent …)` keeps
        `read parent`, and CTAS `CREATE TABLE t AS SELECT … FROM src` keeps its
        reads (exactly once — the old blanket walk doubled them)."""
        self._require_sql_parser()
        self.assertEqual(
            self._refs("CREATE TABLE t (LIKE parent INCLUDING ALL, extra int);"),
            {("read", "parent")},
        )
        # CTAS reads preserved, and NOT doubled.
        unit = self.mod.sql_statement_references(
            "CREATE TABLE t AS SELECT id, x FROM src JOIN other ON src.id = other.id;")
        pairs = [(r["direction"], r["name"]) for r in unit["references"]]
        self.assertEqual(sorted(pairs), [("read", "other"), ("read", "src")])
        self.assertEqual(len(pairs), 2, "CTAS reads must be minted exactly once")

    def test_sql_ddl_default_generated_and_pseudo_type_suppression(self):
        """AC-2/AC-3: DEFAULT/GENERATED expression tokens and pseudo-type
        parameters mint no `reads`."""
        self._require_sql_parser()
        self.assertEqual(
            self._refs("CREATE TABLE t (id uuid default gen_uuid(), "
                       "d int generated always as (extract(epoch from now())) stored);"),
            set(),
        )
        # pseudo-type param + return type mint nothing.
        self.assertEqual(
            self._refs("CREATE FUNCTION f(a anyelement) RETURNS anyelement AS "
                       "$$ SELECT a $$ LANGUAGE sql;"),
            set(),
        )

    def test_sql_ddl_create_type_and_domain_definition_nodes(self):
        """AC-4: CREATE TYPE (composite + enum) and CREATE DOMAIN mint definition
        nodes with the new `sql_kind`; the CREATE TYPE self-`read` phantom is gone."""
        self._require_sql_parser()
        comp = self.mod.sql_statement_references("CREATE TYPE addr AS (street text, zip text);")
        self.assertEqual([(d["name"], d["sql_kind"]) for d in comp["definitions"]], [("addr", "type")])
        self.assertEqual(comp["references"], [])
        en = self.mod.sql_statement_references("CREATE TYPE status AS ENUM ('a', 'b');")
        self.assertEqual([(d["name"], d["sql_kind"]) for d in en["definitions"]], [("status", "type")])
        self.assertEqual(en["references"], [])
        dom = self.mod.sql_statement_references("CREATE DOMAIN usd AS numeric CHECK (VALUE > 0);")
        self.assertEqual([(d["name"], d["sql_kind"]) for d in dom["definitions"]], [("usd", "domain")])
        self.assertEqual(dom["recovery"]["unrecovered_regions"], 0)

    def test_sql_ddl_operator_and_locking_clause_recognized_benign(self):
        """AC-5/AC-6: CREATE OPERATOR and bare row-locking clauses (`FOR UPDATE
        [SKIP LOCKED|NOWAIT]` / `FOR SHARE`) no longer inflate `unrecovered_regions`;
        the SELECT's real table read is preserved."""
        self._require_sql_parser()
        op = self.mod.sql_statement_references(
            "CREATE OPERATOR === (procedure = my_eq, leftarg = text, rightarg = text);")
        self.assertEqual(op["recovery"]["unrecovered_regions"], 0)
        for clause in ("FOR UPDATE SKIP LOCKED", "FOR UPDATE NOWAIT", "FOR SHARE",
                       "FOR UPDATE OF q SKIP LOCKED"):
            unit = self.mod.sql_statement_references(f"SELECT id FROM q {clause};")
            self.assertEqual(unit["recovery"]["unrecovered_regions"], 0, clause)
            self.assertIn(("read", "q"), {(r["direction"], r["name"]) for r in unit["references"]}, clause)

    def test_sql_ddl_oracle_tsql_builtin_types_suppressed(self):
        """Wave 1rvjs dialect fold-in: Oracle and SQL Server builtin type names
        (which parse as object_references, unlike Postgres grammar keywords) no
        longer leak phantom `reads` under the 1rvdq column-type rule; genuine FK
        reads on clean columns are preserved. NOTE: a parenthesized custom type
        (`number(10,2)`/`varchar2(50)`) desyncs the tree-sitter parse and is
        deferred to the sql-dialect-robustness follow-up — not covered here."""
        self._require_sql_parser()
        # Oracle builtin types → no phantom read; the FK survives.
        self.assertEqual(
            self._refs("CREATE TABLE t (a number, b clob, c rowid, d long, "
                       "parent_id int REFERENCES orders (id));"),
            {("read", "orders")},
        )
        # SQL Server / T-SQL builtin types → no phantom read; the FK survives.
        self.assertEqual(
            self._refs("CREATE TABLE t (a uniqueidentifier, b money, c datetime2, "
                       "e hierarchyid, fk int REFERENCES parent (id));"),
            {("read", "parent")},
        )
        # A CAST to a dialect type mints no phantom for the type name.
        self.assertEqual(self._refs("SELECT CAST(x AS number) FROM tbl;"), {("read", "tbl")})

    def test_sql_dialect_tsql_select_into_top_level_gated(self):
        """Wave 1rvky R1: top-level T-SQL `SELECT … INTO newtbl` mints the table
        def + a write; the FROM still reads. CRITICAL: a PL/pgSQL `SELECT … INTO
        var` (byte-identical tree) inside a routine body mints NOTHING — the
        write-mint is gated to top-level statement scope."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references("SELECT a, b INTO newtbl FROM src;")
        self.assertEqual({(r["direction"], r["name"]) for r in unit["references"]},
                         {("write", "newtbl"), ("read", "src")})
        self.assertIn(("newtbl", "table"), [(d["name"], d["sql_kind"]) for d in unit["definitions"]])
        # INSERT INTO … SELECT is NOT a SELECT-INTO (keyword_into nested in insert).
        self.assertEqual(self._refs("INSERT INTO t SELECT id FROM src;"),
                         {("write", "t"), ("read", "src")})
        # THE GUARD: PL/pgSQL SELECT INTO var (assignment) inside a body → no phantom table.
        body = ("CREATE FUNCTION f() RETURNS void AS $$\nBEGIN\n"
                "  SELECT count(*) INTO myvar FROM real_tbl;\nEND;\n$$ LANGUAGE plpgsql;")
        bu = self.mod.sql_statement_references(body)
        self.assertNotIn("myvar", [d["name"] for d in bu["definitions"]])
        self.assertNotIn(("write", "myvar"), {(r["direction"], r["name"]) for r in bu["references"]})
        self.assertIn(("read", "real_tbl"), {(r["direction"], r["name"]) for r in bu["references"]})
        # Adversarial 2026-07-06: a T-SQL `SELECT … INTO #tmp / ##g / @tv` targets a
        # SESSION temp object, NOT a permanent table — mint no def/write (the FROM
        # still reads). Regression for the temp-sigil-suppression fix.
        for temp_target in ("#tmp", "##g", "@tv"):
            u = self.mod.sql_statement_references(f"SELECT a INTO {temp_target} FROM src;")
            self.assertEqual(u["definitions"], [], temp_target)
            self.assertEqual({(r["direction"], r["name"]) for r in u["references"]},
                             {("read", "src")}, temp_target)
        # Dotted target keeps its schema; a bracket-qualified `[dbo].[rpt]` target
        # also keeps its schema (code-review fix — uses the full target text, not
        # just the trailing field component).
        du = self.mod.sql_statement_references("SELECT a INTO dbo.newtbl FROM src;")
        self.assertIn(("dbo.newtbl", "table"), [(d["name"], d["sql_kind"]) for d in du["definitions"]])
        bu2 = self.mod.sql_statement_references("SELECT a INTO [dbo].[rpt] FROM src;")
        self.assertIn(("dbo.rpt", "dbo"), [(d["name"], d.get("schema")) for d in bu2["definitions"]])

    def test_sql_dialect_oracle_global_temporary_table(self):
        """Wave 1rvky R2: Oracle `CREATE GLOBAL TEMPORARY TABLE` is a permanent
        schema object → mints a table def; plain TEMP/TEMPORARY stays excluded."""
        self._require_sql_parser()
        gtt = self.mod.sql_statement_references("CREATE GLOBAL TEMPORARY TABLE gtt (id int, name text);")
        self.assertIn(("gtt", "table"), [(d["name"], d["sql_kind"]) for d in gtt["definitions"]])
        self.assertEqual(self.mod.sql_statement_references("CREATE TEMP TABLE t (id int);")["definitions"], [])
        self.assertEqual(self.mod.sql_statement_references("CREATE TEMPORARY TABLE t2 (id int);")["definitions"], [])
        # Adversarial 2026-07-06: a TEMP table literally NAMED `global` must NOT be
        # mis-flipped to permanent (the GLOBAL check excludes the name node).
        self.assertEqual(self.mod.sql_statement_references("CREATE TEMP TABLE global (a int);")["definitions"], [])

    def test_sql_dialect_go_and_dual_and_locking(self):
        """Wave 1rvky R3/R7: T-SQL `GO` batch separator does not inflate
        `unrecovered_regions`; Oracle `DUAL` is not minted as a read."""
        self._require_sql_parser()
        go = self.mod.sql_statement_references("CREATE TABLE a (id int); GO CREATE TABLE b (id int);")
        self.assertEqual(go["recovery"]["unrecovered_regions"], 0)
        self.assertEqual({d["name"] for d in go["definitions"]}, {"a", "b"})
        self.assertNotIn(("read", "dual"), self._refs("SELECT seq.NEXTVAL FROM dual;"))
        # A real table whose name merely contains 'go' is not suppressed.
        self.assertIn(("read", "go_table"), self._refs("SELECT id FROM go_table;"))

    def test_sql_dialect_parenthesized_type_fk_recovery(self):
        """Wave 1rvky R4: a parenthesized dialect type (`number(10,2)`) desyncs
        the parse and orphans a trailing FK into a top-level ERROR; the FK read
        is now recovered (text-regex), including schema-qualified + multi-FK."""
        self._require_sql_parser()
        self.assertEqual(
            self._refs("CREATE TABLE t (amt number(10,2), fk int REFERENCES parent (id));"),
            {("read", "parent")})
        self.assertEqual(
            self._refs("CREATE TABLE t (amt number(10,2), fk int REFERENCES sales.parent (id));"),
            {("read", "sales.parent")})
        self.assertEqual(
            self._refs("CREATE TABLE t (a foo(5), b int REFERENCES p1(id), c bar(9), d int REFERENCES p2(id));"),
            {("read", "p1"), ("read", "p2")})
        # No phantom read for the parenthesized type name itself.
        self.assertNotIn(("read", "number"),
                         self._refs("CREATE TABLE t (amt number(10,2), fk int REFERENCES parent (id));"))

    def test_sql_dialect_tsql_merge_without_into_recovery(self):
        """Wave 1rvky R6: legal T-SQL `MERGE t USING s …` (no INTO) fails to parse
        and drops every name from the tree; a raw-text regex sniff recovers the
        target (write) + source (read). MERGE-with-INTO is unchanged (native)."""
        self._require_sql_parser()
        self.assertEqual(
            self._refs("MERGE tgt USING src ON tgt.id=src.id WHEN MATCHED THEN UPDATE SET a=1;"),
            {("write", "tgt"), ("read", "src")})
        self.assertEqual(
            self._refs("MERGE INTO tgt USING src ON tgt.id=src.id WHEN MATCHED THEN UPDATE SET a=1;"),
            {("write", "tgt"), ("read", "src")})

    def test_sql_dialect_tsql_bracket_quote_edge_is_clean(self):
        """Wave 1rvky R5: a T-SQL bracket-quoted `[dbo].[Users]` read resolves to
        a CLEAN graph edge `external::dbo.Users` (via the landed emit-normalize) —
        lineage preserved, not corrupted. (The unit's names-as-written output
        stays quote-mangled by the frozen-unit design; the edge is what binds.)"""
        self._require_sql_parser()
        payload = self._build_file("db/tsql.sql", "SELECT * FROM [dbo].[Users];")
        read_targets = {
            e["target"] for e in payload["edges"]
            if e.get("relation") == self.mod.GRAPH_READS_RELATION
        }
        self.assertIn("external::dbo.Users", read_targets)

    # ------------------------------------------------------------------
    # Wave 1p9q6 — line-scan degraded extraction for files over the AST
    # parse cap (but under the walk cap). Mirrors the 1p9qe recovery
    # convention (marker + per-file counts + build-log line). The scanner
    # itself is new: whole-file, AST-free, comment/string-masked, line-
    # anchored. Tests lower the AST cap via WAVEFOUNDRY_MAX_TS_PARSE_BYTES so
    # a small fixture routes through the fallback tier.
    # ------------------------------------------------------------------

    def _lower_ast_cap(self, cap_bytes: int = 50) -> None:
        prior = os.environ.get("WAVEFOUNDRY_MAX_TS_PARSE_BYTES")
        os.environ["WAVEFOUNDRY_MAX_TS_PARSE_BYTES"] = str(cap_bytes)

        def _restore():
            if prior is None:
                os.environ.pop("WAVEFOUNDRY_MAX_TS_PARSE_BYTES", None)
            else:
                os.environ["WAVEFOUNDRY_MAX_TS_PARSE_BYTES"] = prior

        self.addCleanup(_restore)

    def _require_ts_parser(self, lang: str) -> None:
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)(lang) is None:
            self.skipTest(f"tree-sitter {lang} grammar unavailable")

    def _build_files_verbose(self, files: dict[str, str]) -> str:
        """Run a verbose build and return captured stdout (for log assertions)."""
        buf = io.StringIO()
        paths, meta = [], {}
        for rel_path, source in files.items():
            fp = self.root / rel_path
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(source, encoding="utf-8")
            paths.append(fp)
            meta[rel_path.replace("\\", "/")] = {"hash": f"hash-{rel_path}"}
        with redirect_stdout(buf):
            self.mod.update_graph_index(
                root=self.root,
                index_dir=self.root / ".wavefoundry" / "index",
                layer="project",
                files=paths,
                current_file_meta=meta,
                changed=set(meta),
                removed=set(),
                walker_version="1",
                chunker_version="1",
                verbose=True,
            )
        return buf.getvalue()

    def test_line_scan_exact_set_and_count_properties(self):
        """AC-1 + AC-1b: a file over the AST cap yields a line_scan module node,
        its import edges, and its top-level definition nodes/defines edges — and
        NO calls/reads edges. The per-file count properties
        `line_scan_defines`/`line_scan_imports`/`line_scan_skipped` (the direct
        parallel to 1p9qe's `sql_recovered_definitions`/`sql_error_regions`/
        `sql_unrecovered_regions`) exist on the module node with correct values.
        Exact node + edge set pinned."""
        self._lower_ast_cap(50)
        payload = self._build_files(
            {
                "w/widgets.go": (
                    "package widgets\n"
                    'import "fmt"\n'
                    "func BuildWidget() int { return 1 }\n"
                    "type Gadget struct{}\n"
                ),
            }
        )
        by_id = {n["id"]: n for n in payload["nodes"]}
        module = by_id["w/widgets.go"]
        # Marker (AC-1) on the module + every recovered node.
        self.assertEqual(module.get("extraction"), "line_scan")
        self.assertEqual(by_id["w/widgets.go::BuildWidget"]["kind"], "function")
        self.assertEqual(by_id["w/widgets.go::BuildWidget"].get("extraction"), "line_scan")
        self.assertEqual(by_id["w/widgets.go::Gadget"]["kind"], "class")
        self.assertEqual(by_id["w/widgets.go::Gadget"].get("extraction"), "line_scan")
        # AC-1b: the count properties pinned BY NAME with correct values.
        self.assertEqual(module["line_scan_defines"], 2)
        self.assertEqual(module["line_scan_imports"], 1)
        self.assertEqual(module["line_scan_skipped"], 0)
        # Exact node + edge set — imports + defines only, never calls/reads.
        self.assertEqual(
            {(n["id"], n["kind"]) for n in payload["nodes"]},
            {
                ("w/widgets.go", "module"),
                ("w/widgets.go::BuildWidget", "function"),
                ("w/widgets.go::Gadget", "class"),
            },
        )
        self.assertEqual(
            {(e["relation"], e["source"], e["target"], e.get("confidence")) for e in payload["edges"]},
            {
                ("imports", "w/widgets.go", "external::fmt", "EXTRACTED"),
                ("defines", "w/widgets.go", "w/widgets.go::BuildWidget", "EXTRACTED"),
                ("defines", "w/widgets.go", "w/widgets.go::Gadget", "EXTRACTED"),
            },
        )
        self.assertFalse(
            any(e["relation"] in ("calls", "reads") for e in payload["edges"]),
            "line scan must never emit calls/reads edges",
        )

    def test_line_scan_multi_syntax_declaration_families(self):
        """AC-1 (multi-syntax): the scanner recognizes Python-style, C-style,
        and Go/Rust-style import + top-level declaration syntaxes. Unit-level
        (the scanner is language-family agnostic; the wiring only reaches
        tree-sitter languages, but the pattern table must cover each family)."""
        scan = self.mod._line_scan_extract
        py = scan(
            "import os\n"
            "from a.b import thing\n"
            "def top_func():\n"
            "    def nested():\n"
            "        pass\n"
            "class TopClass:\n"
            "    def method(self):\n"
            "        pass\n",
            "python",
        )
        self.assertEqual(py["imports"], ["os", "a.b"])
        self.assertEqual(
            py["definitions"], [("top_func", "function", 3), ("TopClass", "class", 6)],
            "nested/indented declarations are NOT top-level and are excluded",
        )
        c = scan(
            "#include <stdio.h>\n"
            '#include "local.h"\n'
            "struct Point { int x; };\n"
            "int helper(void) { return 0; }\n",  # bare C funcs (no keyword) are not captured
            "c",
        )
        self.assertEqual(c["imports"], ["stdio.h", "local.h"])
        self.assertEqual(c["definitions"], [("Point", "class", 3)])
        rust = scan(
            "use std::collections::HashMap;\n"
            "pub fn compute() {}\n"
            "struct Widget {}\n"
            "enum Color { Red }\n"
            "trait Draw {}\n"
            "impl Widget {}\n",
            "rust",
        )
        self.assertEqual(rust["imports"], ["std::collections::HashMap"])
        self.assertEqual(
            [d[0] for d in rust["definitions"]],
            ["compute", "Widget", "Color", "Draw"],
            "impl re-uses an already-seen name (Widget) and is deduped",
        )
        go = scan('import "fmt"\nfunc Handler() {}\ntype Server struct{}\n', "go")
        self.assertEqual(go["imports"], ["fmt"])
        self.assertEqual(go["definitions"], [("Handler", "function", 2), ("Server", "class", 3)])

    def test_line_scan_referrer_resolution_and_twin_refusal(self):
        """AC-2 (faithfulness core, both directions): a referrer's call resolves
        against an oversized file's line-scanned definition under the unique-
        candidate rule; and a twin definition (parsed OR line-scanned) forces
        refusal of the otherwise-unique bind — presence knowledge preventing a
        wrong bind."""
        self._require_ts_parser("go")
        self._lower_ast_cap(80)
        oversized = "package big\n// pad " + ("x" * 120) + "\nfunc Widget() int { return 1 }\n"
        referrer = "package app\nfunc Use() int { return Widget() }\n"
        # Direction 1: unique line-scanned candidate → the call RESOLVES to it.
        payload = self._build_files(
            {"big/widget.go": oversized, "app/use.go": referrer}
        )
        by_id = {n["id"]: n for n in payload["nodes"]}
        self.assertEqual(by_id["big/widget.go::Widget"].get("extraction"), "line_scan")
        call_edges = {
            (e["source"], e["target"], e.get("confidence"))
            for e in payload["edges"]
            if e["relation"] == "calls" and e["source"] == "app/use.go::Use"
        }
        self.assertEqual(
            call_edges, {("app/use.go::Use", "big/widget.go::Widget", "RECEIVER_RESOLVED")}
        )
        # Direction 2: add a same-name twin → 2 candidates → the bind REFUSES
        # (stays external). The line-scanned definition is one of the two.
        twin = "package other\nfunc Widget() int { return 2 }\n"
        payload2 = self._build_files(
            {"big/widget.go": oversized, "other/widget.go": twin, "app/use.go": referrer}
        )
        refuse_edges = {
            (e["target"], e.get("confidence"))
            for e in payload2["edges"]
            if e["relation"] == "calls" and e["source"] == "app/use.go::Use"
        }
        self.assertEqual(refuse_edges, {("external::Widget", "EXTRACTED")})
        sni, _, _, _, _ = self.mod._build_candidate_indexes({n["id"]: n for n in payload2["nodes"]})
        self.assertEqual(
            sorted(sni.get("Widget") or []),
            ["big/widget.go::Widget", "other/widget.go::Widget"],
            "the line-scanned definition participates as a candidate (forcing refusal)",
        )

    def test_line_scan_adversarial_precision_and_ceiling(self):
        """AC-3: declaration-looking text inside string literals, comments, and
        an over-length (minified) line mints NO definition; a whole file over
        the scan-byte ceiling degrades to a logged skip (no nodes)."""
        scan = self.mod._line_scan_extract
        adversarial = (
            "// def GhostComment class GhostC\n"
            "func Real() int { return 0 }\n"
            'var s = "func GhostString type GhostT"\n'
            "/* class GhostBlock */\n"
            "code_here " + ("y" * (self.mod._LINE_SCAN_MAX_LINE_CHARS + 10)) + " func GhostMinified\n"
        )
        out = scan(adversarial, "go")
        self.assertEqual(out["definitions"], [("Real", "function", 2)])
        self.assertEqual(out["imports"], [])
        self.assertEqual(out["skipped_lines"], 1, "the over-length line is skipped, counted")
        for ghost in ("GhostComment", "GhostC", "GhostString", "GhostT", "GhostBlock", "GhostMinified"):
            self.assertNotIn(ghost, {d[0] for d in out["definitions"]})
        # Scan-byte ceiling: over it → nothing scanned, flagged ceiling_skipped.
        prior = os.environ.get("WAVEFOUNDRY_MAX_LINE_SCAN_BYTES")
        os.environ["WAVEFOUNDRY_MAX_LINE_SCAN_BYTES"] = "10"
        try:
            capped = scan("func Real() {}\ntype Thing struct{}\n", "go")
        finally:
            if prior is None:
                os.environ.pop("WAVEFOUNDRY_MAX_LINE_SCAN_BYTES", None)
            else:
                os.environ["WAVEFOUNDRY_MAX_LINE_SCAN_BYTES"] = prior
        self.assertTrue(capped["ceiling_skipped"])
        self.assertEqual(capped["definitions"], [])
        # End-to-end: a ceiling-skipped file over the AST cap yields an empty
        # module node flagged for the LOUD skip — no marker, no definitions.
        self._lower_ast_cap(30)
        os.environ["WAVEFOUNDRY_MAX_LINE_SCAN_BYTES"] = "20"
        self.addCleanup(lambda: os.environ.pop("WAVEFOUNDRY_MAX_LINE_SCAN_BYTES", None))
        payload = self._build_files(
            {"big/huge.go": "package big\nfunc Real() int { return 0 }\n"}
        )
        module = next(n for n in payload["nodes"] if n["id"] == "big/huge.go")
        self.assertTrue(module.get("line_scan_ceiling_skipped"))
        self.assertNotIn("extraction", module)
        self.assertEqual(
            [n for n in payload["nodes"] if n["id"].startswith("big/huge.go::")], []
        )

    def test_line_scan_cost_bound_and_build_log(self):
        """AC-4: the scan of a maximum-size fixture completes within the single-
        pass bound (instrumented; measurement recorded), and the build log
        reports the fallback-file count. The log line has a stable shape (both
        the recovered and the ceiling-skip forms)."""
        import time

        # A large-but-bounded fixture: many ordinary lines. Single pass → the
        # scan is linear; assert it completes well within a generous bound.
        big = "".join(f"func Fn{i}() {{}}\n" for i in range(20000))
        start = time.perf_counter()
        out = self.mod._line_scan_extract(big, "go")
        elapsed_ms = (time.perf_counter() - start) * 1000
        self.assertEqual(len(out["definitions"]), 20000)
        # 1t3zv rebudget: isolated reference 240 ms; worst observed contended
        # 3,215 ms (six-worker suite, 2026-07-20). Budget 10 s = 41x isolated /
        # 3.1x worst-contended headroom; a genuine multi-pass regression on the
        # 20,000-def fixture lands well beyond it.
        try:
            from tests.perf_budget_policy import assert_operation_within_budget
        except ImportError:
            from perf_budget_policy import assert_operation_within_budget

        assert_operation_within_budget(self, "20000-def line scan", elapsed_ms / 1000.0)
        # Recorded measurement (surfaced on -v runs; AC-4 "measurement recorded").
        print(f"[1p9q6 AC-4] line-scan of 20000-def fixture: {elapsed_ms:.1f} ms")
        # Log-line shapes.
        self.assertEqual(
            self.mod._line_scan_log_line("big/x.go", 5, 3, 2),
            "build_index: line-scan big/x.go — over the AST parse cap: "
            "5 definition(s) + 3 import(s) recovered, 2 line(s) skipped (length guard)",
        )
        self.assertEqual(
            self.mod._line_scan_log_line("big/x.go", 0, 0, 0, ceiling_skipped=True),
            "build_index: line-scan big/x.go — over the scan-byte ceiling; "
            "skipped (imports + top-level definitions not recovered)",
        )
        # Verbose build reports the fallback-file count + per-file line.
        self._lower_ast_cap(50)
        log = self._build_files_verbose(
            {"w/widgets.go": ("package widgets\n" 'import "fmt"\n' "func BuildWidget() int { return 1 }\n")}
        )
        self.assertIn("line-scan degraded extraction — 1 file(s) over the AST parse cap", log)
        self.assertIn("build_index: line-scan w/widgets.go — over the AST parse cap:", log)

    def test_line_scan_connectivity_calibration(self):
        """AC-5: on a fixture corpus with an oversized hub file, dangling
        `external::` references to its symbols drop versus baseline. Baseline =
        the silent-hole shape (hub absent from the graph); treatment = the hub
        present and line-scanned. Counts recorded."""
        self._require_ts_parser("go")
        self._lower_ast_cap(80)
        referrer = "package app\nfunc Use() int { return Widget() }\n"
        oversized = "package big\n// pad " + ("x" * 120) + "\nfunc Widget() int { return 1 }\n"

        def _dangling_widget(payload):
            return sum(
                1
                for e in payload["edges"]
                if e["relation"] == "calls" and e["target"] == "external::Widget"
            )

        # Baseline: the hub is a hole — the referrer alone dangles to external.
        baseline = self._build_files({"app/use.go": referrer})
        base_dangling = _dangling_widget(baseline)
        # Treatment: the hub is present and line-scanned — the reference binds.
        treated = self._build_files({"app/use.go": referrer, "big/widget.go": oversized})
        treated_dangling = _dangling_widget(treated)
        resolved = sum(
            1
            for e in treated["edges"]
            if e["relation"] == "calls" and e["target"] == "big/widget.go::Widget"
        )
        print(
            f"[1p9q6 AC-5] dangling external::Widget baseline={base_dangling} "
            f"treatment={treated_dangling}; resolved-to-hub={resolved}"
        )
        self.assertEqual(base_dangling, 1)
        self.assertEqual(treated_dangling, 0)
        self.assertEqual(resolved, 1)

    def test_line_scan_encoding_robustness(self):
        """AC / Requirement 3: BOM stripped, no-final-newline still yields the
        last line, mixed newline styles tolerated — the decode shapes big
        generated files actually exhibit."""
        scan = self.mod._line_scan_extract
        self.assertEqual(
            scan("﻿func Alpha() {}", "go")["definitions"], [("Alpha", "function", 1)]
        )
        self.assertEqual(
            scan("func Beta() {}", "go")["definitions"], [("Beta", "function", 1)],
            "a missing final newline still yields the last line",
        )
        self.assertEqual(
            [d[0] for d in scan("func A() {}\r\nfunc B() {}\r\n", "go")["definitions"]],
            ["A", "B"],
        )

    def test_sql_trigger_execute_function_action_name_not_a_reference(self):
        """AC-1 / R1: a Postgres `CREATE TRIGGER … EXECUTE FUNCTION log_it()`
        parses the action function name as a trailing top-level
        object_reference AFTER `keyword_execute` (and an intervening
        `keyword_function`) — a routine name, never a table. It must NOT mint a
        `reads`/`external::` reference. Both flip directions pinned: the phantom
        action-name read is ABSENT and the trigger's ON-table read (`accounts`,
        which appears BEFORE keyword_execute) is PRESENT. `EXECUTE PROCEDURE`
        (the older spelling) is covered too."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references(
            "CREATE TRIGGER t_audit AFTER INSERT ON accounts\n"
            "FOR EACH ROW EXECUTE FUNCTION log_it();\n"
        )
        refs = {(r["name"], r["direction"]) for r in unit["references"]}
        self.assertEqual(refs, {("accounts", "read")})
        self.assertNotIn("log_it", {r["name"] for r in unit["references"]})
        # EXECUTE PROCEDURE spelling: action name still skipped, ON-table kept.
        unit2 = self.mod.sql_statement_references(
            "CREATE TRIGGER t2 AFTER UPDATE ON ledger\n"
            "FOR EACH ROW EXECUTE PROCEDURE recompute();\n"
        )
        self.assertEqual(
            {(r["name"], r["direction"]) for r in unit2["references"]},
            {("ledger", "read")},
        )
        # File-path parity: the ON-table read is the only reads edge; the action
        # name never surfaces as an external node.
        payload = self._build_file(
            "db/trg.sql",
            "CREATE TABLE accounts (id INT);\n"
            "CREATE TRIGGER t_audit AFTER INSERT ON accounts\n"
            "FOR EACH ROW EXECUTE FUNCTION log_it();\n",
        )
        read_targets = {
            e["target"].split("::")[-1]
            for e in payload["edges"] if e["relation"] == "reads"
        }
        self.assertIn("accounts", read_targets)
        self.assertNotIn("log_it", read_targets)

    def test_sql_merge_when_clause_subquery_reads_surface_exact_set(self):
        """AC-2 / R2: MERGE `WHEN … THEN` branch subqueries surface their table
        reads. The `UPDATE SET x = (SELECT v FROM lookup_tbl)` assignment
        subquery AND the `INSERT … VALUES ((SELECT c FROM seed_tbl))` VALUES
        subquery (which is `list`-wrapped — walk_reads skips `list`, so the
        merge loop routes the subquery NODES directly) both emit `reads`.
        Absence sweep: predicate columns (`t.id`/`s.id`), the assignment LHS
        (`x`), the insert column list (`a`), and merge aliases (`t`/`s`) mint
        nothing — only the INTO target write, the USING source read, and the two
        subquery reads survive."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references(
            "MERGE INTO target t USING src s ON t.id = s.id\n"
            "WHEN MATCHED THEN UPDATE SET x = (SELECT v FROM lookup_tbl)\n"
            "WHEN NOT MATCHED THEN INSERT (a) VALUES ((SELECT c FROM seed_tbl));\n"
        )
        refs = {(r["name"], r["direction"]) for r in unit["references"]}
        self.assertEqual(refs, {
            ("target", "write"),      # MERGE INTO target
            ("src", "read"),          # USING source
            ("lookup_tbl", "read"),   # WHEN MATCHED SET subquery
            ("seed_tbl", "read"),     # WHEN NOT MATCHED VALUES subquery (list-wrapped)
        })
        # Explicit absence sweep: no predicate column, assignment LHS, insert
        # column, or merge alias leaks as a reference.
        names = {r["name"] for r in unit["references"]}
        self.assertEqual(names & {"t", "s", "x", "a", "id", "v", "c", "target.id"}, set())

    def test_sql_declare_type_name_not_a_reference_three_way(self):
        """AC-3 / R3: a PL/pgSQL `DECLARE <var> <type>` type name is not a
        table reference. Three-way pin: (a) a non-builtin type (`record`, a
        custom domain type) mints NO reference; (b) a builtin (`integer`) is
        already clean (parses as a keyword node, not object_reference); (c) a
        `DECLARE x int := (SELECT … FROM t)` default-value read IS preserved
        (the fix skips only the direct type-name object_reference, still
        descending into the nested default-value statement)."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references(
            "CREATE FUNCTION f() RETURNS void AS $$\n"
            "DECLARE\n"
            "  r record;\n"
            "  c custom_domain;\n"
            "  n integer;\n"
            "  x int := (SELECT id FROM defaults_tbl);\n"
            "BEGIN\n"
            "  SELECT 1 FROM body_tbl;\n"
            "END;\n"
            "$$ LANGUAGE plpgsql;\n"
        )
        refs = {(r["name"], r["direction"]) for r in unit["references"]}
        # (a) non-builtin type names absent; (b) builtin already clean;
        # (c) default-value read + genuine body read preserved.
        self.assertEqual(refs, {
            ("defaults_tbl", "read"),
            ("body_tbl", "read"),
        })
        ref_names = {r["name"] for r in unit["references"]}
        self.assertNotIn("record", ref_names)
        self.assertNotIn("custom_domain", ref_names)
        self.assertNotIn("integer", ref_names)

    def test_sql_bracket_quoted_external_id_normalized_clean(self):
        """AC-4 / R4: a bracket/backtick/quote-quoted identifier on the
        SQL-file path mints a CLEAN external id (`external::dbo.users`), not the
        mangled `external::dbo].[users`. Node-id hygiene only: the statement
        unit's names-as-written output is UNCHANGED; two differently-quoted
        forms collapse onto the SAME external node (a correct collision, never a
        wrong bind); and an existing legitimate local bind is not regressed."""
        self._require_sql_parser()
        # Frozen names-as-written contract: the unit still emits the raw text.
        unit = self.mod.sql_statement_references("SELECT * FROM [dbo].[users];")
        self.assertEqual([r["name"] for r in unit["references"]], ["dbo].[users"])
        payload = self._build_file(
            "db/q.sql",
            "CREATE TABLE realtbl (id INT);\n"
            "SELECT * FROM [dbo].[users];\n"
            "SELECT * FROM `dbo`.`users`;\n"
            "SELECT * FROM realtbl;\n"
        )
        read_edges = {
            (e["target"], e.get("confidence"))
            for e in payload["edges"] if e["relation"] == "reads"
        }
        # Both quoting variants collapse to ONE clean external node.
        self.assertIn(("external::dbo.users", "EXTRACTED"), read_edges)
        self.assertNotIn("external::dbo].[users", {t for t, _ in read_edges})
        # No mangled residue anywhere in the read targets.
        for target, _ in read_edges:
            self.assertNotIn("]", target)
            self.assertNotIn("[", target)
            self.assertNotIn("`", target)
        # No-regress: the legitimate local bind still resolves in-project.
        self.assertIn(("db/q.sql::realtbl", "RECEIVER_RESOLVED"), read_edges)

    def test_sql_embedded_ddl_sniff_captures_truncate_alter_drop(self):
        """AC-5 / R5: the embedded-SQL sniff gate recognizes leading
        `TRUNCATE`/`ALTER`/`DROP`, so a schema-affecting embedded statement at a
        known Java sink is captured and bound as a `writes` mutation
        (analyze_statement already handles their write direction). A non-SQL
        string at the same sink still refuses (drops silently)."""
        self._require_sql_parser()
        if self.mod._ts_get_parser("java") is None:
            self.skipTest("tree-sitter java grammar unavailable")
        payload = self._build_files({
            "db/schema.sql": (
                "CREATE TABLE m_loan (id INT);\n"
                "CREATE TABLE m_client (id INT);\n"
                "CREATE TABLE m_old (id INT);\n"
            ),
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(JdbcTemplate jdbc) {\n"
                "    jdbc.update(\"TRUNCATE TABLE m_loan\");\n"
                "    jdbc.update(\"ALTER TABLE m_client ADD col INT\");\n"
                "    jdbc.update(\"DROP TABLE m_old\");\n"
                "    jdbc.update(\"frobnicate the wozzle\");\n"
                "  }\n"
                "}\n"
            ),
        })
        literal_writes = {
            (e["source"].split("::")[-1], e["target"].split("::")[-1])
            for e in payload["edges"]
            if e.get("confidence") == "LITERAL_DERIVED" and e["relation"] == "writes"
        }
        self.assertEqual(literal_writes, {
            ("Dao.run", "m_loan"),
            ("Dao.run", "m_client"),
            ("Dao.run", "m_old"),
        })
        # The non-SQL string never captured (no edge to a "frobnicate"/"wozzle"
        # external), and no reads leaked from these write-direction statements.
        all_literal_targets = {
            e["target"].split("::")[-1]
            for e in payload["edges"]
            if e.get("confidence") == "LITERAL_DERIVED"
        }
        self.assertNotIn("wozzle", all_literal_targets)
        self.assertNotIn("frobnicate", all_literal_targets)

    def test_sql_embedded_dirty_truncate_refused_clean_truncate_binds(self):
        """FIX 1 (1rrx5 delivery review, adversarial finding 1): a TRUNCATE-led
        embedded literal whose parse carries trailing garbage after the target
        table is refused BEFORE bind, so no confidently-wrong `writes` edge is
        minted against a real table. `jdbc.update("truncate events now")` sniffs
        as SQL and (unlike DELETE/UPDATE, which need a `from`/`set` connective)
        parses as a truncate of `events` + a sibling ERROR `now` — the flip.
        Clean `TRUNCATE TABLE events` and bare `TRUNCATE events` (no ERROR) must
        still bind their `writes` mutation."""
        self._require_sql_parser()
        if self.mod._ts_get_parser("java") is None:
            self.skipTest("tree-sitter java grammar unavailable")
        payload = self._build_files({
            "db/schema.sql": "CREATE TABLE events (id INT);\n",
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(JdbcTemplate jdbc) {\n"
                "    jdbc.update(\"truncate events now\");\n"      # dirty → refused
                "    jdbc.update(\"TRUNCATE TABLE events\");\n"    # clean → binds
                "    jdbc.update(\"TRUNCATE events\");\n"          # clean → binds
                "  }\n"
                "}\n"
            ),
        })
        literal_writes = {
            (e["source"].split("::")[-1], e["target"].split("::")[-1])
            for e in payload["edges"]
            if e.get("confidence") == "LITERAL_DERIVED" and e["relation"] == "writes"
        }
        # The clean forms bind (both collapse to the same source→table edge);
        # the dirty-truncate prose contributes no edge — no confidently-wrong
        # write against the real `events` table beyond the legitimate ones.
        self.assertEqual(literal_writes, {("Dao.run", "events")})
        # The trailing-garbage token never leaked as an external target either.
        all_literal_targets = {
            e["target"].split("::")[-1]
            for e in payload["edges"] if e.get("confidence") == "LITERAL_DERIVED"
        }
        self.assertNotIn("now", all_literal_targets)

    def test_sql_embedded_dirty_prose_delete_update_refused_dialect_binds(self):
        """AC-9 / R8 (1rrx5, post-delivery): generalize the clean-parse defense
        from the TRUNCATE arm (FIX 1) to the DELETE/UPDATE/INSERT arm of the SAME
        confidently-wrong class. Non-SQL prose that leads with a sniff keyword
        and carries a mandatory-clause connective mis-parses as SQL and would
        bind a real table at LITERAL_DERIVED:

          * `jdbc.update("delete the row from cache")` parses as a DELETE of
            `cache` whose interior `the row` is an ERROR node BEFORE the `from`
            target — the FLIP (would-be `writes cache`, refused).
          * `"update the config from source"` mints no reference at all (a second
            layer of safety) — no edge.

        Valid trailing dialect tree-sitter-sql leaves an ERROR only AFTER the
        target (or none) and MUST still capture + bind:

          * `DELETE FROM t RETURNING id` (RETURNING) — `writes t`.
          * `INSERT INTO t VALUES (1) ON CONFLICT DO NOTHING` (ON CONFLICT) —
            `writes t`.

        And a clean DELETE at the same sink must NOT regress:

          * `DELETE FROM sessions WHERE id = ?` — `writes sessions`.

        `cache`/`config`/`source` exist as candidate targets so the assertions
        prove the GATE (not a missing table) is what suppresses the prose edges.
        """
        self._require_sql_parser()
        if self.mod._ts_get_parser("java") is None:
            self.skipTest("tree-sitter java grammar unavailable")
        payload = self._build_files({
            "db/schema.sql": (
                "CREATE TABLE cache (id INT);\n"
                "CREATE TABLE config (id INT);\n"
                "CREATE TABLE source (id INT);\n"
                "CREATE TABLE sessions (id INT);\n"
                "CREATE TABLE t (id INT);\n"
            ),
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(JdbcTemplate jdbc) {\n"
                "    jdbc.update(\"delete the row from cache\");\n"            # prose → refused
                "    jdbc.update(\"update the config from source\");\n"       # prose → no ref
                "    jdbc.update(\"DELETE FROM t RETURNING id\");\n"          # dialect → binds
                "    jdbc.update(\"INSERT INTO t VALUES (1) ON CONFLICT DO NOTHING\");\n"  # dialect → binds
                "    jdbc.update(\"DELETE FROM sessions WHERE id = ?\");\n"   # clean → binds
                "  }\n"
                "}\n"
            ),
        })
        literal_writes = {
            (e["source"].split("::")[-1], e["target"].split("::")[-1])
            for e in payload["edges"]
            if e.get("confidence") == "LITERAL_DERIVED" and e["relation"] == "writes"
        }
        # Valid dialect + clean bind; prose contributes NOTHING. `t` collapses
        # the RETURNING and ON CONFLICT statements onto one edge.
        self.assertEqual(literal_writes, {
            ("Dao.run", "t"),
            ("Dao.run", "sessions"),
        })
        # The interior-ERROR flip: `cache` exists but the delete-prose is refused,
        # so no confidently-wrong `writes cache`. `config`/`source` never bind
        # either (update-prose mints no reference).
        all_literal_targets = {
            e["target"].split("::")[-1]
            for e in payload["edges"] if e.get("confidence") == "LITERAL_DERIVED"
        }
        self.assertNotIn("cache", all_literal_targets)
        self.assertNotIn("config", all_literal_targets)
        self.assertNotIn("source", all_literal_targets)

    def test_sql_embedded_has_interior_error_discriminator(self):
        """AC-9 / R8: unit-level pin of the interior-vs-trailing ERROR
        discriminator. Prose with a mandatory-clause connective carries an ERROR
        BEFORE its first table reference (interior → refuse); valid trailing
        dialect the grammar does not model leaves the ERROR AFTER the target, or
        none at all (trailing/clean → keep)."""
        self._require_sql_parser()
        f = self.mod._sql_embedded_has_interior_error
        # Interior ERROR (prose): the recovered reference is coincidental.
        self.assertTrue(f("delete the row from cache"))
        self.assertTrue(f("delete this from that"))
        # Trailing dialect / clean: kept (unmodeled USING tail is AFTER target).
        self.assertFalse(f("DELETE FROM t RETURNING id"))
        self.assertFalse(f("INSERT INTO t VALUES (1) ON CONFLICT DO NOTHING"))
        self.assertFalse(f("UPDATE t SET x = 1 RETURNING x"))
        self.assertFalse(f("DELETE FROM t USING src WHERE t.id = src.id"))
        self.assertFalse(f("DELETE FROM cache WHERE id = ?"))
        self.assertFalse(f("INSERT INTO t VALUES (1)"))

    def test_sql_declare_rowtype_and_type_anchor_table_preserved(self):
        """FIX 2 (1rrx5 delivery review, adversarial finding 2): a PL/pgSQL
        `DECLARE r some_table%ROWTYPE` / `DECLARE v other_table.col%TYPE`
        anchors a GENUINE table dependency — the `%ROWTYPE`/`%TYPE` attribute
        types the variable off that table's row/column. R3's blanket
        `function_declaration` object_reference skip regressed these (their
        object_reference is structurally identical to the `record` phantom R3
        drops; the `%…` parses as an ERROR sibling). The refinement KEEPS the
        object_reference when a `%ROWTYPE`/`%TYPE` ERROR sibling is present, and
        still SKIPS a bare type name (`record`, custom domain) and leaves a
        builtin (`integer`) clean + the default-value read preserved."""
        self._require_sql_parser()
        unit = self.mod.sql_statement_references(
            "CREATE FUNCTION f() RETURNS void AS $$\n"
            "DECLARE\n"
            "  r some_table%ROWTYPE;\n"
            "  v other_table.col%TYPE;\n"
            "  q record;\n"
            "  c custom_domain;\n"
            "  n integer;\n"
            "  x int := (SELECT id FROM defaults_tbl);\n"
            "BEGIN\n"
            "  SELECT 1 FROM body_tbl;\n"
            "END;\n"
            "$$ LANGUAGE plpgsql;\n"
        )
        refs = {(r["name"], r["direction"]) for r in unit["references"]}
        # %ROWTYPE / %TYPE anchors preserved (the recall regression, restored);
        # default-value + body reads preserved; bare/builtin type names absent.
        self.assertEqual(refs, {
            ("some_table", "read"),
            ("other_table.col", "read"),
            ("defaults_tbl", "read"),
            ("body_tbl", "read"),
        })
        ref_names = {r["name"] for r in unit["references"]}
        self.assertNotIn("record", ref_names)
        self.assertNotIn("custom_domain", ref_names)
        self.assertNotIn("integer", ref_names)

    def test_sql_routine_body_definition_drop_is_unconditional(self):
        """AC-6 / R6a: the routine body-definition drop is UNCONDITIONAL, so
        the "routine bodies never define schema objects at module scope"
        invariant is total. An unnamed-but-parseable `CREATE FUNCTION ()
        RETURNS integer …` (empty name leaves routine_name None; a builtin
        return type parses as a non-object_reference node) previously leaked its
        in-body `CREATE TABLE scratch` to module scope because the drop was
        gated on a parsed routine name. Flip: the in-body definition is now
        dropped; a NAMED routine still keeps its own definition."""
        self._require_sql_parser()
        unnamed = (
            "CREATE OR REPLACE FUNCTION () RETURNS integer AS $$\n"
            "BEGIN\n"
            "  CREATE TABLE scratch (id INT);\n"
            "  RETURN 1;\n"
            "END;\n"
            "$$ LANGUAGE plpgsql;\n"
        )
        unit = self.mod.sql_statement_references(unnamed)
        self.assertEqual(
            [d["name"] for d in unit["definitions"]], [],
            "an unnamed-but-parseable routine body must not define at module scope",
        )
        # A named routine still records ITS OWN definition; only the in-body
        # CREATE is dropped.
        named = self.mod.sql_statement_references(
            "CREATE FUNCTION mk() RETURNS void AS $$\n"
            "BEGIN\n  CREATE TABLE scratch (id INT);\nEND;\n"
            "$$ LANGUAGE plpgsql;\n"
        )
        self.assertEqual(
            [(d["name"], d["sql_kind"]) for d in named["definitions"]],
            [("mk", "function")],
        )

    def test_sql_hot_data_layer_diagnostic_surfaces_high_indegree_node(self):
        """AC-7 / R7: the clustering-asymmetry measurement surfaces a
        data-layer node (`sql_kind` table/view) with a high incoming
        `writes`/`maps_to` in-degree, reporting the node and its in-degree — the
        evidence for the writes/maps_to clustering-exclusion decision. A
        below-threshold node is NOT surfaced; a hot node reached only by
        `reads` (which clustering already excludes) is NOT surfaced. Read-only:
        it changes no edge or community."""
        threshold = self.mod._SQL_HOT_DATA_INDEGREE_THRESHOLD
        n = threshold + 2
        nodes = [{"id": "db/schema.sql::audit_log", "kind": "class", "sql_kind": "table"}]
        nodes.append({"id": "db/schema.sql::rare_tbl", "kind": "class", "sql_kind": "table"})
        nodes.append({"id": "db/schema.sql::report_view", "kind": "class", "sql_kind": "view"})
        edges = []
        # N routines write audit_log (above threshold via writes + maps_to mix).
        for i in range(n):
            rel = "writes" if i % 2 == 0 else "maps_to"
            edges.append({"source": f"src/R{i}.sql::proc{i}", "target": "db/schema.sql::audit_log", "relation": rel})
        # rare_tbl written by only 2 routines (below threshold).
        edges.append({"source": "src/A.sql::a", "target": "db/schema.sql::rare_tbl", "relation": "writes"})
        edges.append({"source": "src/B.sql::b", "target": "db/schema.sql::rare_tbl", "relation": "writes"})
        # report_view reached only by reads (excluded relation) — never surfaced.
        for i in range(n):
            edges.append({"source": f"src/Q{i}.sql::q{i}", "target": "db/schema.sql::report_view", "relation": "reads"})
        payload = {"nodes": nodes, "edges": edges}
        hot = self.mod.sql_hot_data_layer_nodes(payload)
        self.assertEqual(hot, [
            {"id": "db/schema.sql::audit_log", "sql_kind": "table", "in_degree": n},
        ])
        surfaced = {h["id"] for h in hot}
        self.assertNotIn("db/schema.sql::rare_tbl", surfaced)
        self.assertNotIn("db/schema.sql::report_view", surfaced)

    def test_doc_to_doc_link_produces_edge(self):
        wave = self.root / "docs" / "wave.md"
        change = self.root / "docs" / "change.md"
        wave.parent.mkdir(parents=True, exist_ok=True)
        wave.write_text("[My Change](change.md)\n", encoding="utf-8")
        change.write_text("Change details.\n", encoding="utf-8")
        payload = self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=[wave, change],
            current_file_meta={
                "docs/wave.md": {"hash": "wave-hash"},
                "docs/change.md": {"hash": "change-hash"},
            },
            changed={"docs/wave.md", "docs/change.md"},
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )
        relations = {edge["relation"] for edge in payload["edges"]}
        self.assertIn("doc_references_doc", relations)
        link_edges = [e for e in payload["edges"] if e["relation"] == "doc_references_doc"]
        self.assertTrue(
            any(e["source"] == "docs/wave.md" and e["target"] == "docs/change.md" for e in link_edges)
        )

    def test_prose_symbol_not_matched(self):
        payload = self._build(
            "import os\n\n\ndef process():\n    return os.path.join('a', 'b')\n",
            "The process function is described here without backticks.\n",
        )
        relations = {edge["relation"] for edge in payload["edges"]}
        self.assertNotIn("doc_references_code", relations)

    def _index_dir(self) -> Path:
        return self.root / ".wavefoundry" / "index"

    def _run(
        self,
        present: dict[str, str],
        *,
        changed: set[str],
        removed: set[str],
        layer: str = "project",
    ) -> dict:
        paths = []
        meta = {}
        for rel, source in present.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(source, encoding="utf-8")
            paths.append(p)
            meta[rel.replace("\\", "/")] = {"hash": source}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self._index_dir(),
            layer=layer,
            files=paths,
            current_file_meta=meta,
            changed=changed,
            removed=removed,
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def test_deleting_referenced_code_file_prunes_unchanged_doc_edges(self):
        code = "def process():\n    return 1\n"
        doc = "Call `process` here.\n"
        first = self._run(
            {"src/tools.py": code, "docs/guide.md": doc},
            changed={"src/tools.py", "docs/guide.md"},
            removed=set(),
        )
        self.assertIn("doc_references_code", {e["relation"] for e in first["edges"]})
        # Delete the code file; the referring doc is unchanged.
        (self.root / "src" / "tools.py").unlink()
        payload = self._run({"docs/guide.md": doc}, changed=set(), removed={"src/tools.py"})
        self.assertNotIn("doc_references_code", {e["relation"] for e in payload["edges"]})
        self.assertNotIn("src/tools.py::process", {n["id"] for n in payload["nodes"]})
        self.assertFalse(
            any(str(e["target"]).startswith("src/tools.py") for e in payload["edges"])
        )

    def test_renaming_code_file_prunes_stale_old_path_edges(self):
        code = "def process():\n    return 1\n"
        doc = "Call `process` here.\n"
        self._run(
            {"src/old.py": code, "docs/guide.md": doc},
            changed={"src/old.py", "docs/guide.md"},
            removed=set(),
        )
        (self.root / "src" / "old.py").unlink()
        payload = self._run(
            {"src/new.py": code, "docs/guide.md": doc},
            changed={"src/new.py"},
            removed={"src/old.py"},
        )
        node_ids = {n["id"] for n in payload["nodes"]}
        self.assertNotIn("src/old.py::process", node_ids)
        self.assertIn("src/new.py::process", node_ids)
        self.assertFalse(
            any(str(e["target"]).startswith("src/old.py") for e in payload["edges"])
        )

    def test_doc_to_code_edges_use_ambiguous_confidence(self):
        payload = self._build(
            "import os\n\n\ndef process():\n    return os.path.join('a', 'b')\n",
            "Call `process` from the guide.\n",
        )
        doc_edges = [e for e in payload["edges"] if e["relation"] == "doc_references_code"]
        self.assertTrue(doc_edges)
        self.assertTrue(all(e["confidence"] == "AMBIGUOUS" for e in doc_edges))

    def test_doc_match_requires_full_hyphenated_name_not_subtoken(self):
        payload = self._run(
            {
                "src/context.py": "def build_context():\n    return 1\n",
                "docs/guide.md": "Promote lessons to `docs/references/project-context-memory.md`.\n",
            },
            changed={"src/context.py", "docs/guide.md"},
            removed=set(),
        )
        doc_edges = [e for e in payload["edges"] if e["relation"] == "doc_references_code"]
        self.assertFalse(
            any(
                e["target"] == "src/context.py" and e.get("evidence") == "context"
                for e in doc_edges
            ),
            "hyphenated path must not match the context.py module via subtoken 'context'",
        )

    def test_docs_json_files_indexed_as_code_with_top_level_keys(self):
        payload = self._run(
            {
                "docs/workflow-config.json": json.dumps(
                    {"factor_review_policy": {"findings_advisory": True}}
                ),
            },
            changed={"docs/workflow-config.json"},
            removed=set(),
        )
        node_ids = {node["id"] for node in payload["nodes"]}
        self.assertIn("docs/workflow-config.json", node_ids)
        self.assertIn("docs/workflow-config.json::factor_review_policy", node_ids)
        # Wave 1p9q2: per-file records live in the SQLite state store.
        state, store = open_graph_state(
            self.mod, self.root / ".wavefoundry" / "index")
        try:
            record = store.get_record("docs/workflow-config.json")
        finally:
            state.close()
        self.assertEqual(record["artifact"]["kind"], "code")

    def test_doc_references_workflow_config_key_by_full_name(self):
        payload = self._run(
            {
                "docs/workflow-config.json": json.dumps(
                    {"factor_review_policy": {"findings_advisory": True}}
                ),
                "docs/agents/factor-03-config.md": (
                    "Policy per `docs/workflow-config.json` "
                    "`factor_review_policy.findings_advisory: true`.\n"
                ),
            },
            changed={"docs/workflow-config.json", "docs/agents/factor-03-config.md"},
            removed=set(),
        )
        doc_edges = [
            e for e in payload["edges"]
            if e["relation"] == "doc_references_code"
            and e["source"] == "docs/agents/factor-03-config.md"
            and e["target"] == "docs/workflow-config.json::factor_review_policy"
        ]
        self.assertTrue(doc_edges)
        self.assertEqual(doc_edges[0].get("evidence"), "factor_review_policy")

    def test_doc_file_stem_reference_links_module_only(self):
        payload = self._run(
            {
                "src/tools.py": "def alpha():\n    return 1\n\ndef beta():\n    return 2\n",
                "docs/guide.md": "See `src/tools.py` for helpers.\n",
            },
            changed={"src/tools.py", "docs/guide.md"},
            removed=set(),
        )
        doc_edges = [
            e for e in payload["edges"]
            if e["relation"] == "doc_references_code" and e["source"] == "docs/guide.md"
        ]
        targets = {e["target"] for e in doc_edges}
        self.assertIn("src/tools.py", targets)
        self.assertNotIn("src/tools.py::alpha", targets)
        self.assertNotIn("src/tools.py::beta", targets)
        self.assertEqual(len(doc_edges), 1)

    def test_doc_symbol_reference_still_links_defined_function(self):
        payload = self._build(
            "def process():\n    return 1\n",
            "Call `process` from the guide.\n",
        )
        doc_edges = [e for e in payload["edges"] if e["relation"] == "doc_references_code"]
        self.assertEqual(
            {e["target"] for e in doc_edges},
            {"src/tools.py::process"},
        )

    def test_builder_version_bump_reextracts_full_corpus(self):
        a = "def alpha():\n    return 1\n"
        b = "def beta():\n    return 2\n"
        self._run(
            {"src/a.py": a, "src/b.py": b},
            changed={"src/a.py", "src/b.py"},
            removed=set(),
        )
        original = self.mod.GRAPH_BUILDER_VERSION
        self.mod.GRAPH_BUILDER_VERSION = str(int(original) + 1)
        try:
            payload = self._run({"src/a.py": a, "src/b.py": b}, changed={"src/a.py"}, removed=set())
        finally:
            self.mod.GRAPH_BUILDER_VERSION = original
        node_ids = {n["id"] for n in payload["nodes"]}
        self.assertIn("src/a.py::alpha", node_ids)
        # Empty graph state after a builder bump must re-extract every file in the corpus,
        # not only the indexer "changed" set (which may be a single doc from the hook).
        self.assertIn("src/b.py::beta", node_ids)

    def test_framework_graph_layer_rejected(self):
        # Wave 1p4ww: single project graph — the framework graph layer was removed.
        with self.assertRaises(ValueError):
            self._run(
                {"src/tools.py": "def process():\n    return 1\n"},
                changed={"src/tools.py"},
                removed=set(),
                layer="framework",
            )

    def test_tree_sitter_config_files_get_symbol_nodes(self):
        if getattr(self.mod, "_ts_get_parser", lambda *_: None)("yaml") is None:
            self.skipTest("tree-sitter yaml grammar unavailable")
        payload = self._build_file(
            "config/workflow.yaml",
            """
            workflow:
              name: graph-build
              steps:
                - run: update-indexes
            """.strip(),
        )
        node_ids = {node["id"] for node in payload["nodes"]}
        self.assertTrue(any("workflow" in node_id for node_id in node_ids))
        self.assertTrue(any("name" in node_id or "steps" in node_id for node_id in node_ids))

    def test_doc_json_fence_config_keys_do_not_create_code_edges(self):
        payload = self._run(
            {
                "docs/workflow-config.json": json.dumps({"dashboard": {"enabled": True}}),
                ".wavefoundry/framework/scripts/dashboard_lib.py": (
                    "def collect_waves():\n    return []\n\n"
                    "def collect_agents():\n    return []\n"
                ),
                "docs/adapter.md": (
                    "```json\n"
                    '{\n  "dashboard": {\n    "enabled": true,\n    "auto_index": true\n  }\n}\n'
                    "```\n\n"
                    "| Reader | Function |\n|---|---|\n| Waves | `collect_waves` |\n"
                ),
            },
            changed={
                "docs/workflow-config.json",
                ".wavefoundry/framework/scripts/dashboard_lib.py",
                "docs/adapter.md",
            },
            removed=set(),
        )
        code_edges = [
            e for e in payload["edges"]
            if e["source"] == "docs/adapter.md" and e["relation"] == "doc_references_code"
        ]
        targets = {e["target"] for e in code_edges}
        self.assertIn(".wavefoundry/framework/scripts/dashboard_lib.py::collect_waves", targets)
        self.assertFalse(any(e.get("evidence") == "enabled" for e in code_edges))
        self.assertFalse(any("::enabled" in t or t.endswith("::dashboard") for t in targets))

    def test_doc_backtick_path_creates_doc_reference(self):
        payload = self._run(
            {
                "docs/a.md": "See `.wavefoundry/framework/scripts/dashboard_lib.py`.\n",
                ".wavefoundry/framework/scripts/dashboard_lib.py": "def helper():\n    return 1\n",
            },
            changed={"docs/a.md", ".wavefoundry/framework/scripts/dashboard_lib.py"},
            removed=set(),
        )
        doc_edges = [
            e for e in payload["edges"]
            if e["source"] == "docs/a.md" and e["relation"] == "doc_references_doc"
        ]
        self.assertEqual(
            {e["target"] for e in doc_edges},
            {".wavefoundry/framework/scripts/dashboard_lib.py"},
        )

    def test_doc_named_reader_gets_extracted_confidence(self):
        payload = self._run(
            {
                ".wavefoundry/framework/scripts/dashboard_lib.py": "def collect_dashboard_snapshot():\n    return {}\n",
                "docs/adapter.md": "Snapshot via `collect_dashboard_snapshot`.\n",
            },
            changed={
                ".wavefoundry/framework/scripts/dashboard_lib.py",
                "docs/adapter.md",
            },
            removed=set(),
        )
        edges = [
            e for e in payload["edges"]
            if e["source"] == "docs/adapter.md" and e["relation"] == "doc_references_code"
        ]
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0].get("confidence"), "EXTRACTED")


class GraphDependencyInjectionTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict[str, str]) -> dict:
        paths = []
        meta = {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta.keys()),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def test_spring_three_file_di_resolution(self):
        payload = self._build(
            {
                "src/AppConfig.java": """
                @Configuration
                public class AppConfig {
                    @Bean
                    public IFooService fooService() { return new FooService(); }
                }
                """.strip(),
                "src/FooService.java": """
                @Service
                public class FooService implements IFooService {}
                """.strip(),
                "src/BarController.java": """
                @RestController
                public class BarController {
                    public BarController(IFooService fooService) {}
                }
                """.strip(),
            }
        )
        relations = {edge["relation"] for edge in payload["edges"]}
        self.assertIn("binds", relations)
        self.assertIn("injects", relations)

    def test_dotnet_registration_and_injection(self):
        payload = self._build(
            {
                "src/Startup.cs": """
                public class Startup {
                    public void ConfigureServices(IServiceCollection services) {
                        services.AddScoped<IFoo, Foo>();
                    }
                }
                """.strip(),
                "src/Foo.cs": "public class Foo : IFoo {}",
                "src/Consumer.cs": """
                public class Consumer {
                    public Consumer(IFoo foo) {}
                }
                """.strip(),
            }
        )
        relations = {edge["relation"] for edge in payload["edges"]}
        self.assertIn("binds", relations)
        self.assertIn("injects", relations)

    def test_no_di_signals_for_plain_python(self):
        payload = self._build({"src/plain.py": "def run():\n    return 1\n"})
        relations = {edge["relation"] for edge in payload["edges"]}
        self.assertNotIn("binds", relations)
        self.assertNotIn("injects", relations)

    # --- Wave 1p9q7: AST-anchored Python/TS DI ---------------------------

    def _di_edges(self, payload) -> list[tuple[str, str, str]]:
        return sorted(
            (edge["relation"], edge["source"], edge["target"])
            for edge in payload["edges"]
            if edge["relation"] in ("binds", "injects")
        )

    def test_python_fastapi_depends_exact_set(self):
        # AC-1: Depends(ref) defaults + Annotated[...] form emit injects to the
        # resolved callable (same-file and cross-file); bare Depends() emits
        # nothing. Exact set — zero extras.
        payload = self._build({
            "src/deps.py": "def get_session():\n    return 1\n",
            "src/routes.py": (
                "from fastapi import Depends\n"
                "from typing import Annotated\n"
                "from .deps import get_session\n"
                "def get_current_user():\n    return 'u'\n"
                "def list_items(user = Depends(get_current_user), db = Depends(get_session)):\n"
                "    return user\n"
                "def show(x: Annotated[str, Depends(get_current_user)] = None):\n    return x\n"
                "def nodep(y = Depends()):\n    return y\n"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [
                ("injects", "src/routes.py::list_items", "src/deps.py::get_session"),
                ("injects", "src/routes.py::list_items", "src/routes.py::get_current_user"),
                ("injects", "src/routes.py::show", "src/routes.py::get_current_user"),
            ],
        )

    def test_python_depends_alias_recognized(self):
        # AC-1: `from fastapi import Depends as D` is recognized via the import
        # origin, not the local spelling.
        payload = self._build({
            "src/a.py": (
                "from fastapi import Depends as D\n"
                "def prov():\n    return 1\n"
                "def handler(x = D(prov)):\n    return x\n"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [("injects", "src/a.py::handler", "src/a.py::prov")],
        )

    def test_python_depends_impostor_refused(self):
        # AC-1: a same-named non-FastAPI `Depends` (local def or foreign import)
        # is refused (negative origin check).
        payload = self._build({
            "src/local.py": (
                "def Depends(x):\n    return x\n"
                "def prov():\n    return 1\n"
                "def handler(a = Depends(prov)):\n    return a\n"
            ),
            "src/foreign.py": (
                "from other.di import Depends\n"
                "def prov():\n    return 1\n"
                "def handler(a = Depends(prov)):\n    return a\n"
            ),
        })
        self.assertEqual(self._di_edges(payload), [])

    def test_python_depends_ambiguous_stays_external(self):
        # AC-1: an ambiguous provider (two project definitions) never guesses.
        payload = self._build({
            "src/d1.py": "def shared():\n    return 1\n",
            "src/d2.py": "def shared():\n    return 2\n",
            "src/use.py": (
                "from fastapi import Depends\n"
                "def handler(a = Depends(shared)):\n    return a\n"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [("injects", "src/use.py::handler", "external::shared")],
        )

    def test_ts_nestjs_injectable_inject_module_exact_set(self):
        # AC-2: @Injectable constructor params (class type), @Inject(TOKEN)
        # (identifier + string), @Module provider objects. Exact set; a string
        # token and a primitive param never emit a resolved-class edge.
        payload = self._build({
            "src/user.service.ts": (
                "import { Injectable, Inject } from '@nestjs/common';\n"
                "@Injectable()\n"
                "export class UserService {\n"
                "  constructor(private repo: UserRepository, @Inject('CONFIG') cfg: any, "
                "@Inject(LoggerToken) log: any, private name: string) {}\n"
                "}\n"
                "export class UserRepository {}\n"
                "export class LoggerToken {}\n"
            ),
            "src/app.module.ts": (
                "import { Module } from '@nestjs/common';\n"
                "@Module({ providers: [UserService, { provide: DBToken, useClass: PgDb }] })\n"
                "export class AppModule {}\n"
                "export class PgDb {}\n"
                "export class DBToken {}\n"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [
                ("binds", "src/app.module.ts::DBToken", "src/app.module.ts::PgDb"),
                ("injects", "src/user.service.ts::UserService", "external::CONFIG"),
                ("injects", "src/user.service.ts::UserService", "src/user.service.ts::LoggerToken"),
                ("injects", "src/user.service.ts::UserService", "src/user.service.ts::UserRepository"),
            ],
        )

    def test_ts_inversify_alias_recognized_and_bind(self):
        # AC-2 (origin-check symmetry): `Inject as I` and lowercase `injectable`
        # from inversify are recognized; `bind(X).to(Y)` emits binds (positive
        # gate: inversify import present).
        payload = self._build({
            "src/ninja.ts": (
                "import { Container, injectable, Inject as I } from 'inversify';\n"
                "@injectable()\n"
                "export class Ninja {\n"
                "  constructor(@I(WeaponToken) w: any) {}\n"
                "}\n"
                "export class WeaponToken {}\n"
                "const c = new Container();\n"
                "c.bind(Sword).to(Katana);\n"
                "export class Sword {}\n"
                "export class Katana {}\n"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [
                ("binds", "src/ninja.ts::Sword", "src/ninja.ts::Katana"),
                ("injects", "src/ninja.ts::Ninja", "src/ninja.ts::WeaponToken"),
            ],
        )

    def test_ts_inject_impostor_and_bind_without_import_refused(self):
        # AC-2 (origin-check symmetry): a same-named user-defined `@Inject` is
        # refused (negative check → falls to the type annotation, here a
        # primitive → no edge), and `bind().to()` without an inversify import is
        # refused (positive check on the generic `bind` name).
        payload = self._build({
            "src/impostor.ts": (
                "import { Injectable } from '@nestjs/common';\n"
                "function Inject(t: any) { return (a: any, b: any, c: any) => {}; }\n"
                "@Injectable()\n"
                "export class ImpostorSvc {\n"
                "  constructor(@Inject(SecretToken) a: any) {}\n"
                "}\n"
                "export class SecretToken {}\n"
            ),
            "src/no_inversify.ts": (
                "function bind(x: any) { return { to(y: any) {} }; }\n"
                "bind(A).to(B);\n"
            ),
        })
        self.assertEqual(self._di_edges(payload), [])

    def test_ts_binds_ambiguous_useclass_twin_stays_external(self):
        # Wave 1p9q8: two same-name `PgDb` classes in different files → a
        # `useClass: PgDb` binds endpoint is AMBIGUOUS and must refuse to
        # `external::PgDb` rather than arbitrarily picking one twin (the token
        # `DBToken` is unique and still resolves). Faithful unique-candidate
        # discipline, mirroring the injects path.
        payload = self._build({
            "src/a.ts": "export class PgDb {}\n",
            "src/b.ts": "export class PgDb {}\n",
            "src/app.module.ts": (
                "import { Module } from '@nestjs/common';\n"
                "@Module({ providers: [{ provide: DBToken, useClass: PgDb }] })\n"
                "export class AppModule {}\n"
                "export class DBToken {}\n"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [("binds", "src/app.module.ts::DBToken", "external::PgDb")],
        )

    def test_ts_inversify_binds_ambiguous_impl_twin_stays_external(self):
        # Wave 1p9q8: same discipline for the Inversify `bind(Token).to(PgDb)`
        # form — an ambiguous impl twin refuses to `external::PgDb`.
        payload = self._build({
            "src/a.ts": "export class PgDb {}\n",
            "src/b.ts": "export class PgDb {}\n",
            "src/wire.ts": (
                "import { Container } from 'inversify';\n"
                "const c = new Container();\n"
                "c.bind(DBToken).to(PgDb);\n"
                "export class DBToken {}\n"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [("binds", "src/wire.ts::DBToken", "external::PgDb")],
        )

    def test_di_ast_anchoring_ignores_strings_and_comments(self):
        # AC-3: idiom text inside strings/comments produces no edges (the regex
        # failure mode AST anchoring exists to defeat).
        payload = self._build({
            "src/strings.py": (
                "from fastapi import Depends\n"
                "def prov():\n    return 1\n"
                "# db = Depends(prov) in a comment\n"
                "def handler():\n"
                "    s = 'x = Depends(prov)'\n"
                "    return s\n"
            ),
            "src/strings.ts": (
                "// @Injectable() class Fake { constructor(x: Real) {} }\n"
                "const marker = '@Injectable class Q { constructor(y: Real) {} }';\n"
                "export class Real {}\n"
            ),
        })
        self.assertEqual(self._di_edges(payload), [])

    def test_di_signals_java_and_python_coexist(self):
        # Collect-side merge (wave 1p9q7): AST-anchored Python signals and
        # text-based Java signals both survive into the resolved edge set.
        payload = self._build({
            "src/FooService.java": "@Service\npublic class FooService implements IFooService {}",
            "src/BarController.java": (
                "@RestController\npublic class BarController {\n"
                "    public BarController(IFooService fooService) {}\n}"
            ),
            "src/routes.py": (
                "from fastapi import Depends\n"
                "def get_user():\n    return 'u'\n"
                "def handler(u = Depends(get_user)):\n    return u\n"
            ),
        })
        edges = self._di_edges(payload)
        self.assertIn(("injects", "src/routes.py::handler", "src/routes.py::get_user"), edges)
        self.assertIn(("binds", "src/FooService.java::IFooService", "src/FooService.java"), edges)
        self.assertIn(("injects", "src/BarController.java", "src/FooService.java"), edges)

    def test_jvm_di_edge_set_unchanged_by_python_ts_expansion(self):
        # AC-5: the shipped JVM DI extraction is byte-identical — the exact edge
        # set is pinned so a shared-code regression is caught.
        payload = self._build({
            "src/AppConfig.java": (
                "@Configuration\npublic class AppConfig {\n"
                "    @Bean\n    public IFooService fooService() { return new FooService(); }\n}"
            ),
            "src/FooService.java": "@Service\npublic class FooService implements IFooService {}",
            "src/BarController.java": (
                "@RestController\npublic class BarController {\n"
                "    public BarController(IFooService fooService) {}\n}"
            ),
        })
        self.assertEqual(
            self._di_edges(payload),
            [
                ("binds", "src/AppConfig.java::IFooService", "src/FooService.java"),
                ("injects", "src/BarController.java", "src/AppConfig.java::IFooService"),
            ],
        )


class CrossFileResolutionTests(unittest.TestCase):
    """Regression tests for wave 130ol: cross-file symbol resolution +
    keyword/builtin filtering + ambiguity safety in the graph extractor."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict[str, str]) -> dict:
        paths = []
        meta = {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta.keys()),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _calls_edges(self, payload: dict) -> list[dict]:
        return [e for e in payload["edges"] if e.get("relation") == "calls"]

    # AC-7: Python cross-file resolution. Two files: a.py defines foo(),
    # b.py calls foo() — the merged graph must contain
    # `src/b.py::caller → src/a.py::foo`, not `… → external::foo`.
    def test_python_cross_file_call_resolves_to_project_node(self):
        payload = self._build({
            "src/a.py": "def foo():\n    return 42\n",
            "src/b.py": "from src.a import foo\n\n\ndef caller():\n    return foo()\n",
        })
        calls = self._calls_edges(payload)
        targets_to_foo = [
            e["target"] for e in calls
            if e.get("source", "").endswith("::caller")
        ]
        # The resolved target should be the project node, not external::foo.
        self.assertIn("src/a.py::foo", targets_to_foo,
                      f"Expected cross-file resolution to src/a.py::foo; got {targets_to_foo}")
        for tgt in targets_to_foo:
            self.assertFalse(
                tgt == "external::foo",
                f"Cross-file call should NOT remain external::foo: {targets_to_foo}",
            )

    # AC-9: Ambiguity safety net. Two files each defining `helper`, called
    # from a third — the call must stay external::helper because the simple
    # name is ambiguous across project nodes.
    def test_ambiguous_simple_name_stays_external(self):
        payload = self._build({
            "src/a.py": "def helper():\n    return 1\n",
            "src/b.py": "def helper():\n    return 2\n",
            "src/c.py": "def use():\n    return helper()\n",
        })
        calls = self._calls_edges(payload)
        targets = [
            e["target"] for e in calls
            if e.get("source", "").endswith("::use")
        ]
        # Conservative behavior: don't silently pick one of the two.
        for tgt in targets:
            self.assertNotEqual(tgt, "src/a.py::helper",
                                "Ambiguous name must not silently resolve to a.py::helper")
            self.assertNotEqual(tgt, "src/b.py::helper",
                                "Ambiguous name must not silently resolve to b.py::helper")

    # AC-1a: Builtin denylist. Even though we define a project class
    # `len` (silly but possible), calls to `len()` from other files must
    # stay external::len — the call is overwhelmingly to the Python builtin.
    def test_builtin_denylist_blocks_resolution_for_python_len(self):
        payload = self._build({
            "src/weird.py": "class len:\n    pass\n",
            "src/use.py": "def f():\n    return len([1, 2, 3])\n",
        })
        calls = self._calls_edges(payload)
        for edge in calls:
            if edge.get("source", "").endswith("::f"):
                # Should remain external (denylist blocks the rewrite).
                self.assertEqual(
                    edge.get("target"), "external::len",
                    f"Builtin len() should stay external; got {edge.get('target')}",
                )

    # AC-1: Conservative resolution skips dotted external targets even when
    # bare simple-name matches exist. `pathlib.Path` stays external even if
    # a project file defines a class `Path` (with dot resolution gated by
    # the qualified-suffix check + denylist).
    def test_dotted_external_target_stays_external(self):
        payload = self._build({
            "src/myclass.py": "class Path:\n    pass\n",
            "src/use.py": "from pathlib import Path as _P\n\n\ndef f():\n    return _P('/tmp')\n",
        })
        # We expect either external::pathlib.Path (if the dotted form is
        # captured) or external::Path/_P — but never src/myclass.py::Path.
        calls = self._calls_edges(payload)
        for edge in calls:
            tgt = edge.get("target", "")
            if edge.get("source", "").endswith("::f"):
                self.assertNotEqual(
                    tgt, "src/myclass.py::Path",
                    "pathlib.Path() must not resolve to a project Path class",
                )

    # AC-8: Tree-sitter cross-file path. Go is the test target because
    # tree_sitter_go ships with framework deps and has stable call_expression
    # grammar.
    def test_go_cross_file_call_resolves_to_project_node(self):
        try:
            import tree_sitter_go  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_go not available in test env")
        payload = self._build({
            "pkg/a.go": "package pkg\n\nfunc Foo() int {\n    return 1\n}\n",
            "pkg/b.go": "package pkg\n\nfunc Bar() int {\n    return Foo()\n}\n",
        })
        calls = self._calls_edges(payload)
        bar_targets = [
            e["target"] for e in calls
            if "::Bar" in str(e.get("source", ""))
        ]
        self.assertTrue(
            any(t == "pkg/a.go::Foo" for t in bar_targets),
            f"Expected Bar→pkg/a.go::Foo resolution; got {bar_targets}",
        )
        # Go keywords/builtins must not appear as external::* call targets.
        all_targets = {str(e.get("target", "")) for e in calls}
        forbidden_keywords = {
            "external::if", "external::for", "external::range",
            "external::var", "external::const", "external::func",
            "external::package", "external::import", "external::return",
        }
        leaked = forbidden_keywords & all_targets
        self.assertFalse(
            leaked, f"Go keywords should not appear as call targets: {leaked}",
        )

    def test_go_builtins_stay_external_when_called(self):
        try:
            import tree_sitter_go  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_go not available in test env")
        payload = self._build({
            "pkg/a.go": "package pkg\n\nfunc Foo(xs []int) int {\n    return len(xs)\n}\n",
        })
        calls = self._calls_edges(payload)
        target_names = {str(e.get("target", "")) for e in calls if "::Foo" in str(e.get("source", ""))}
        # len() is a Go builtin and must NOT resolve to any project node
        # (denylist guards against accidental mis-resolution).
        for tgt in target_names:
            self.assertFalse(
                tgt.endswith("::len") and not tgt.startswith("external::"),
                f"Go builtin len() must stay external; got {tgt}",
            )

    # ---- AC-8 extended: per-language cross-file resolution ----
    # These tests pin that 130ol's per-language coverage actually delivers
    # cross-file resolution for every tree-sitter language we support.
    # The Swift/Kotlin tests are the load-bearing ones (positional callee
    # fallback was the missing piece). The others guard against grammar drift.

    def _assert_cross_file(self, lang_skip_mod, files, expected_source_contains, expected_target_contains):
        """Helper: build a synthetic two-file project, assert the named cross-file edge."""
        try:
            __import__(lang_skip_mod)
        except ImportError:
            self.skipTest(f"{lang_skip_mod} not available in test env")
        payload = self._build(files)
        calls = self._calls_edges(payload)
        matches = [
            e for e in calls
            if expected_source_contains in str(e.get("source", ""))
            and expected_target_contains in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertTrue(
            matches,
            f"No cross-file resolved edge found. Got calls: "
            f"{[(e.get('source'), e.get('target')) for e in calls]}",
        )

    def test_swift_cross_file_navigation_call(self):
        """Swift: `let r = h.process()` should resolve `process` to the project node
        despite (a) navigation_expression structure, (b) positional callee (no field),
        and (c) being inside a let-binding inside a function."""
        self._assert_cross_file(
            "tree_sitter_swift",
            {
                "A.swift": "class Helper { func process() -> Int { return 1 } }\n",
                "B.swift": "class Worker {\n    let h = Helper()\n    func bar() { let r = h.process() }\n}\n",
            },
            expected_source_contains="B.swift::Worker.bar",
            expected_target_contains="A.swift::Helper.process",
        )

    def test_kotlin_cross_file_navigation_call(self):
        """Kotlin: same shape as Swift — positional callee, navigation suffix."""
        self._assert_cross_file(
            "tree_sitter_kotlin",
            {
                "A.kt": "class Helper { fun process(): Int = 1 }\n",
                "B.kt": "class Worker {\n    val h = Helper()\n    fun bar() { val r = h.process() }\n}\n",
            },
            expected_source_contains="B.kt::Worker.bar",
            expected_target_contains="A.kt::Helper.process",
        )

    def test_java_cross_file_member_call(self):
        self._assert_cross_file(
            "tree_sitter_java",
            {
                "A.java": "class Helper { int process() { return 1; } }\n",
                "B.java": "class Worker {\n    Helper h = new Helper();\n    int bar() { int r = h.process(); return r; }\n}\n",
            },
            expected_source_contains="B.java::Worker.bar",
            expected_target_contains="A.java::Helper.process",
        )

    def test_csharp_cross_file_member_call(self):
        """C#: tests the dotted-target → last-segment fallback (h.Process where
        h is a local variable of unresolvable type)."""
        self._assert_cross_file(
            "tree_sitter_c_sharp",
            {
                "A.cs": "class Helper { public int Process() { return 1; } }\n",
                "B.cs": "class Worker {\n    Helper h = new Helper();\n    int Bar() { var r = h.Process(); return r; }\n}\n",
            },
            expected_source_contains="B.cs::Worker.Bar",
            expected_target_contains="A.cs::Helper.Process",
        )

    def test_cpp_cross_file_function_call(self):
        """C++: tests per-file simple-name dedupe (function_declarator nested
        inside function_definition both registered as the same simple name)."""
        self._assert_cross_file(
            "tree_sitter_cpp",
            {
                "A.cpp": "int helper_process() { return 1; }\n",
                "B.cpp": "int worker_bar() { int r = helper_process(); return r; }\n",
            },
            expected_source_contains="B.cpp::worker_bar",
            expected_target_contains="A.cpp::helper_process",
        )

    def test_rust_cross_file_function_call(self):
        self._assert_cross_file(
            "tree_sitter_rust",
            {
                "src/a.rs": "pub fn process() -> i32 { 1 }\n",
                "src/b.rs": "pub fn bar() -> i32 { let r = process(); r }\n",
            },
            expected_source_contains="src/b.rs::bar",
            expected_target_contains="src/a.rs::process",
        )

    def test_let_binding_does_not_consume_call(self):
        """130ol regression: `let result = foo()` must NOT push a scope. The call
        must be attributed to the enclosing function, not `enclosingFn.result`
        (which the short-symbol pruning pass can silently drop)."""
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available in test env")
        payload = self._build({
            "A.swift": "class Helper { func process() -> Int { return 1 } }\n",
            "B.swift": (
                "class Worker {\n"
                "    let h = Helper()\n"
                "    func bar() {\n"
                "        let result = h.process()\n"
                "        let _ = h.process()\n"
                "    }\n"
                "}\n"
            ),
        })
        calls = self._calls_edges(payload)
        # Call must attribute to the enclosing function, not to ::result or ::_
        for e in calls:
            src = str(e.get("source", ""))
            self.assertFalse(
                src.endswith("::result") or src.endswith("::_"),
                f"Call should attribute to enclosing function, not to local var: {src}",
            )
        # And the cross-file edge must still be there
        bar_edges = [
            e for e in calls
            if "B.swift::Worker.bar" in str(e.get("source", ""))
            and "A.swift::Helper.process" in str(e.get("target", ""))
        ]
        self.assertTrue(bar_edges, f"Expected Worker.bar → Helper.process; got {[(e.get('source'), e.get('target')) for e in calls]}")

    # ---- 1p470: Python sibling-loader return-type inference ----
    # The wavefoundry lazy-loader idiom `gq = _load_graph_query()` (→
    # `_load_script("graph_query")`) previously emitted NO edge for
    # `gq.GraphQueryIndex.from_root()` because `gq` had no known type. v24
    # infers the loaded module so the cross-file edge is produced.

    def test_python_lazy_loader_module_var_three_level(self):
        """`gq = _load_graph_query(); gq.GraphQueryIndex.from_root()` resolves
        to the graph_query module's class method (3-level attribute chain)."""
        payload = self._build({
            "graph_query.py": (
                "class GraphQueryIndex:\n"
                "    @classmethod\n"
                "    def from_root(cls, root, layer='project'):\n"
                "        return cls()\n"
            ),
            "server_impl.py": (
                "def _load_script(name):\n    return None\n\n\n"
                "def _load_graph_query():\n    return _load_script('graph_query')\n\n\n"
                "def handler():\n"
                "    gq = _load_graph_query()\n"
                "    return gq.GraphQueryIndex.from_root(None, layer='project')\n"
            ),
        })
        calls = self._calls_edges(payload)
        targets = [e["target"] for e in calls if e.get("source", "").endswith("::handler")]
        self.assertIn("graph_query.py::GraphQueryIndex.from_root", targets,
                      f"lazy-loader 3-level chain must resolve; got {targets}")

    def test_python_lazy_loader_module_var_two_level(self):
        """`gq = _load_graph_query(); gq.module_func()` resolves to the module
        function (2-level), and the inline `_load_graph_query().module_func()`
        form resolves identically."""
        payload = self._build({
            "graph_query.py": "def graph_not_ready_diagnostic():\n    return {}\n",
            "server_impl.py": (
                "def _load_script(name):\n    return None\n\n\n"
                "def _load_graph_query():\n    return _load_script('graph_query')\n\n\n"
                "def via_var():\n"
                "    gq = _load_graph_query()\n"
                "    return gq.graph_not_ready_diagnostic()\n\n\n"
                "def via_inline():\n"
                "    return _load_graph_query().graph_not_ready_diagnostic()\n"
            ),
        })
        calls = self._calls_edges(payload)
        for who in ("::via_var", "::via_inline"):
            targets = [e["target"] for e in calls if e.get("source", "").endswith(who)]
            self.assertIn("graph_query.py::graph_not_ready_diagnostic", targets,
                          f"{who} must resolve module func; got {targets}")

    def test_python_lazy_loader_direct_load_script(self):
        """Direct `gc = _load_script('graph_cluster'); gc.func()` resolves
        without a wrapper function."""
        payload = self._build({
            "graph_cluster.py": "def build_clusters():\n    return []\n",
            "server_impl.py": (
                "def _load_script(name):\n    return None\n\n\n"
                "def handler():\n"
                "    gc = _load_script('graph_cluster')\n"
                "    return gc.build_clusters()\n"
            ),
        })
        calls = self._calls_edges(payload)
        targets = [e["target"] for e in calls if e.get("source", "").endswith("::handler")]
        self.assertIn("graph_cluster.py::build_clusters", targets,
                      f"direct _load_script var must resolve; got {targets}")

    # ---- 1p470: ambiguous cross-file import disambiguation ----
    # When a receiver's simple name maps to MULTIPLE same-named project
    # candidates, the source file's `imports` edge picks the right one.

    def test_python_ambiguous_import_disambiguates(self):
        """Two `User` classes in different packages; `app` importing
        `pkg_a.models.User` must resolve `u.save()` to pkg_a's, not pkg_b's."""
        payload = self._build({
            "pkg_a/models.py": "class User:\n    def save(self):\n        return 1\n",
            "pkg_b/models.py": "class User:\n    def save(self):\n        return 2\n",
            "app.py": "from pkg_a.models import User\n\n\ndef handler():\n    u: User = User()\n    return u.save()\n",
        })
        calls = self._calls_edges(payload)
        save_targets = [
            e["target"] for e in calls
            if e.get("source", "").endswith("::handler") and "save" in str(e.get("target", ""))
        ]
        self.assertIn("pkg_a/models.py::User.save", save_targets,
                      f"must disambiguate to imported pkg_a; got {save_targets}")
        self.assertNotIn("pkg_b/models.py::User.save", save_targets,
                         "must NOT resolve to the non-imported pkg_b twin")

    def test_java_ambiguous_import_disambiguates(self):
        """Two `Helper` classes in different packages; `App` importing
        `com.foo.Helper` must resolve `h.process()` to com.foo's, not com.bar's."""
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        payload = self._build({
            "com/foo/Helper.java": "package com.foo;\npublic class Helper {\n    public void process() {}\n}\n",
            "com/bar/Helper.java": "package com.bar;\npublic class Helper {\n    public void process() {}\n}\n",
            "com/app/App.java": "package com.app;\nimport com.foo.Helper;\npublic class App {\n    void run() {\n        Helper h = new Helper();\n        h.process();\n    }\n}\n",
        })
        calls = self._calls_edges(payload)
        proc_targets = [
            e["target"] for e in calls
            if "App.run" in str(e.get("source", "")) and "process" in str(e.get("target", ""))
        ]
        self.assertIn("com/foo/Helper.java::Helper.process", proc_targets,
                      f"must disambiguate to imported com.foo; got {proc_targets}")
        self.assertNotIn("com/bar/Helper.java::Helper.process", proc_targets,
                         "must NOT resolve to the non-imported com.bar twin")

    def test_ambiguous_without_import_stays_external(self):
        """Safety: an ambiguous receiver with NO disambiguating import must
        stay external — the disambiguation never guesses."""
        payload = self._build({
            "pkg_a/models.py": "class User:\n    def save(self):\n        return 1\n",
            "pkg_b/models.py": "class User:\n    def save(self):\n        return 2\n",
            # No import of User — references it bare (ambiguous, unresolvable).
            "app.py": "def handler():\n    u: User = make()\n    return u.save()\n",
        })
        calls = self._calls_edges(payload)
        save_targets = [
            e["target"] for e in calls
            if e.get("source", "").endswith("::handler") and "save" in str(e.get("target", ""))
        ]
        # Must not have bound to either project node (ambiguous, no import).
        self.assertNotIn("pkg_a/models.py::User.save", save_targets)
        self.assertNotIn("pkg_b/models.py::User.save", save_targets)

    def test_collapsed_class_node_does_not_suppress_resolution(self):
        """1p4ef: two namespace-less C# classes both basename-merge (collapse to the
        file-id node, no `::`). Before the fix, the collapsed nodes leaked the prior
        iteration's `qualified` into the dotted-form `qualified_index` build, injecting
        a phantom candidate that inflated `Service.Process` to ambiguous (`len>1`) and
        the unique cross-file call was suppressed to `external::`. The fix binds
        `qualified = simple` for collapsed nodes so the phantom never appears.
        Verified bug-sensitive: without the fix this resolves to `external::Service.Process`."""
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available in test env")
        payload = self._build({
            "Service.cs": "public class Service { public void Process() {} }\n",
            "Worker.cs": "public class Worker { void Run() { Service s = new Service(); s.Process(); } }\n",
        })
        calls = self._calls_edges(payload)
        targets = [
            e["target"] for e in calls
            if "Worker.Run" in str(e.get("source", "")) and "Process" in str(e.get("target", ""))
        ]
        self.assertIn("Service.cs::Service.Process", targets,
                      f"collapsed-class phantom must not suppress the unique cross-file call; got {targets}")
        self.assertNotIn("external::Service.Process", targets)

    def test_java_same_package_ambiguous_receiver_disambiguates(self):
        """1p4er: two `JreCompat` classes in different packages both define
        `canAccess`; a SAME-PACKAGE caller (no import — Java makes same-package
        types visible without one) resolves `jc.canAccess()` to its own-package
        twin, NOT the cross-package twin (the field miss). The 1p470 import
        disambiguation can't fire (no import edge); the same-directory fallback does."""
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        payload = self._build({
            "el/javax/JreCompat.java": "package el.javax;\npublic class JreCompat { public boolean canAccess() { return true; } }\n",
            "el/apache/util/JreCompat.java": "package el.apache.util;\npublic class JreCompat { public boolean canAccess() { return false; } }\n",
            "el/javax/Caller.java": "package el.javax;\npublic class Caller { JreCompat jc; void run() { jc.canAccess(); } }\n",
        })
        calls = self._calls_edges(payload)
        targets = [e["target"] for e in calls
                   if "Caller.run" in str(e.get("source", "")) and "canAccess" in str(e.get("target", ""))]
        self.assertIn("el/javax/JreCompat.java::JreCompat.canAccess", targets,
                      f"same-package twin must resolve; got {targets}")
        self.assertNotIn("el/apache/util/JreCompat.java::JreCompat.canAccess", targets)

    def test_same_package_fallback_no_colocated_candidate_stays_external(self):
        """1p4er safety: an ambiguous receiver with NO import AND no twin in the
        caller's own directory stays external — the fallback never guesses across
        directories (resolution order: explicit import > same package > nothing)."""
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        payload = self._build({
            "el/javax/JreCompat.java": "package el.javax;\npublic class JreCompat { public boolean canAccess() { return true; } }\n",
            "el/apache/util/JreCompat.java": "package el.apache.util;\npublic class JreCompat { public boolean canAccess() { return false; } }\n",
            "el/other/Caller.java": "package el.other;\npublic class Caller { JreCompat jc; void run() { jc.canAccess(); } }\n",
        })
        calls = self._calls_edges(payload)
        targets = [e["target"] for e in calls
                   if "Caller.run" in str(e.get("source", "")) and "canAccess" in str(e.get("target", ""))]
        self.assertNotIn("el/javax/JreCompat.java::JreCompat.canAccess", targets)
        self.assertNotIn("el/apache/util/JreCompat.java::JreCompat.canAccess", targets)

    def test_go_cross_package_method_resolves(self):
        """1p4et: Go methods now key as `Type.method` (was bare `method`) and
        `var h foo.Helper` qualified-type receivers infer their type, so a
        cross-package method call resolves at RECEIVER_RESOLVED."""
        try:
            import tree_sitter_go  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_go not available in test env")
        payload = self._build({
            "foo/helper.go": "package foo\ntype Helper struct{}\nfunc (h Helper) Process() int { return 1 }\n",
            "app/app.go": "package app\nimport \"x/foo\"\nfunc Run() { var h foo.Helper; h.Process() }\n",
        })
        calls = self._calls_edges(payload)
        run = [e for e in calls if "::Run" in str(e.get("source", "")) and "Process" in str(e.get("target", ""))]
        self.assertTrue(
            any(e["target"] == "foo/helper.go::Helper.Process" for e in run),
            f"cross-package Go method must resolve to Helper.Process; got {[(e['target'], e.get('confidence')) for e in run]}")

    def test_go_same_method_name_types_do_not_collide(self):
        """1p4et: two Go types with a same-named method register as distinct
        `Type.method` nodes instead of colliding to one bare-`method` id."""
        try:
            import tree_sitter_go  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_go not available in test env")
        payload = self._build({
            "m/codec.go": "package m\ntype Reader struct{}\nfunc (r Reader) Encode() int { return 1 }\ntype Writer struct{}\nfunc (w Writer) Encode() int { return 2 }\n",
        })
        ids = {n["id"] for n in payload["nodes"] if "Encode" in n["id"]}
        self.assertIn("m/codec.go::Reader.Encode", ids)
        self.assertIn("m/codec.go::Writer.Encode", ids)

    def test_rust_associated_fn_and_let_binding_resolve(self):
        """1p4eu: `Bar::build()` (associated fn, scoped_identifier callee) and
        `let x = Bar{}; x.process()` (struct-literal binding inference) both
        resolve cross-file to the project method nodes (RECEIVER_RESOLVED)."""
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available in test env")
        payload = self._build({
            "crate/a.rs": "pub struct Bar {}\nimpl Bar {\n  pub fn build() -> i32 { 1 }\n  pub fn process(&self) -> i32 { 2 }\n}\n",
            "crate/b.rs": "use crate::a::Bar;\npub fn caller() {\n  let _ = Bar::build();\n  let x = Bar{};\n  let _ = x.process();\n}\n",
        })
        targets = {e["target"] for e in self._calls_edges(payload) if "caller" in str(e.get("source", ""))}
        self.assertIn("crate/a.rs::Bar.build", targets, f"associated fn must resolve; got {targets}")
        self.assertIn("crate/a.rs::Bar.process", targets, f"let-bound receiver must resolve; got {targets}")

    def test_rust_module_function_call_stays_external(self):
        """1p4eu faithfulness: a lowercase-module scoped call `io::stdin()` must
        NOT be mis-keyed as a type method — the PascalCase guard leaves it
        external (never a wrong project edge)."""
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available in test env")
        payload = self._build({
            "crate/b.rs": "pub fn caller() { let _ = io::stdin(); }\n",
        })
        targets = [e["target"] for e in self._calls_edges(payload)
                   if "caller" in str(e.get("source", "")) and "stdin" in str(e.get("target", ""))]
        self.assertFalse(any(not str(t).startswith("external::") for t in targets),
                         f"lowercase module fn must stay external; got {targets}")

    def test_rust_generic_receiver_stays_external(self):
        """1p4eu AC-6 fail-safe: a method call on a generic receiver whose type
        cannot be statically resolved to a single named type (`fn caller<T: Runner>(t: T)
        { t.run() }`) must stay external — never bind a same-named project method
        (`Thing.run`) by simple-name guesswork."""
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available in test env")
        payload = self._build({
            "crate/a.rs": "pub struct Thing {}\nimpl Thing { pub fn run(&self) -> i32 { 1 } }\n",
            "crate/b.rs": "pub trait Runner { fn run(&self) -> i32; }\npub fn caller<T: Runner>(t: T) -> i32 { t.run() }\n",
        })
        targets = [e["target"] for e in self._calls_edges(payload)
                   if "caller" in str(e.get("source", "")) and "run" in str(e.get("target", ""))]
        self.assertTrue(all(str(t).startswith("external::") for t in targets),
                        f"generic/unresolvable receiver must stay external; got {targets}")

    def test_rust_use_import_extractor_clean_no_keyword_noise(self):
        """1p4eu AC-5: Rust `use` declarations produce clean dotted import edges
        (final segment = the imported type name, `imports_by_file`-consumable),
        with the `::` path normalized to dots and an `as` alias's target keeping
        the REAL type name — and NO `use`/`pub`/`fn`/`as` keyword-noise or lossy
        `::`-path edge."""
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available in test env")
        payload = self._build({
            "crate/b.rs": "use crate::services::Helper;\nuse super::util::{Reader, Writer as W};\npub fn caller() {}\n",
        })
        imports = {e["target"] for e in payload["edges"]
                   if e.get("relation") == "imports" and "b.rs" in str(e.get("source", ""))}
        self.assertIn("external::crate.services.Helper", imports, f"got {imports}")
        self.assertIn("external::super.util.Reader", imports, f"got {imports}")
        self.assertIn("external::super.util.Writer", imports, f"got {imports}")  # alias's REAL type
        for junk in ("external::use", "external::pub", "external::fn", "external::as",
                     "external::crate::services::Helper", "external::caller"):
            self.assertNotIn(junk, imports, f"keyword/lossy noise leaked: {junk} in {imports}")

    def test_kotlin_aliased_import_no_bare_alias_node(self):
        """1p4eu: a Kotlin aliased import `import X as W` emits the real type's
        edge and registers the alias in import_aliases, but NOT a redundant
        cosmetic `external::W` node — and no `import`/`as`/`package` keyword noise."""
        try:
            import tree_sitter_kotlin  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_kotlin not available in test env")
        payload = self._build({
            "app/Caller.kt": "package app\nimport com.foo.Helper\nimport com.bar.util.Writer as W\nfun run() {}\n",
        })
        imports = {e["target"] for e in payload["edges"]
                   if e.get("relation") == "imports" and "Caller.kt" in str(e.get("source", ""))}
        self.assertIn("external::com.foo.Helper", imports, f"got {imports}")
        self.assertIn("external::com.bar.util.Writer", imports, f"alias's real type must be emitted; got {imports}")
        self.assertNotIn("external::W", imports, f"redundant bare-alias node leaked: {imports}")
        for junk in ("external::import", "external::as", "external::package", "external::fun"):
            self.assertNotIn(junk, imports, f"keyword noise leaked: {junk} in {imports}")

    def test_csharp_namespace_membership_disambiguates(self):
        """1p4ev: two `Service` classes in different namespaces; the call resolves
        to the twin in the `using`-imported namespace — and FLIPS when the `using`
        changes, proving it is import-driven and never binds the wrong twin
        (the security-reviewer faithfulness property). The namespace is derived
        from the node qname (`Namespace.Class.method`)."""
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available in test env")
        twins = {
            "svc/Service.cs": "namespace Acme.Services {\n  public class Service { public void Process() {} }\n}\n",
            "oth/Service.cs": "namespace Acme.Other {\n  public class Service { public void Process() {} }\n}\n",
        }

        def resolve(using_ns):
            files = dict(twins)
            files["app/App.cs"] = (
                f"using {using_ns};\nnamespace Acme.App {{\n"
                "  public class App { Service svc; void Run() { svc.Process(); } }\n}\n"
            )
            payload = self._build(files)
            return [e["target"] for e in self._calls_edges(payload)
                    if "App.Run" in str(e.get("source", "")) and "Process" in str(e.get("target", ""))]

        self.assertIn("svc/Service.cs::Acme.Services.Service.Process", resolve("Acme.Services"))
        self.assertIn("oth/Service.cs::Acme.Other.Service.Process", resolve("Acme.Other"))
        # The flip is the faithfulness proof — it never blindly binds one twin.
        self.assertNotIn("oth/Service.cs::Acme.Other.Service.Process", resolve("Acme.Services"))
        self.assertNotIn("svc/Service.cs::Acme.Services.Service.Process", resolve("Acme.Other"))

    def test_csharp_nested_class_caller_binds_own_namespace_not_sibling(self):
        """1p4eq faithfulness: a caller inside a NESTED class must resolve to the
        twin in its FILE's declared namespace, never to a sibling twin whose
        namespace coincides with the nested class path. The caller's namespace is
        derived from its file's declared namespace nodes (nesting-proof), not by
        string-stripping a fixed two qname segments (which mis-derived
        `Acme.Web.Outer` for a caller whose real namespace is `Acme.Web`)."""
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available in test env")
        payload = self._build({
            "a/Service.cs": "namespace Acme.Web {\n  public class Service { public void Process(){} }\n}\n",
            "b/Service.cs": "namespace Acme.Web.Outer {\n  public class Service { public void Process(){} }\n}\n",
            "app/App.cs": (
                "namespace Acme.Web {\n  public class Outer {\n"
                "    public class App { Service svc; void Run(){ svc.Process(); } }\n  }\n}\n"
            ),
        })
        targets = {e["target"] for e in self._calls_edges(payload)
                   if "App.Run" in str(e.get("source", "")) and "Process" in str(e.get("target", ""))}
        # Same namespace (Acme.Web) — the correct twin.
        self.assertIn("a/Service.cs::Acme.Web.Service.Process", targets, f"got {targets}")
        # The sibling twin (Acme.Web.Outer) coincides with the nested-class path
        # and MUST NOT be bound — the old fixed-strip derivation bound it.
        self.assertNotIn("b/Service.cs::Acme.Web.Outer.Service.Process", targets, f"got {targets}")

    def test_go_qualified_receiver_binds_named_package_not_colocated_twin(self):
        """1p4eq faithfulness: `var h foo.Helper; h.Process()` must bind the twin
        in package `foo` even when the CALLER is co-located with a different
        same-named twin (package `bar`). The package qualifier is authoritative;
        the 1p4er same-directory fallback must not override an explicit
        cross-package type (the wrong RECEIVER_RESOLVED edge the verification
        caught — dropping the package collapsed both twins to `Helper.Process`)."""
        try:
            import tree_sitter_go  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_go not available in test env")
        payload = self._build({
            "foo/helper.go": "package foo\ntype Helper struct{}\nfunc (h Helper) Process() int { return 1 }\n",
            "bar/helper.go": "package bar\ntype Helper struct{}\nfunc (h Helper) Process() int { return 2 }\n",
            "bar/app.go": "package bar\nimport \"x/foo\"\nfunc Run() { var h foo.Helper; h.Process() }\n",
        })
        targets = {e["target"] for e in self._calls_edges(payload)
                   if "::Run" in str(e.get("source", "")) and "Process" in str(e.get("target", ""))}
        self.assertIn("foo/helper.go::Helper.Process", targets, f"must bind named package foo; got {targets}")
        self.assertNotIn("bar/helper.go::Helper.Process", targets, f"must NOT bind co-located bar twin; got {targets}")

    def test_go_qualified_receiver_unknown_package_stays_external(self):
        """1p4eq faithfulness: `var h foo.Helper` where the project has NO package
        `foo` (foo is a third-party import) must stay external — never bind a
        project `Helper` that lives in a differently-named package."""
        try:
            import tree_sitter_go  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_go not available in test env")
        payload = self._build({
            "x/helper.go": "package x\ntype Helper struct{}\nfunc (h Helper) Process() int { return 1 }\n",
            "y/app.go": "package y\nimport \"ext/foo\"\nfunc Run() { var h foo.Helper; h.Process() }\n",
        })
        targets = [e["target"] for e in self._calls_edges(payload)
                   if "::Run" in str(e.get("source", "")) and "Process" in str(e.get("target", ""))]
        self.assertTrue(all(str(t).startswith("external::") for t in targets),
                        f"unknown package qualifier must stay external; got {targets}")

    def test_python_same_dir_unimported_receiver_stays_external(self):
        """1p4eq regression fix: the 1p4er same-directory fallback is gated to
        Java/Kotlin/Go (same-dir ⇒ same-package visibility). Python requires an
        EXPLICIT import for a sibling symbol, so a co-located same-name twin used
        without an import must stay external — same-directory confers nothing."""
        payload = self._build({
            "pkg_a/models.py": "class User:\n    def save(self): return 1\n",
            "pkg_b/models.py": "class User:\n    def save(self): return 2\n",
            "pkg_a/app.py": "def handler():\n    u: User = make()\n    return u.save()\n",
        })
        targets = [e["target"] for e in self._calls_edges(payload)
                   if "handler" in str(e.get("source", "")) and "save" in str(e.get("target", ""))]
        self.assertTrue(all(str(t).startswith("external::") for t in targets),
                        f"Python same-dir unimported receiver must stay external; got {targets}")

    # ------------------------------------------------------------------
    # Wave 1p9q5: Rust module-path model + same-module disambiguation tier.
    # Rust's visibility rule is the MODULE TREE (not the directory): items in
    # the same module are visible without `use`. AC-1 pins the module-path
    # model; AC-2 pins the tier's bind/refuse logic; AC-3 pins C# namespace-key
    # normalization; AC-4/AC-5 pin alias precedence + no other-language leakage.
    # ------------------------------------------------------------------

    def _require_rust(self):
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available in test env")

    def _rust_module_index(self, payload):
        node_map = {n["id"]: n for n in payload["nodes"]}
        return self.mod._build_rust_module_index(node_map)

    # ---- AC-1: Rust module-path model ----

    def test_rust_module_model_crate_root_mod_decl_inline_and_path(self):
        """AC-1: a crate root is `crate`; a `mod foo;` file is `crate::foo`; a
        `#[path]`-relocated `mod` maps to the override file; inline `mod` scopes
        get distinct nested keys (file-scope != inline != nested-inline)."""
        self._require_rust()
        payload = self._build({
            "src/lib.rs": (
                "mod alpha;\n"
                "#[path = \"custom/loc.rs\"]\nmod gamma;\n"
                "mod beta {\n"
                "  pub struct Widget;\n"
                "  impl Widget { pub fn frob(&self) -> i32 { 1 } }\n"
                "  mod inner { pub struct Gadget; impl Gadget { pub fn go(&self) -> i32 { 2 } } }\n"
                "}\n"
                "pub struct TopThing;\nimpl TopThing { pub fn top(&self) -> i32 { 3 } }\n"
            ),
            "src/alpha.rs": "pub struct AlphaT;\n",
            "src/custom/loc.rs": "pub struct GammaT;\n",
        })
        rmi = self._rust_module_index(payload)
        mbf, imf = rmi["module_by_file"], rmi["inline_mods_by_file"]
        self.assertEqual(mbf.get("src/lib.rs"), "crate")
        self.assertEqual(mbf.get("src/alpha.rs"), "crate::alpha")
        # `#[path]` override resolves the file for `mod gamma;`.
        self.assertEqual(mbf.get("src/custom/loc.rs"), "crate::gamma")
        key = self.mod._rust_module_key
        self.assertEqual(key("src/lib.rs::TopThing.top", mbf, imf), "crate")
        self.assertEqual(key("src/lib.rs::beta.Widget.frob", mbf, imf), "crate::beta")
        self.assertEqual(key("src/lib.rs::beta.inner.Gadget.go", mbf, imf), "crate::beta::inner")
        # file-scope, inline-mod, and nested-inline keys are all distinct.
        self.assertEqual(
            len({
                key("src/lib.rs::TopThing.top", mbf, imf),
                key("src/lib.rs::beta.Widget.frob", mbf, imf),
                key("src/lib.rs::beta.inner.Gadget.go", mbf, imf),
            }),
            3,
        )

    def test_rust_module_model_2018_edition_and_mod_rs_forms(self):
        """AC-1: 2018-edition `mod bar;` inside `foo.rs` maps to `foo/bar.rs`
        (`crate::foo::bar`); a `foo/mod.rs` directory module is `crate::foo` and
        its children resolve as `foo/<child>.rs`."""
        self._require_rust()
        payload = self._build({
            "src/lib.rs": "mod foo;\nmod widgets;\n",
            "src/foo.rs": "mod bar;\npub struct FooT;\n",
            "src/foo/bar.rs": "pub struct BarT;\n",
            "src/widgets/mod.rs": "mod gizmo;\npub struct WMod;\n",
            "src/widgets/gizmo.rs": "pub struct GizmoT;\n",
        })
        mbf = self._rust_module_index(payload)["module_by_file"]
        self.assertEqual(mbf.get("src/foo.rs"), "crate::foo")
        self.assertEqual(mbf.get("src/foo/bar.rs"), "crate::foo::bar")
        self.assertEqual(mbf.get("src/widgets/mod.rs"), "crate::widgets")
        self.assertEqual(mbf.get("src/widgets/gizmo.rs"), "crate::widgets::gizmo")

    def test_rust_module_model_unreachable_files_get_distinct_fallback(self):
        """AC-1: files unreachable from any crate root (no `lib.rs`/`main.rs`, or
        not declared by any `mod`) fall to a per-file identity that only ever
        equals itself — never a guessed shared parent. Two orphans get DISTINCT
        keys so the tier can never cross-bind them."""
        self._require_rust()
        payload = self._build({
            "src/orphan.rs": "pub struct Orphan; impl Orphan { pub fn frob(&self) -> i32 { 1 } }\n",
            "src/lonely.rs": "pub struct Lonely; impl Lonely { pub fn frob(&self) -> i32 { 2 } }\n",
        })
        mbf = self._rust_module_index(payload)["module_by_file"]
        self.assertEqual(mbf.get("src/orphan.rs"), "mod-file:src/orphan.rs")
        self.assertEqual(mbf.get("src/lonely.rs"), "mod-file:src/lonely.rs")
        self.assertNotEqual(mbf["src/orphan.rs"], mbf["src/lonely.rs"])

    # ---- AC-2: Rust same-module disambiguation tier ----

    def _resolve_rust(self, src, bare, candidates, module_by_file, inline_mods=None):
        """Drive the tier directly: the candidate index collapses same-file
        same-leaf symbols and every `.rs` file is a distinct module, so the tier
        is exercised through `_resolve_external_call_target` with an explicit
        candidate set (the honest unit of the tier's bind/refuse logic)."""
        qi = {bare: list(candidates)}
        rmi = {"module_by_file": module_by_file, "inline_mods_by_file": inline_mods or {}}
        return self.mod._resolve_external_call_target(
            src, bare, "EXTRACTED",
            simple_name_index={}, qualified_index=qi, imports_by_file={},
            cs_file_ns={}, rust_module_index=rmi,
            node_map={nid: {"kind": "function"} for ids in qi.values() for nid in ids},
        )[0]

    def test_rust_same_module_tier_binds_unique_survivor(self):
        """AC-2: an ambiguous receiver with exactly one same-module candidate
        binds to it; two same-module candidates refuse (unique-survivor); a
        different-module candidate set stays external."""
        cands = ["a.rs::Ledger.tally", "b.rs::Ledger.tally"]
        # one same-module candidate → bind
        mbf = {"a.rs": "crate::acct", "b.rs": "crate::other", "c.rs": "crate::acct"}
        self.assertEqual(
            self._resolve_rust("c.rs::caller", "Ledger.tally", cands, mbf),
            "a.rs::Ledger.tally",
        )
        # caller in a module matching NEITHER candidate → refuse (external)
        mbf_none = {"a.rs": "crate::acct", "b.rs": "crate::other", "d.rs": "crate::none"}
        self.assertIsNone(self._resolve_rust("d.rs::caller", "Ledger.tally", cands, mbf_none))
        # TWO same-module candidates → refuse (never guess)
        mbf_two = {"a.rs": "crate::acct", "b.rs": "crate::acct", "c.rs": "crate::acct"}
        self.assertIsNone(self._resolve_rust("c.rs::caller", "Ledger.tally", cands, mbf_two))

    def test_rust_inline_mod_scope_does_not_cross_bind(self):
        """AC-2: the sharpest wrong-bind risk — a call inside inline `mod m1`
        binds the `m1` twin, never the `m2` twin nor a file-scope twin in the
        same file."""
        cands = [
            "src/lib.rs::m1.Widget.frob",
            "src/lib.rs::m2.Widget.frob",
            "src/lib.rs::Widget.frob",
        ]
        mbf = {"src/lib.rs": "crate"}
        imf = {"src/lib.rs": ["m1", "m2"]}
        # caller inside m1 → m1 twin
        self.assertEqual(
            self._resolve_rust("src/lib.rs::m1.caller", "Widget.frob", cands, mbf, imf),
            "src/lib.rs::m1.Widget.frob",
        )
        # caller inside m2 → m2 twin
        self.assertEqual(
            self._resolve_rust("src/lib.rs::m2.caller", "Widget.frob", cands, mbf, imf),
            "src/lib.rs::m2.Widget.frob",
        )
        # caller at file scope → the file-scope twin, not either inline-mod twin
        self.assertEqual(
            self._resolve_rust("src/lib.rs::caller", "Widget.frob", cands, mbf, imf),
            "src/lib.rs::Widget.frob",
        )

    def test_rust_cross_file_different_module_receiver_stays_external(self):
        """AC-2 (end-to-end faithfulness): a receiver whose type is ambiguous
        across two files stays external when the caller's module matches
        neither — the module tree, not the directory, is the visibility rule, so
        no same-name twin in another module is ever bound."""
        self._require_rust()
        payload = self._build({
            "src/lib.rs": "mod a;\nmod b;\nmod c;\n",
            "src/a.rs": "pub struct Widget; impl Widget { pub fn frobnicate(&self) -> i32 { 1 } }\n",
            "src/b.rs": "pub struct Widget; impl Widget { pub fn frobnicate(&self) -> i32 { 2 } }\n",
            "src/c.rs": "use crate::a::Widget;\npub fn caller(){ let w = Widget{}; let _ = w.frobnicate(); }\n",
        })
        targets = [e["target"] for e in self._calls_edges(payload)
                   if "caller" in str(e.get("source", "")) and "frobnicate" in str(e.get("target", ""))]
        self.assertTrue(targets, "expected a frobnicate call edge from caller")
        self.assertTrue(all(str(t).startswith("external::") for t in targets),
                        f"cross-file different-module receiver must stay external; got {targets}")

    # ---- AC-4: alias / explicit-import precedence over the Rust tier ----

    def test_rust_tier_yields_to_explicit_import_disambiguation(self):
        """AC-4: when the source file's `imports` edge disambiguates the receiver
        head, the explicit-import tier binds FIRST and the Rust same-module tier
        never runs — an aliased/imported receiver is not double-handled. Here the
        caller's OWN module matches NEITHER candidate, so a bind can only come
        from the import tier, proving precedence."""
        qi = {"Widget.frob": ["a.rs::Widget.frob", "b.rs::Widget.frob"]}
        # `Widget` imported from module `a` (import FQN's module head).
        imports = {"c.rs": {"Widget": "a.Widget"}}
        rmi = {"module_by_file": {"a.rs": "crate::a", "b.rs": "crate::b", "c.rs": "crate::c"},
               "inline_mods_by_file": {}}
        resolved, _ = self.mod._resolve_external_call_target(
            "c.rs::caller", "Widget.frob", "EXTRACTED",
            simple_name_index={}, qualified_index=qi, imports_by_file=imports,
            cs_file_ns={}, rust_module_index=rmi,
            node_map={nid: {"kind": "function"} for ids in qi.values() for nid in ids},
        )
        self.assertEqual(resolved, "a.rs::Widget.frob",
                         "explicit import must win before the Rust module tier")

    # ---- AC-5: no other-language leakage ----

    def test_rust_module_index_empty_for_non_rust_project(self):
        """AC-5: `_build_rust_module_index` yields no module mappings for a
        project with no `.rs` files, and the `.rs`-gated tier never touches other
        languages (a Python same-shape receiver stays external — pinned in
        `test_python_same_dir_unimported_receiver_stays_external`)."""
        payload = self._build({
            "pkg/a.py": "class User:\n    def save(self): return 1\n",
            "pkg/b.ts": "export class User { save() { return 2; } }\n",
        })
        rmi = self._rust_module_index(payload)
        self.assertEqual(rmi["module_by_file"], {})
        self.assertEqual(rmi["inline_mods_by_file"], {})

    # ---- AC-3: C# namespace-key normalization (verify-and-close, regression pin) ----

    def test_csharp_namespace_key_normalizes_three_declaration_styles(self):
        """AC-3: file-scoped (`namespace A.B;`), compound (`namespace A.B {`), and
        nested-block (`namespace A { namespace B {`) declarations all normalize to
        the identical `cs_file_ns` key. Verified already-correct → regression pin
        (no C# tier change). NOTE: a file-scoped-namespace CLASS carries no
        namespace prefix in its qname (the class is an AST sibling of the
        declaration), so its `_cs_ns` membership is a separate pre-existing tier
        nuance outside this AC — only the `cs_file_ns` KEY normalization is
        pinned here."""
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available in test env")
        payload = self._build({
            "FileScoped.cs": "namespace Acme.Widgets;\npublic class Alpha { public void Frobnicate(){} }\n",
            "Compound.cs": "namespace Acme.Widgets {\n  public class Beta { public void Frobnicate(){} }\n}\n",
            "Nested.cs": "namespace Acme { namespace Widgets {\n  public class Gamma { public void Frobnicate(){} }\n} }\n",
        })
        node_map = {n["id"]: n for n in payload["nodes"]}
        _si, _qi, cs_file_ns, _pk, _rmi = self.mod._build_candidate_indexes(node_map)
        self.assertIn("Acme.Widgets", cs_file_ns.get("FileScoped.cs", set()))
        self.assertIn("Acme.Widgets", cs_file_ns.get("Compound.cs", set()))
        self.assertIn("Acme.Widgets", cs_file_ns.get("Nested.cs", set()))

    # ---- AC-6: Rust fixture calibration (real-pipeline oracle) ----

    def test_rust_module_tier_calibration(self):
        """AC-6: on a Rust fixture corpus exercising the module model + tier,
        record the before/after resolution shape. FINDING (recorded honestly):
        the same-module tier adds ZERO productive end-to-end binds because (a)
        same-file same-module defs already resolve at extraction via
        `symbol_lookup`, (b) every `.rs` file is a DISTINCT module (module=file),
        so cross-file candidates never share the caller's module, and (c) the
        candidate index collapses same-file same-leaf symbols, hiding intra-file
        inline-mod ambiguity. What the tier DOES guarantee — and what this
        calibration asserts — is faithfulness: every cross-module ambiguous
        receiver stays external (no wrong twin bound). The module model itself
        (AC-1) is the durable deliverable."""
        self._require_rust()
        payload = self._build({
            "src/lib.rs": "mod a;\nmod b;\nmod c;\n",
            "src/a.rs": "pub struct Widget; impl Widget { pub fn frobnicate(&self) -> i32 { 1 } }\n",
            "src/b.rs": "pub struct Widget; impl Widget { pub fn frobnicate(&self) -> i32 { 2 } }\n",
            "src/c.rs": "use crate::a::Widget;\npub fn caller(){ let w = Widget{}; let _ = w.frobnicate(); }\n",
        })
        calls = self._calls_edges(payload)
        recv = [e for e in calls if "frobnicate" in str(e.get("target", ""))]
        resolved = sum(1 for e in recv if not str(e.get("target", "")).startswith("external::"))
        external = sum(1 for e in recv if str(e.get("target", "")).startswith("external::"))
        wrong_binds = sum(
            1 for e in recv
            if str(e.get("target", "")).startswith("src/b.rs::")  # the wrong-module twin
        )
        print(f"[1p9q5 AC-6] rust receiver calls: resolved={resolved} external={external} "
              f"wrong-module-binds={wrong_binds} (productive same-module binds via tier: 0 — structural)")
        # Faithfulness bar: the wrong-module twin is NEVER bound.
        self.assertEqual(wrong_binds, 0)
        self.assertGreaterEqual(external, 1)


class SwiftClassModuleMergeTests(unittest.TestCase):
    """1316l: Swift class/module merge at index time.

    When a Swift file `Foo.swift` contains a top-level type declaration named
    `Foo` (matching basename) with kind class/struct/actor/enum/protocol,
    the indexer merges the file node and the type node into a single node
    at the file id. The constructor call edge target now resolves correctly
    for `code_callhierarchy`.
    """

    def setUp(self):
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available in test env")
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _nodes(self, payload):
        return payload.get("nodes", [])

    def _calls(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "calls"]

    # AC-2: class Foo in Foo.swift → single merged node at file id.
    def test_class_module_pair_merges_to_file_id(self):
        files = {"Foo.swift": "class Foo {\n    func bar() {}\n}\n"}
        payload = self._build(files)
        nodes = self._nodes(payload)
        node_ids = {n["id"] for n in nodes}
        # Merged node lives at file id.
        self.assertIn("Foo.swift", node_ids)
        # Class id NOT registered.
        self.assertNotIn("Foo.swift::Foo", node_ids)
        merged = next(n for n in nodes if n["id"] == "Foo.swift")
        self.assertEqual(merged["label"], "Foo")
        self.assertEqual(merged["kind"], "class")
        self.assertTrue(merged.get("collapsed_pair"))
        # Children of the class are still registered under the file path.
        self.assertIn("Foo.swift::Foo.bar", node_ids)

    # AC-1: struct Foo in Foo.swift also merges (struct included).
    def test_struct_module_pair_merges(self):
        files = {"Foo.swift": "struct Foo {}\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.swift", node_ids)
        self.assertNotIn("Foo.swift::Foo", node_ids)

    # AC-3: basename mismatch → no merge.
    def test_basename_mismatch_no_merge(self):
        # Foo.swift containing `class FooHelper` (basename `Foo` ≠ class name `FooHelper`).
        files = {"Foo.swift": "class FooHelper {}\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        # Both nodes survive: file (kind=module) + class (kind=class).
        self.assertIn("Foo.swift", node_ids)
        self.assertIn("Foo.swift::FooHelper", node_ids)
        # File node retains module kind.
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.swift")
        self.assertEqual(file_node["kind"], "module")
        self.assertFalse(file_node.get("collapsed_pair", False))

    # AC-3: utility file with no top-level type → no merge.
    def test_function_only_file_no_merge(self):
        files = {"Util.swift": "func helper() {}\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Util.swift", node_ids)
        # File node remains kind=module (no class to merge with).
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Util.swift")
        self.assertEqual(file_node["kind"], "module")

    # AC-5 (field reproducer): constructor call resolves to the merged node.
    def test_field_reproducer_constructor_call_resolves(self):
        files = {
            "Foo.swift": "class Foo {\n    init() {}\n}\n",
            "Bar.swift": "class Bar {\n    func use() {\n        let f = Foo()\n    }\n}\n",
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # Bar.use's outgoing call to Foo resolves to Foo.swift (merged), not external::Foo.
        matches = [
            e for e in calls
            if "Bar.swift" in str(e.get("source", ""))
            and str(e.get("target", "")) == "Foo.swift"
        ]
        self.assertTrue(
            matches,
            f"Constructor call did not resolve to merged Foo.swift node. "
            f"Calls: {[(e.get('source'), e.get('target')) for e in calls]}",
        )

    # Wave 13190: Java file with basename-class pattern IS merged.
    def test_java_basename_class_pattern_merges(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available")
        files = {"Foo.java": "class Foo { void bar() {} }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        # Merged node at file id; class id not registered.
        self.assertIn("Foo.java", node_ids)
        self.assertNotIn("Foo.java::Foo", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.java")
        self.assertEqual(file_node["label"], "Foo")
        self.assertEqual(file_node["kind"], "class")
        self.assertTrue(file_node.get("collapsed_pair"))
        # Method body remains a separate node.
        self.assertIn("Foo.java::Foo.bar", node_ids)

    # Wave 13190: Kotlin file with basename-class pattern IS merged.
    def test_kotlin_basename_class_pattern_merges(self):
        try:
            import tree_sitter_kotlin  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_kotlin not available")
        files = {"Foo.kt": "class Foo { fun bar() {} }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.kt", node_ids)
        self.assertNotIn("Foo.kt::Foo", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.kt")
        self.assertEqual(file_node["label"], "Foo")
        self.assertEqual(file_node["kind"], "class")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 13190: C# file with basename-class pattern IS merged.
    def test_csharp_basename_class_pattern_merges(self):
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available")
        files = {"Foo.cs": "class Foo { public void Bar() {} }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.cs", node_ids)
        self.assertNotIn("Foo.cs::Foo", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.cs")
        self.assertEqual(file_node["label"], "Foo")
        self.assertEqual(file_node["kind"], "class")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 13196: TypeScript file with basename-class merges.
    def test_typescript_basename_class_pattern_merges(self):
        try:
            import tree_sitter_typescript  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_typescript not available")
        files = {"Foo.ts": "export class Foo { bar(): void {} }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.ts", node_ids)
        self.assertNotIn("Foo.ts::Foo", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.ts")
        self.assertEqual(file_node["label"], "Foo")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 13196: JavaScript file with basename-class merges.
    def test_javascript_basename_class_pattern_merges(self):
        try:
            import tree_sitter_javascript  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_javascript not available")
        files = {"Foo.js": "class Foo { bar() {} }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.js", node_ids)
        self.assertNotIn("Foo.js::Foo", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.js")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 13196: Scala file with basename-class merges.
    def test_scala_basename_class_pattern_merges(self):
        try:
            import tree_sitter_scala  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_scala not available")
        files = {"Foo.scala": "class Foo { def bar(): Unit = {} }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.scala", node_ids)
        self.assertNotIn("Foo.scala::Foo", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.scala")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 1319i: Rust file with snake_case basename matches PascalCase type.
    def test_rust_snake_case_basename_merges_via_pascal_conversion(self):
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available")
        # foo_bar.rs contains `struct FooBar` — snake_case file, PascalCase type.
        files = {"foo_bar.rs": "pub struct FooBar { pub x: i32 }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("foo_bar.rs", node_ids)
        self.assertNotIn("foo_bar.rs::FooBar", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "foo_bar.rs")
        self.assertEqual(file_node["label"], "FooBar")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 1319i: Rust file with PascalCase basename (literal match) also merges.
    def test_rust_pascal_case_basename_literal_match_merges(self):
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available")
        files = {"Foo.rs": "pub struct Foo;\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.rs", node_ids)
        self.assertNotIn("Foo.rs::Foo", node_ids)

    # Wave 1319i: Rust file with mismatched type name does not merge.
    def test_rust_basename_mismatch_no_merge(self):
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available")
        files = {"foo.rs": "pub struct Bar;\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        # Neither basename "foo" nor PascalCase "Foo" matches "Bar".
        self.assertIn("foo.rs", node_ids)
        self.assertIn("foo.rs::Bar", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "foo.rs")
        self.assertEqual(file_node["kind"], "module")

    # Wave 1319k: Ruby snake_case basename matches PascalCase class.
    def test_ruby_snake_case_basename_merges_via_pascal_conversion(self):
        try:
            import tree_sitter_ruby  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_ruby not available")
        files = {"foo_bar.rb": "class FooBar\n  def hello\n  end\nend\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("foo_bar.rb", node_ids)
        self.assertNotIn("foo_bar.rb::FooBar", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "foo_bar.rb")
        self.assertEqual(file_node["label"], "FooBar")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 1319k: Ruby file with mismatched class name does not merge.
    def test_ruby_basename_mismatch_no_merge(self):
        try:
            import tree_sitter_ruby  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_ruby not available")
        files = {"foo.rb": "class Bar\nend\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("foo.rb", node_ids)
        self.assertIn("foo.rb::Bar", node_ids)

    # Wave 13196: PHP file with basename-class merges.
    def test_php_basename_class_pattern_merges(self):
        try:
            import tree_sitter_php  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_php not available")
        files = {"Foo.php": "<?php\nclass Foo { public function bar() {} }\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        self.assertIn("Foo.php", node_ids)
        self.assertNotIn("Foo.php::Foo", node_ids)
        file_node = next(n for n in self._nodes(payload) if n["id"] == "Foo.php")
        self.assertTrue(file_node.get("collapsed_pair"))

    # Wave 13190: Java file with multiple top-level types — only basename match merges.
    def test_java_multi_top_level_types_partial_merge(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available")
        # Java allows multiple top-level types in one file (though only one
        # may be public). Basename matches Foo; Bar remains separate.
        files = {"Foo.java": "class Foo {} class Bar {}\n"}
        payload = self._build(files)
        node_ids = {n["id"] for n in self._nodes(payload)}
        # Foo merged into file.
        self.assertIn("Foo.java", node_ids)
        self.assertNotIn("Foo.java::Foo", node_ids)
        # Bar remains as a separate node.
        self.assertIn("Foo.java::Bar", node_ids)


class SwiftReceiverTypeTests(unittest.TestCase):
    """1319g: Swift receiver-type resolution at graph-build time."""

    def setUp(self):
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available")
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _calls(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "calls"]

    def test_swift_typed_local_phantom_routes_to_external(self):
        """`let oos: ObjectOutputStream = ...; oos.writeObject(obj)` routes to
        external::ObjectOutputStream.writeObject, NOT to project JSON.writeObject."""
        files = {
            "JSON.swift": "class JSON { func writeObject(_ obj: Any) {} }\n",
            "JdbcRegistry.swift": (
                "class JdbcRegistry {\n"
                "    func cloneConnectionMap(_ obj: Any) {\n"
                "        let oos: ObjectOutputStream = ObjectOutputStream()\n"
                "        oos.writeObject(obj)\n"
                "    }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        phantom = [
            e for e in calls
            if "JdbcRegistry" in str(e.get("source", ""))
            and "JSON.writeObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertFalse(phantom,
                         f"Phantom Swift edge survived: {[(e.get('source'), e.get('target')) for e in phantom]}")

    def test_swift_self_call_preserves(self):
        """self.method() from within the class preserves the project-internal edge."""
        files = {
            "JSON.swift": (
                "class JSON {\n"
                "    func writeObject(_ obj: Any) {}\n"
                "    func serialize(_ x: Any) { self.writeObject(x) }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # Wave 1316l/13190: Swift class JSON in JSON.swift merges to file id.
        legit = [
            e for e in calls
            if "JSON.swift" in str(e.get("source", ""))
            and "serialize" in str(e.get("source", ""))
            and "writeObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertTrue(legit,
                        f"Swift self-call attribution lost: "
                        f"{[(e.get('source'), e.get('target')) for e in calls]}")


class DominantClassMergeTests(unittest.TestCase):
    """1319o: single-dominant-class merge for Python, JavaScript, TypeScript."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _merged_nodes(self, payload):
        return [n for n in payload.get("nodes", []) if n.get("collapsed_pair")]

    # Python
    def test_python_snake_case_basename_merges_via_pascal_conversion(self):
        payload = self._build({"src/foo_bar.py": "class FooBar:\n    pass\n"})
        merged = self._merged_nodes(payload)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["label"], "FooBar")
        self.assertEqual(merged[0]["id"], "src/foo_bar.py")

    def test_python_pascal_case_basename_literal_match_merges(self):
        payload = self._build({"src/Foo.py": "class Foo:\n    pass\n"})
        merged = self._merged_nodes(payload)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["label"], "Foo")

    def test_python_multi_class_blocked_by_dominance_gate(self):
        payload = self._build({"src/utils.py": "class A: pass\nclass B: pass\nclass C: pass\n"})
        self.assertEqual(len(self._merged_nodes(payload)), 0)

    def test_python_helpers_dont_block_merge(self):
        payload = self._build({"src/foo_bar.py": "class FooBar: pass\ndef helper(): pass\nCONST = 1\n"})
        self.assertEqual(len(self._merged_nodes(payload)), 1)

    def test_python_basename_mismatch_no_merge(self):
        payload = self._build({"src/foo_bar.py": "class Bar:\n    pass\n"})
        self.assertEqual(len(self._merged_nodes(payload)), 0)

    # JavaScript
    def test_javascript_kebab_case_basename_merges_via_pascal_conversion(self):
        payload = self._build({"src/foo-bar.js": "export class FooBar { constructor() {} }\n"})
        merged = self._merged_nodes(payload)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["label"], "FooBar")

    def test_javascript_multi_class_blocked_by_dominance_gate(self):
        payload = self._build({"src/utils.js": "export class A {}\nexport class B {}\nexport class C {}\n"})
        self.assertEqual(len(self._merged_nodes(payload)), 0)

    def test_javascript_export_wrapped_class_counts_toward_dominance(self):
        payload = self._build({"src/FooBar.js": "export default class FooBar {}\n"})
        # export-wrapped class should still count as exactly one top-level class
        # → merge fires when basename matches.
        merged = self._merged_nodes(payload)
        self.assertEqual(len(merged), 1, f"Expected merge for export default class; got {merged}")

    # TypeScript
    def test_typescript_pascal_basename_merges(self):
        payload = self._build({"src/FooBar.ts": "export class FooBar { constructor() {} }\n"})
        merged = self._merged_nodes(payload)
        self.assertEqual(len(merged), 1)

    def test_typescript_kebab_basename_merges_via_pascal_conversion(self):
        payload = self._build({"src/foo-bar.ts": "export class FooBar { constructor() {} }\n"})
        merged = self._merged_nodes(payload)
        self.assertEqual(len(merged), 1)

    def test_typescript_multi_class_blocked_by_dominance_gate(self):
        payload = self._build({"src/utils.ts": "export class A {}\nexport class B {}\nexport class C {}\n"})
        self.assertEqual(len(self._merged_nodes(payload)), 0)


class AnnotationReceiverTypeTests(unittest.TestCase):
    """1319q: receiver-type resolution via PEP 484 / TS / PHP native annotations."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _receiver_edges(self, payload):
        return [e for e in payload.get("edges", []) if e.get("confidence") == "RECEIVER_RESOLVED"]

    # TypeScript
    def test_typescript_typed_local_routes_with_receiver_resolved(self):
        payload = self._build({
            "src/foo.ts": "export class Foo { bar(): void {} }\n",
            "src/bar.ts": "import { Foo } from './foo';\nexport function make() { let foo: Foo = new Foo(); foo.bar(); }\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "bar.ts" in str(e.get("source", "")) and "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"TS typed local edge missing: {self._receiver_edges(payload)}")

    def test_typescript_typed_parameter_routes_with_receiver_resolved(self):
        payload = self._build({
            "src/foo.ts": "export class Foo { bar(): void {} }\n",
            "src/bar.ts": "import { Foo } from './foo';\nexport function make(foo: Foo) { foo.bar(); }\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"TS typed param edge missing: {self._receiver_edges(payload)}")

    def test_typescript_unannotated_local_does_not_receiver_resolve(self):
        payload = self._build({
            "src/foo.ts": "export class Foo { bar(): void {} }\n",
            "src/bar.ts": "import { Foo } from './foo';\nexport function make() { let foo = new Foo(); foo.bar(); }\n",
        })
        # No RECEIVER_RESOLVED edge for foo.bar() when foo is unannotated.
        edges = [e for e in self._receiver_edges(payload) if "bar.ts::make" in str(e.get("source", "")) and ".bar" in str(e.get("target", ""))]
        self.assertEqual(edges, [], f"Unexpected RECEIVER_RESOLVED on unannotated TS local: {edges}")

    # PHP
    def test_php_typed_parameter_routes_with_receiver_resolved(self):
        payload = self._build({
            "src/Foo.php": "<?php\nclass Foo { public function bar() {} }\n",
            "src/Bar.php": "<?php\nclass Bar {\n  public function make(Foo $foo) { $foo->bar(); }\n}\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "Bar.make" in str(e.get("source", "")) and "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"PHP typed param edge missing: {self._receiver_edges(payload)}")

    def test_php_this_call_routes_to_enclosing_class(self):
        payload = self._build({
            "src/Foo.php": "<?php\nclass Foo {\n  public function bar() {}\n  public function call_self() { $this->bar(); }\n}\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "Foo.call_self" in str(e.get("source", "")) and "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"PHP $this->call edge missing: {self._receiver_edges(payload)}")

    # Python
    def test_python_typed_local_routes_with_receiver_resolved(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make():\n    foo: Foo = Foo()\n    foo.bar()\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"Python typed local edge missing: {self._receiver_edges(payload)}")

    def test_python_typed_parameter_routes_with_receiver_resolved(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make(foo: Foo):\n    foo.bar()\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"Python typed param edge missing: {self._receiver_edges(payload)}")

    def test_python_unannotated_local_does_not_receiver_resolve(self):
        # A genuinely untyped receiver (unannotated parameter) never RECEIVER_RESOLVEs.
        # (Wave 1p9q4 repointed this off `foo = Foo()`, which is now a deterministic
        # CONSTRUCTION_RESOLVED signal — see Python1p9q4ReceiverTests.)
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make(foo):\n    foo.bar()\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "bar.py::make" in str(e.get("source", ""))]
        # Self.method and Foo.bar via symbol_lookup may produce EXTRACTED, but no RECEIVER_RESOLVED.
        rr_to_bar = [e for e in edges if "bar" in str(e.get("target", "")).lower()]
        self.assertEqual(rr_to_bar, [], f"Unexpected RECEIVER_RESOLVED on unannotated Python local: {rr_to_bar}")

    # JavaScript (Phase 2a — JSDoc)
    def test_javascript_jsdoc_type_routes_with_receiver_resolved(self):
        payload = self._build({
            "src/foo.js": "export class Foo { bar() {} }\n",
            "src/bar.js": (
                "import { Foo } from './foo.js';\n"
                "export function make() {\n"
                "  /** @type {Foo} */\n"
                "  let foo = createFoo();\n"
                "  foo.bar();\n"
                "}\n"
            ),
        })
        edges = [e for e in self._receiver_edges(payload) if "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"JS JSDoc @type edge missing: {self._receiver_edges(payload)}")

    def test_javascript_no_jsdoc_does_not_receiver_resolve(self):
        payload = self._build({
            "src/foo.js": "export class Foo { bar() {} }\n",
            "src/bar.js": (
                "import { Foo } from './foo.js';\n"
                "export function make() {\n"
                "  let foo = createFoo();\n"
                "  foo.bar();\n"
                "}\n"
            ),
        })
        edges = [e for e in self._receiver_edges(payload) if "bar.js::make" in str(e.get("source", ""))]
        rr_to_bar = [e for e in edges if "bar" in str(e.get("target", "")).lower()]
        self.assertEqual(rr_to_bar, [], f"Unexpected RECEIVER_RESOLVED on unannotated JS local: {rr_to_bar}")

    def test_python_optional_annotation_unwraps_to_inner_type(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from typing import Optional\nfrom src.foo import Foo\ndef make():\n    foo: Optional[Foo] = None\n    foo.bar()\n",
        })
        edges = [e for e in self._receiver_edges(payload) if "Foo.bar" in str(e.get("target", ""))]
        self.assertTrue(edges, f"Python Optional[Foo] edge missing: {self._receiver_edges(payload)}")


class Python1p9q4ReceiverTests(unittest.TestCase):
    """1p9q4: Python receiver resolution from annotated attributes, string
    annotations, and constructor assignments — the residue that pre-1p9q4 stayed
    `external::`. Two deterministic AST-local signals feed the receiver-type
    table: annotations (RECEIVER_RESOLVED) and constructor assignments
    (CONSTRUCTION_RESOLVED). Unique-match-or-drop; conflicting evidence demotes;
    no inheritance/MRO walk. Every positive has a faithfulness twin."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _call_confs(self, payload, src_sub, tgt_sub):
        """Confidences of `calls` edges from src_sub to a PROJECT node (non-external::)
        whose id contains tgt_sub. Project bind = a real target path, not `external::`."""
        return [
            e.get("confidence")
            for e in payload.get("edges", [])
            if e.get("relation") == "calls"
            and src_sub in str(e.get("source", ""))
            and tgt_sub in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]

    def _ext_call_confs(self, payload, src_sub, tgt_sub):
        """Confidences of `calls` edges from src_sub to an UNRESOLVED (`external::`)
        target whose id contains tgt_sub. Wave 1p9q8: an unresolved edge — a typed
        receiver whose qualified name is not in `symbol_lookup` (method absent from
        the resolved class, or an ambiguous cross-file same-name twin) — must carry
        EXTRACTED, never the receiver/construction resolution confidence."""
        return [
            e.get("confidence")
            for e in payload.get("edges", [])
            if e.get("relation") == "calls"
            and src_sub in str(e.get("source", ""))
            and tgt_sub in str(e.get("target", ""))
            and str(e.get("target", "")).startswith("external::")
        ]

    # ---- AC-1: annotation signal (attributes + string forward refs) ----
    def test_annotated_self_attr_in_init_resolves_receiver(self):
        payload = self._build({
            "src/dep.py": "class Dep:\n    def bar(self): pass\n",
            "src/svc.py": (
                "from src.dep import Dep\n"
                "class Service:\n"
                "    def __init__(self):\n"
                "        self.dep: Dep = build()\n"
                "    def execute(self):\n"
                "        self.dep.bar()\n"
            ),
        })
        confs = self._call_confs(payload, "svc.py::Service.execute", "dep.py::Dep.bar")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"annotated self-attr must RECEIVER_RESOLVED: {confs}")

    def test_class_body_annotated_attr_resolves_receiver(self):
        payload = self._build({
            "src/dep.py": "class Dep:\n    def bar(self): pass\n",
            "src/svc.py": (
                "from src.dep import Dep\n"
                "class Service:\n"
                "    dep: Dep\n"
                "    def execute(self):\n"
                "        self.dep.bar()\n"
            ),
        })
        confs = self._call_confs(payload, "svc.py::Service.execute", "dep.py::Dep.bar")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"class-body annotated attr must RECEIVER_RESOLVED: {confs}")

    def test_string_forward_ref_annotation_resolves_receiver(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make(foo: 'Foo'):\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"string forward-ref annotation must resolve: {confs}")

    def test_string_optional_forward_ref_unwraps(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make(foo: 'Optional[Foo]'):\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"string Optional[Foo] forward-ref must unwrap: {confs}")

    # ---- AC-2: construction signal (local, self.attr, module-level) ----
    def test_local_construction_resolves_construction(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make():\n    foo = Foo()\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, ["CONSTRUCTION_RESOLVED"], f"local `foo = Foo()` must CONSTRUCTION_RESOLVED: {confs}")

    def test_self_attr_construction_resolves_construction(self):
        payload = self._build({
            "src/dep.py": "class Dep:\n    def bar(self): pass\n",
            "src/svc.py": (
                "from src.dep import Dep\n"
                "class Service:\n"
                "    def __init__(self):\n"
                "        self.dep = Dep()\n"
                "    def execute(self):\n"
                "        self.dep.bar()\n"
            ),
        })
        confs = self._call_confs(payload, "svc.py::Service.execute", "dep.py::Dep.bar")
        self.assertEqual(confs, ["CONSTRUCTION_RESOLVED"], f"self.dep = Dep() must CONSTRUCTION_RESOLVED: {confs}")

    def test_module_level_construction_resolves_construction(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\nfoo = Foo()\ndef make():\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, ["CONSTRUCTION_RESOLVED"], f"module-level `foo = Foo()` must CONSTRUCTION_RESOLVED: {confs}")

    def test_annotation_and_construction_same_type_prefers_receiver(self):
        # Both signals agree on the type → annotation (stronger) sets RECEIVER_RESOLVED.
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make():\n    foo: Foo = Foo()\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"annotation must win over construction on agreement: {confs}")

    # ---- AC-3: faithfulness negatives (drop) ----
    def test_conflicting_reassignment_demotes(self):
        payload = self._build({
            "src/multi.py": "class A:\n    def amethod(self): pass\nclass B:\n    def bmethod(self): pass\n",
            "src/bar.py": "from src.multi import A, B\ndef make():\n    x = A()\n    x = B()\n    x.amethod()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "amethod")
        self.assertEqual(confs, [], f"conflicting reassignment must demote (no bind): {confs}")

    def test_non_optional_union_annotation_does_not_bind(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from typing import Union\nfrom src.foo import Foo\ndef make(foo: Union[Foo, int]):\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, [], f"multi-type Union must not bind: {confs}")

    def test_pep604_multi_union_does_not_bind(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\nclass Baz:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo, Baz\ndef make(foo: Foo | Baz):\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, [], f"PEP 604 multi union must not bind: {confs}")

    def test_getattr_receiver_does_not_bind(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make(foo: Foo):\n    getattr(foo, 'x').bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, [], f"getattr()-chained receiver must not bind: {confs}")

    def test_star_imported_class_not_construction_typed(self):
        # A star-imported name is not in import_aliases (only `*` is), so it is
        # never a bindable construction type — never guess through a star import.
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import *\ndef make():\n    x = Foo()\n    x.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, [], f"star-imported class must not construction-type: {confs}")

    def test_method_absent_from_resolved_class_stays_external(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make(foo: Foo):\n    foo.missing()\n",
        })
        # Typed receiver, but Foo has no `missing` → no project bind (stays external::).
        confs = self._call_confs(payload, "bar.py::make", "missing")
        self.assertEqual(confs, [], f"method absent from class must stay external: {confs}")
        # Wave 1p9q8: the unresolved `external::Foo.missing` edge must be honest —
        # EXTRACTED, not the RECEIVER_RESOLVED that the typed receiver would suggest.
        ext = self._ext_call_confs(payload, "bar.py::make", "Foo.missing")
        self.assertEqual(ext, ["EXTRACTED"], f"unresolved external edge must be EXTRACTED, not resolved: {ext}")

    def test_ambiguous_cross_file_twin_stays_external(self):
        # `Dup` is defined in two files and NOT imported into c.py → the annotated
        # receiver's `external::Dup.go` has two candidates → not unique → external.
        payload = self._build({
            "src/a.py": "class Dup:\n    def go(self): pass\n",
            "src/b.py": "class Dup:\n    def go(self): pass\n",
            "src/c.py": "def make(d: Dup):\n    d.go()\n",
        })
        confs = self._call_confs(payload, "c.py::make", ".go")
        self.assertEqual(confs, [], f"ambiguous cross-file twin must stay external: {confs}")
        # Wave 1p9q8: the ambiguous `external::Dup.go` edge (two candidate classes,
        # not unique) is UNRESOLVED — it must carry EXTRACTED, not RECEIVER_RESOLVED.
        ext = self._ext_call_confs(payload, "c.py::make", "Dup.go")
        self.assertEqual(ext, ["EXTRACTED"], f"ambiguous twin external edge must be EXTRACTED: {ext}")

    def test_construction_from_non_class_factory_does_not_bind(self):
        payload = self._build({
            "src/bar.py": "def factory():\n    pass\ndef make():\n    x = factory()\n    x.run()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", ".run")
        self.assertEqual(confs, [], f"construction from a same-file function must not bind: {confs}")

    def test_module_type_shadowed_by_local_param_does_not_bind(self):
        # A module global `foo = Foo()` is shadowed by a same-named untyped
        # parameter → the module type must not leak into the shadowed scope.
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\nfoo = Foo()\ndef make(foo):\n    foo.bar()\n",
        })
        confs = self._call_confs(payload, "bar.py::make", "foo.py::Foo.bar")
        self.assertEqual(confs, [], f"shadowed module global must not bind: {confs}")

    # ---- Interaction with 1p7dg promotion: no double-labeling ----
    def test_no_double_labeling_with_1p7dg_self_promotion(self):
        # A `self.helper()` bare call (1p7dg self-promotion → RECEIVER_RESOLVED)
        # and a construction `d = Dep(); d.bar()` (CONSTRUCTION_RESOLVED) coexist:
        # each call yields exactly ONE correctly-labeled edge, no duplicate.
        payload = self._build({
            "src/dep.py": "class Dep:\n    def bar(self): pass\n",
            "src/svc.py": (
                "from src.dep import Dep\n"
                "class Service:\n"
                "    def helper(self): pass\n"
                "    def execute(self):\n"
                "        self.helper()\n"
                "        d = Dep()\n"
                "        d.bar()\n"
            ),
        })
        helper = self._call_confs(payload, "svc.py::Service.execute", "svc.py::Service.helper")
        run = self._call_confs(payload, "svc.py::Service.execute", "dep.py::Dep.bar")
        self.assertEqual(helper, ["RECEIVER_RESOLVED"], f"self.helper() must be single RECEIVER_RESOLVED: {helper}")
        self.assertEqual(run, ["CONSTRUCTION_RESOLVED"], f"d.bar() must be single CONSTRUCTION_RESOLVED: {run}")


class PythonConfidencePromotionTests(unittest.TestCase):
    """1p7dg: v23-style confidence promotion for Python. A call that binds a
    UNIQUE project node BY CONSTRUCTION — enclosing-class method (`self`/`cls`),
    same-file bare def, qualified `Owner.method`, or unique (`len==1`) cross-file
    simple name — lands RECEIVER_RESOLVED, not EXTRACTED, even though no receiver
    TYPE was needed. These binds were already correct; only the confidence label
    was conservatively under-tagged (the documented TS/JS v23 situation; spike:
    6,392 same-file + 552 cross-file Python edges on the self-host graph).

    Faithfulness: a guessed receiver (unannotated local `foo.bar()`) emits no
    edge and is never promoted; an ambiguous (`len>1`) simple name is not
    uniquely bound, so it stays external/EXTRACTED — the existing
    `symbol_lookup`/`simple_name_index` uniqueness gates are unchanged, only the
    label on an already-unique bind moves."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _confs(self, payload, src_sub, tgt_sub):
        return [
            e.get("confidence")
            for e in payload.get("edges", [])
            if e.get("relation") == "calls"
            and src_sub in str(e.get("source", ""))
            and tgt_sub in str(e.get("target", ""))
        ]

    def test_self_method_call_promoted(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def helper(self): pass\n    def run(self):\n        self.helper()\n",
        })
        confs = self._confs(payload, "Foo.run", "Foo.helper")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"self.helper() not promoted: {confs}")

    def test_same_file_bare_call_promoted(self):
        payload = self._build({
            "src/foo.py": "def helper(): pass\ndef run():\n    helper()\n",
        })
        confs = self._confs(payload, "foo.py::run", "foo.py::helper")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"same-file helper() not promoted: {confs}")

    def test_qualified_owner_method_promoted(self):
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\ndef run():\n    Foo.bar(None)\n",
        })
        confs = self._confs(payload, "foo.py::run", "Foo.bar")
        self.assertEqual(confs, ["RECEIVER_RESOLVED"], f"Owner.method() not promoted: {confs}")

    def test_cross_file_explicit_import_promoted(self):
        # Wave 1p7dg cross-file pass: a cross-file call via an explicit
        # `from x import y` resolves to the project node through an exact-unique
        # rewrite branch (qualified_index / import-edge disambiguation, len==1) —
        # now promoted EXTRACTED->RECEIVER_RESOLVED (language-agnostic). The bind
        # is exact-by-name; the target is unchanged, only the confidence label.
        payload = self._build({
            "src/a.py": "def uniquefn(): pass\n",
            "src/b.py": "from src.a import uniquefn\ndef run():\n    uniquefn()\n",
        })
        confs = self._confs(payload, "b.py::run", "uniquefn")
        self.assertTrue(confs, f"cross-file call edge missing entirely: {confs}")
        self.assertIn("RECEIVER_RESOLVED", confs, f"exact cross-file bind not promoted: {confs}")

    def test_unannotated_receiver_guess_not_promoted(self):
        # FAITHFULNESS: a genuinely untyped receiver (unannotated parameter, no
        # constructor assignment) is a receiver-type guess — it must NOT
        # bind/promote (no type is known). (Wave 1p9q4 repointed this fixture off
        # `foo = Foo()`, which is now a deterministic CONSTRUCTION_RESOLVED signal;
        # the construction path is covered positively in Python1p9q4ReceiverTests.)
        payload = self._build({
            "src/foo.py": "class Foo:\n    def bar(self): pass\n",
            "src/bar.py": "from src.foo import Foo\ndef make(foo):\n    foo.bar()\n",
        })
        confs = self._confs(payload, "bar.py::make", "Foo.bar")
        self.assertNotIn("RECEIVER_RESOLVED", confs, f"guessed receiver wrongly promoted: {confs}")
        self.assertEqual(confs, [], f"guessed receiver should emit no Foo.bar edge: {confs}")

    def test_ambiguous_cross_file_simple_name_not_promoted(self):
        # FAITHFULNESS: two project defs of `dup` → `simple_name_index['dup']`
        # has len 2 → no unique bind → not promoted (stays external/EXTRACTED).
        payload = self._build({
            "src/a.py": "def dup(): pass\n",
            "src/b.py": "def dup(): pass\n",
            "src/c.py": "import src.a\nimport src.b\ndef run():\n    src.a.dup()\n",
        })
        # The ambiguous bare leaf must never be RECEIVER_RESOLVED via simple-name.
        rr = [
            e for e in payload.get("edges", [])
            if e.get("relation") == "calls"
            and "c.py::run" in str(e.get("source", ""))
            and e.get("confidence") == "RECEIVER_RESOLVED"
            and "dup" in str(e.get("target", "")).lower()
            and not str(e.get("target", "")).startswith("src/a.py")
        ]
        self.assertEqual(rr, [], f"ambiguous simple-name wrongly promoted: {rr}")


class CrossLanguageSameFilePromotionTests(unittest.TestCase):
    """1p7dg: the TS/JS symbol-table promotion (v23) widened to ALL tree-sitter
    languages. A same-file call that the per-language receiver resolver does not
    resolve (e.g. a bare same-class call) but `_ts_resolve_target` binds to a
    unique same-file node lands RECEIVER_RESOLVED, not EXTRACTED. Confidence
    relabel only — the target is the same unique bind the resolver already made."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _confs(self, payload, src_sub, tgt_sub):
        return [
            e.get("confidence")
            for e in payload.get("edges", [])
            if e.get("relation") == "calls"
            and src_sub in str(e.get("source", ""))
            and tgt_sub in str(e.get("target", ""))
        ]

    def test_java_same_file_bare_call_promoted(self):
        payload = self._build({
            "src/A.java": "class A {\n  void helper() {}\n  void run() { helper(); }\n}\n",
        })
        confs = self._confs(payload, "A.java::A.run", "A.helper")
        self.assertTrue(confs, f"Java same-file call edge missing: {confs}")
        self.assertNotIn("EXTRACTED", confs, f"Java same-file bind not promoted: {confs}")

    def test_swift_same_file_bare_call_promoted(self):
        payload = self._build({
            "src/A.swift": "class A {\n  func helper() {}\n  func run() { helper() }\n}\n",
        })
        confs = self._confs(payload, "A.swift::A.run", "A.helper")
        self.assertTrue(confs, f"Swift same-file call edge missing: {confs}")
        self.assertNotIn("EXTRACTED", confs, f"Swift same-file bind not promoted: {confs}")


class ConfigKeyReaderEdgeTests(unittest.TestCase):
    """1p7dh: config-key -> reader edges. A `.get("KEY")` / `cfg["KEY"]` literal
    that matches a config-key node (`file.json::key`) emits a `reads_config`
    edge at LITERAL_DERIVED confidence. Self-bounding + faithful: an unmatched
    literal emits nothing; an ambiguous one (same key in >1 config file) is
    dropped rather than bound to the wrong twin."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _reads_config(self, payload):
        return [
            e for e in payload.get("edges", [])
            if e.get("relation") == "reads_config"
        ]

    def test_get_literal_emits_reads_config_edge(self):
        payload = self._build({
            "settings/app-config.json": '{"factor_review_policy": "strict"}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"factor_review_policy\")\n",
        })
        edges = self._reads_config(payload)
        self.assertTrue(edges, f"no reads_config edge emitted: {[e for e in payload.get('edges', []) if e.get('relation') != 'defines']}")
        e = edges[0]
        self.assertEqual(e.get("confidence"), "LITERAL_DERIVED", e)
        self.assertIn("loader.py::load", str(e.get("source", "")))
        self.assertIn("app-config.json::factor_review_policy", str(e.get("target", "")))

    def test_subscript_literal_emits_reads_config_edge(self):
        payload = self._build({
            "settings/app-config.json": '{"timeout_seconds": 30}\n',
            "src/loader.py": "def load(cfg):\n    return cfg[\"timeout_seconds\"]\n",
        })
        edges = self._reads_config(payload)
        self.assertTrue(edges, "no reads_config edge for subscript read")
        self.assertIn("app-config.json::timeout_seconds", str(edges[0].get("target", "")))

    def test_unmatched_literal_emits_no_edge(self):
        payload = self._build({
            "settings/app-config.json": '{"factor_review_policy": "strict"}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"unmatched_config_key\")\n",
        })
        self.assertEqual(self._reads_config(payload), [], "unmatched literal should emit no edge")

    def test_non_config_json_not_bound(self):
        # FAITHFULNESS: a data/fixture .json (no config/profile in name) is not a
        # config surface — a coincidental key match must NOT bind.
        payload = self._build({
            "data/retrieval_eval.json": '{"distinctive_key": 1}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"distinctive_key\")\n",
        })
        self.assertEqual(self._reads_config(payload), [], "non-config JSON should not bind")

    def test_generic_key_not_bound(self):
        # FAITHFULNESS: a non-distinctive bare key (<10 chars, no underscore) is
        # too generic to bind even on a config file.
        payload = self._build({
            "settings/app-config.json": '{"kind": "x"}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"kind\")\n",
        })
        self.assertEqual(self._reads_config(payload), [], "generic key should not bind")

    def test_ambiguous_config_key_not_bound(self):
        # FAITHFULNESS: the same key in two config files → ambiguous → no edge.
        payload = self._build({
            "settings/a-config.json": '{"shared_setting_key": 1}\n',
            "settings/b-config.json": '{"shared_setting_key": 2}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"shared_setting_key\")\n",
        })
        self.assertEqual(self._reads_config(payload), [], "ambiguous config key should not bind")


class StructuralNodeCallGuardTests(unittest.TestCase):
    """1wpai AC-1/AC-2: a `calls` edge never targets a structural data node.

    Cross-file simple-name resolution used to rewrite an external call to the
    only project node sharing that simple name, even when the node was a JSON
    key. The live graph carried 123 such edges, re-derived across a rebuild of both
    sides, of which the `os.cpu_count()`
    family is the reproduced example. `kind` cannot discriminate: config-key
    nodes are minted with kind "class" (wave 1p7dh), the same kind a
    constructible class carries.
    """

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _calls(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "calls"]

    def test_cpu_count_call_keeps_its_external_target(self):
        # AC-1, the reproduced defect. A unique JSON key named `cpu_count`
        # must not capture `os.cpu_count()`.
        payload = self._build({
            "evidence/freeze.json": '{"environment": {"cpu_count": 8}}\n',
            "src/helpers.py": "def unrelated():\n    return 0\n",
            "src/caps.py": "import helpers\n\n\ndef cap():\n    return helpers.cpu_count()\n",
        })
        targets = [e["target"] for e in self._calls(payload)]
        bound = [t for t in targets if "freeze.json" in t]
        self.assertEqual(bound, [], f"a JSON key captured a call: {targets}")
        self.assertTrue(
            any(t.startswith("external::") and t.endswith("cpu_count") for t in targets),
            f"the external target was not preserved: {targets}",
        )

    def test_same_class_holds_for_yaml_and_documentation_collisions(self):
        # AC-2: the same root cause across the other structural node kinds.
        for rel, content in (
            ("conf/settings.yml", "environment:\n  cpu_count: 8\n"),
            ("conf/app-config.json", '{"environment": {"cpu_count": 8}}\n'),
        ):
            with self.subTest(structural_file=rel):
                self.tearDown()
                self.tmp = tempfile.TemporaryDirectory()
                self.root = Path(self.tmp.name)
                payload = self._build({
                    rel: content,
                    "src/helpers.py": "def unrelated():\n    return 0\n",
                    "src/caps.py": "import helpers\n\n\ndef cap():\n    return helpers.cpu_count()\n",
                })
                bound = [e["target"] for e in self._calls(payload)
                         if rel.rsplit("/", 1)[-1] in e["target"]]
                self.assertEqual(bound, [], f"{rel} captured a call")

    def test_a_real_project_function_of_the_same_name_still_binds(self):
        # The guard must not be a blunt instrument: an actual project callable
        # sharing the simple name is still the right target.
        payload = self._build({
            "src/util.py": "def cpu_count():\n    return 8\n",
            "src/caps.py": "from util import cpu_count\n\n\ndef cap():\n    return cpu_count()\n",
        })
        targets = [e["target"] for e in self._calls(payload)]
        self.assertTrue(
            any(t.endswith("util.py::cpu_count") for t in targets),
            f"a real project callable was not bound: {targets}",
        )

    def test_incremental_merge_agrees_with_the_full_build(self):
        # 1wpai AC-5: the guard runs in the finalize bind, which the incremental
        # merge path also reaches. A divergence there would leave phantom edges
        # in a repository that never does a full rebuild.
        files = {
            "evidence/freeze.json": '{"environment": {"cpu_count": 8}}\n',
            "src/helpers.py": "def unrelated():\n    return 0\n",
            "src/caps.py": "import helpers\n\n\ndef cap():\n    return helpers.cpu_count()\n",
        }
        full = self._build(files)
        full_calls = sorted(
            (e["source"], e["target"]) for e in self._calls(full)
        )
        # Second pass: same corpus, only the code file presented as changed.
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            paths.append(path)
            meta[rel] = {"hash": content}
        incremental = self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed={"src/caps.py"}, removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )
        inc_calls = sorted(
            (e["source"], e["target"]) for e in self._calls(incremental)
        )
        self.assertEqual(full_calls, inc_calls, "incremental merge diverged from the full build")
        self.assertEqual(
            [t for _s, t in inc_calls if "freeze.json" in t], [],
            "the incremental path admitted a structural-node call target",
        )

    def test_guard_is_load_bearing(self):
        # DELETION CHECK. Neutralise the predicate the guard calls and the
        # phantom returns: this proves the guard, not the fixture, is what
        # keeps the JSON key out of the call graph.
        #
        # Wave 1wpie: the receiver is a plain parameter, deliberately NOT an
        # imported module. An `import os` + `os.cpu_count()` fixture now has a
        # SECOND guard standing in the way (the import-head authority rule),
        # so neutralising this one alone would no longer restore the phantom
        # and the check would silently stop proving anything -- which is
        # exactly what it reported when the second guard landed.
        original = self.mod._is_json_config_node_id
        self.mod._is_json_config_node_id = lambda node_id: False
        try:
            payload = self._build({
                "evidence/freeze.json": '{"environment": {"cpu_count": 8}}\n',
                "src/helpers.py": "def unrelated():\n    return 0\n",
                "src/caps.py": "import helpers\n\n\ndef cap():\n    return helpers.cpu_count()\n",
            })
            bound = [e["target"] for e in self._calls(payload) if "freeze.json" in e["target"]]
        finally:
            self.mod._is_json_config_node_id = original
        self.assertTrue(
            bound,
            "with the guard neutralised the phantom edge did not return, so the "
            "test proves nothing about the guard",
        )


class ConfigTargetExclusionTests(unittest.TestCase):
    """1wpai AC-3/AC-4: the three target-side exclusions, each proven alone.

    The live corpus cannot separate their contributions (both false files sit
    under a fixture root), so each lever gets its own fixture, and the positive
    controls prove the repair is precision-only rather than a recall cut.
    """

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _reads_config(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "reads_config"]

    def test_schema_document_is_not_a_config_target(self):
        # The key is deliberately NOT schema meta-vocabulary and NOT under a
        # fixture root, so this cell isolates the schema-basename lever. With a
        # meta-vocabulary key the meta lever suppresses the edge first and this
        # test passes even with the basename lever deleted, which is exactly the
        # vacuity delivery review caught.
        payload = self._build({
            "specs/config-format.schema.json": '{"factor_review_policy": "strict"}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"factor_review_policy\")\n",
        })
        self.assertEqual(self._reads_config(payload), [], "a schema document bound as config")

    def test_deletion_check_schema_lever_is_load_bearing(self):
        # Neutralise ONLY the schema-document predicate; the binding must return.
        original = self.mod._is_json_schema_document
        self.mod._is_json_schema_document = lambda file_part: False
        try:
            payload = self._build({
                "specs/config-format.schema.json": '{"factor_review_policy": "strict"}\n',
                "src/loader.py": "def load(cfg):\n    return cfg.get(\"factor_review_policy\")\n",
            })
            edges = self._reads_config(payload)
        finally:
            self.mod._is_json_schema_document = original
        self.assertTrue(
            edges,
            "with the schema lever neutralised the binding did not return, so the "
            "test above is satisfied by a different lever and proves nothing",
        )

    def test_deletion_check_fixture_root_lever_is_load_bearing(self):
        original = self.mod._is_test_fixture_path
        self.mod._is_test_fixture_path = lambda file_part: False
        try:
            payload = self._build({
                "tests/fixtures/sample-config.json": '{"factor_review_policy": "strict"}\n',
                "src/loader.py": "def load(cfg):\n    return cfg.get(\"factor_review_policy\")\n",
            })
            edges = self._reads_config(payload)
        finally:
            self.mod._is_test_fixture_path = original
        self.assertTrue(edges, "the fixture-root lever is not what suppressed the binding")

    def test_deletion_check_meta_vocabulary_lever_is_load_bearing(self):
        original = self.mod._is_schema_meta_vocabulary
        self.mod._is_schema_meta_vocabulary = lambda literal: False
        try:
            payload = self._build({
                "settings/app-config.json": '{"properties.connections.additionalProperties": 1}\n',
                "src/loader.py":
                    "def load(cfg):\n"
                    "    return cfg.get(\"properties.connections.additionalProperties\")\n",
            })
            edges = self._reads_config(payload)
        finally:
            self.mod._is_schema_meta_vocabulary = original
        self.assertTrue(
            edges,
            "the dotted-leaf half of the meta-vocabulary rule is not load-bearing, "
            "so the key it exists for is unreachable",
        )

    def test_schema_meta_vocabulary_never_binds_bare_or_dotted(self):
        # The dotted half is load-bearing: on the real corpus the key that needs
        # it never appears bare.
        for literal in ("additionalProperties", "properties.connections.additionalProperties"):
            with self.subTest(literal=literal):
                self.tearDown()
                self.tmp = tempfile.TemporaryDirectory()
                self.root = Path(self.tmp.name)
                payload = self._build({
                    "settings/app-config.json": '{"%s": 1}\n' % literal,
                    "src/loader.py": "def load(cfg):\n    return cfg.get(%r)\n" % literal,
                })
                self.assertEqual(
                    self._reads_config(payload), [],
                    f"schema meta-vocabulary {literal!r} bound as a config key",
                )

    def test_fixture_tree_is_not_a_config_target(self):
        payload = self._build({
            "tests/fixtures/sample-config.json": '{"factor_review_policy": "strict"}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"factor_review_policy\")\n",
        })
        self.assertEqual(self._reads_config(payload), [], "a fixture bound as config")

    def test_a_config_file_that_declares_a_schema_still_binds(self):
        # OFF-CORPUS CONTROL. Real project config routinely carries `$schema`
        # (a genuine tsconfig.json does), so "declares a schema" must not be
        # read as "is a schema". This ships to every target repository, where
        # the wrong rule would silently delete true edges.
        payload = self._build({
            "settings/app-config.json":
                '{"$schema": "https://json.schemastore.org/x.json",'
                ' "factor_review_policy": "strict"}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"factor_review_policy\")\n",
        })
        edges = self._reads_config(payload)
        self.assertTrue(edges, "a config file declaring a schema lost its edge")
        self.assertIn("app-config.json::factor_review_policy", str(edges[0].get("target", "")))

    def test_ordinary_config_key_outside_a_fixture_tree_still_binds(self):
        # The positive control for the fixture lever.
        payload = self._build({
            "settings/app-config.json": '{"factor_review_policy": "strict"}\n',
            "src/loader.py": "def load(cfg):\n    return cfg.get(\"factor_review_policy\")\n",
        })
        self.assertTrue(self._reads_config(payload), "an ordinary config key lost its edge")


class JavaConfigReaderEdgeTests(unittest.TestCase):
    """1p7dh: `reads_config` extended to Java/Spring FILE config. A
    `.properties`/`.yml`/`.yaml` config key becomes a config-key node
    (`file::dotted.key`); a Java `@Value("${key}")` annotation or an
    `Environment.getProperty("key")` call captures the key as a config-read
    candidate; the language-agnostic finalize pass binds them on a unique
    config-file + distinctive-key match (LITERAL_DERIVED confidence). Faithful:
    an unmatched key emits nothing; a non-config `.yml` is not a config surface."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _reads_config(self, payload):
        return [
            e for e in payload.get("edges", [])
            if e.get("relation") == "reads_config"
        ]

    def test_yaml_value_annotation_emits_reads_config_edge(self):
        payload = self._build({
            "src/main/resources/application.yml": (
                "spring:\n"
                "  datasource:\n"
                "    url: jdbc:postgresql://localhost/db\n"
            ),
            "src/main/java/Db.java": (
                "class Db {\n"
                "  @Value(\"${spring.datasource.url}\")\n"
                "  private String url;\n"
                "}\n"
            ),
        })
        edges = self._reads_config(payload)
        self.assertTrue(edges, f"no reads_config edge: {[e for e in payload.get('edges', []) if e.get('relation') != 'defines']}")
        e = edges[0]
        self.assertEqual(e.get("confidence"), "LITERAL_DERIVED", e)
        # Reader = the enclosing class node; a single basename-matching dominant
        # class (`Db` in `Db.java`) collapses into the file/module node, so the
        # surviving carrier is the file id rather than `Db.java::Db`.
        self.assertIn("Db.java", str(e.get("source", "")))
        self.assertIn("application.yml::spring.datasource.url", str(e.get("target", "")))

    def test_properties_getproperty_emits_reads_config_edge(self):
        payload = self._build({
            "src/main/resources/application.properties": (
                "aceiss.api.endpoint=https://api.example.com\n"
            ),
            "src/main/java/Client.java": (
                "class Client {\n"
                "  String resolve(org.springframework.core.env.Environment env) {\n"
                "    return env.getProperty(\"aceiss.api.endpoint\");\n"
                "  }\n"
                "}\n"
            ),
        })
        edges = self._reads_config(payload)
        self.assertTrue(edges, "no reads_config edge for getProperty read")
        self.assertIn("application.properties::aceiss.api.endpoint", str(edges[0].get("target", "")))

    def test_value_default_separator_key_extraction(self):
        # `${key:default}` → the key is the part before the ':' default separator.
        payload = self._build({
            "src/main/resources/application.yml": (
                "app:\n"
                "  retry:\n"
                "    count: 3\n"
            ),
            "src/main/java/Retry.java": (
                "class Retry {\n"
                "  @Value(\"${app.retry.count:5}\")\n"
                "  private int count;\n"
                "}\n"
            ),
        })
        edges = self._reads_config(payload)
        self.assertTrue(edges, "no reads_config edge for ${key:default}")
        self.assertIn("application.yml::app.retry.count", str(edges[0].get("target", "")))

    def test_unmatched_value_key_emits_no_edge(self):
        # FAITHFULNESS: a @Value placeholder with no matching config node → no edge.
        payload = self._build({
            "src/main/resources/application.yml": (
                "spring:\n"
                "  datasource:\n"
                "    url: x\n"
            ),
            "src/main/java/Db.java": (
                "class Db {\n"
                "  @Value(\"${unmatched.key.absent}\")\n"
                "  private String v;\n"
                "}\n"
            ),
        })
        self.assertEqual(self._reads_config(payload), [], "unmatched @Value key should emit no edge")

    def test_non_config_yaml_not_bound(self):
        # FAITHFULNESS: a `.yml` whose basename is not application/bootstrap/config/
        # profile is not a config surface — a coincidental key match must NOT bind.
        payload = self._build({
            "src/main/resources/fixtures.yml": (
                "spring:\n"
                "  datasource:\n"
                "    url: x\n"
            ),
            "src/main/java/Db.java": (
                "class Db {\n"
                "  @Value(\"${spring.datasource.url}\")\n"
                "  private String url;\n"
                "}\n"
            ),
        })
        self.assertEqual(self._reads_config(payload), [], "non-config .yml should not bind")


class OtelInstrumentsPropertyTests(unittest.TestCase):
    """1p7dh: OTel `TypeInstrumentation.typeMatcher()` ByteBuddy matcher target
    strings are captured as an `instruments` node PROPERTY on the instrumentation
    class (descriptive metadata, not an edge — the targets are third-party types
    by design). Method/parameter matchers in `transform()` are excluded."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _instruments(self, payload):
        # Collect the `instruments` property wherever it landed (the carrier may
        # be the `::Class` node or, when the dominant class collapsed into it,
        # the file/module node).
        return {n["id"]: n["instruments"] for n in payload.get("nodes", []) if n.get("instruments")}

    def test_type_matcher_string_captured_as_instruments(self):
        payload = self._build({
            "src/FooInstrumentation.java": (
                "class FooInstrumentation {\n"
                "  public ElementMatcher typeMatcher() {\n"
                "    return named(\"org.hibernate.boot.Metadata\");\n"
                "  }\n"
                "}\n"
            ),
        })
        got = self._instruments(payload)
        self.assertEqual(list(got.values()), [["org.hibernate.boot.Metadata"]], got)

    def test_multiple_matchers_captured(self):
        payload = self._build({
            "src/Bar.java": (
                "class Bar {\n"
                "  public ElementMatcher typeMatcher() {\n"
                "    return named(\"a.b.Foo\").or(nameStartsWith(\"a.c\"));\n"
                "  }\n"
                "}\n"
            ),
        })
        got = self._instruments(payload)
        self.assertEqual(list(got.values()), [["a.b.Foo", "a.c"]], got)

    def test_transform_method_matcher_not_captured(self):
        # FAITHFULNESS scope: a matcher in transform() is a method-name matcher,
        # not a type target — it must NOT land in `instruments`.
        payload = self._build({
            "src/Baz.java": (
                "class Baz {\n"
                "  public ElementMatcher typeMatcher() {\n"
                "    return named(\"a.b.Target\");\n"
                "  }\n"
                "  public void transform(TypeTransformer t) {\n"
                "    t.applyAdviceToMethod(named(\"doStuff\"), \"AdviceClass\");\n"
                "  }\n"
                "}\n"
            ),
        })
        got = self._instruments(payload)
        self.assertEqual(list(got.values()), [["a.b.Target"]], f"transform() matcher leaked: {got}")

    def test_named_one_of_multi_arg_captured(self):
        # `namedOneOf("A","B")` carries multiple type targets — capture all.
        payload = self._build({
            "src/Multi.java": (
                "class Multi {\n"
                "  public ElementMatcher typeMatcher() {\n"
                "    return namedOneOf(\"a.b.Foo\", \"a.b.Bar\");\n"
                "  }\n"
                "}\n"
            ),
        })
        got = self._instruments(payload)
        self.assertEqual(list(got.values()), [["a.b.Bar", "a.b.Foo"]], got)

    def test_implements_interface_namedoneof_captured(self):
        # Neo4j shape: implementsInterface(namedOneOf(...)) — the inner namedOneOf
        # is a buffered call inside typeMatcher, so its strings are captured.
        payload = self._build({
            "src/Neo4jSecurityInstrumentation.java": (
                "class Neo4jSecurityInstrumentation {\n"
                "  public ElementMatcher typeMatcher() {\n"
                "    return implementsInterface(namedOneOf(\n"
                "        \"org.neo4j.server.security.auth.AuthenticationStrategy\",\n"
                "        \"org.neo4j.kernel.impl.query.QueryExecutionEngine\"));\n"
                "  }\n"
                "}\n"
            ),
        })
        got = self._instruments(payload)
        self.assertEqual(list(got.values()), [[
            "org.neo4j.kernel.impl.query.QueryExecutionEngine",
            "org.neo4j.server.security.auth.AuthenticationStrategy",
        ]], got)

    def test_has_super_type_namedoneof_captured(self):
        # Shopizer shape: hasSuperType(namedOneOf("...UserFacade")).
        payload = self._build({
            "src/ShopizerSecurityInstrumentation.java": (
                "class ShopizerSecurityInstrumentation {\n"
                "  public ElementMatcher typeMatcher() {\n"
                "    return hasSuperType(namedOneOf(\n"
                "        \"com.salesmanager.shop.store.controller.user.facade.UserFacade\"));\n"
                "  }\n"
                "}\n"
            ),
        })
        got = self._instruments(payload)
        self.assertEqual(list(got.values()), [[
            "com.salesmanager.shop.store.controller.user.facade.UserFacade",
        ]], got)


class ConstructionEdgesTests(unittest.TestCase):
    """1319s: construction-call edges routed to class node with CONSTRUCTION_RESOLVED."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _construction_edges(self, payload):
        return [
            e for e in payload.get("edges", [])
            if e.get("relation") == "calls"
            and e.get("confidence") == "CONSTRUCTION_RESOLVED"
        ]

    def _find_construction(self, payload, source_contains, target_contains):
        for e in self._construction_edges(payload):
            if source_contains in str(e.get("source", "")) and target_contains in str(e.get("target", "")):
                return e
        return None

    def test_java_new_routes_with_construction_resolved(self):
        files = {
            "src/Foo.java": "public class Foo { public Foo() {} }\n",
            "src/Bar.java": "public class Bar {\n  public Foo make() { return new Foo(); }\n}\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "Bar.make", "Foo.java")
        self.assertIsNotNone(edge, f"Java new Foo() construction edge missing: {self._construction_edges(payload)}")

    def test_csharp_new_routes_with_construction_resolved(self):
        files = {
            "src/Foo.cs": "public class Foo { public Foo() {} }\n",
            "src/Bar.cs": "public class Bar {\n  public Foo Make() { return new Foo(); }\n}\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "Bar.Make", "Foo.cs")
        self.assertIsNotNone(edge, f"C# new Foo() construction edge missing: {self._construction_edges(payload)}")

    def test_typescript_new_routes_with_construction_resolved(self):
        files = {
            "src/foo.ts": "export class Foo { constructor() {} }\n",
            "src/bar.ts": "import { Foo } from './foo';\nexport function make() { return new Foo(); }\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "bar.ts::make", "foo.ts")
        self.assertIsNotNone(edge, f"TS new Foo() construction edge missing: {self._construction_edges(payload)}")

    def test_javascript_new_routes_with_construction_resolved(self):
        files = {
            "src/foo.js": "export class Foo { constructor() {} }\n",
            "src/bar.js": "import { Foo } from './foo.js';\nexport function make() { return new Foo(); }\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "bar.js::make", "foo.js")
        self.assertIsNotNone(edge, f"JS new Foo() construction edge missing: {self._construction_edges(payload)}")

    def test_php_new_routes_with_construction_resolved(self):
        files = {
            "src/Foo.php": "<?php\nclass Foo { public function __construct() {} }\n",
            "src/Bar.php": "<?php\nclass Bar {\n  public function make() { return new Foo(); }\n}\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "Bar.make", "Foo.php")
        self.assertIsNotNone(edge, f"PHP new Foo() construction edge missing: {self._construction_edges(payload)}")

    def test_swift_bare_call_construction_routes_with_construction_resolved(self):
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available")
        files = {
            "src/Foo.swift": "class Foo { init() {} }\n",
            "src/Bar.swift": "class Bar {\n  func make() -> Foo { return Foo() }\n}\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "Bar.make", "Foo.swift")
        self.assertIsNotNone(edge, f"Swift Foo() construction edge missing: {self._construction_edges(payload)}")

    def test_swift_main_actor_observable_object_labeled_arg_construction(self):
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available")
        files = {
            "src/Foo.swift": (
                "import Foundation\n"
                "@MainActor\n"
                "class Foo: ObservableObject {\n"
                "    init(label: String) {}\n"
                "}\n"
            ),
            "src/AppDelegate.swift": (
                "import Foundation\n"
                "@main\n"
                "class AppDelegate: NSObject {\n"
                "    var foo: Foo?\n"
                "    func application(_ application: NSObject, didFinishLaunchingWithOptions options: [String: Any]?) {\n"
                "        let manager = Foo(label: \"x\")\n"
                "        self.foo = manager\n"
                "    }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "AppDelegate.application", "Foo.swift")
        self.assertIsNotNone(
            edge,
            "Swift @MainActor + ObservableObject + labeled-arg construction edge missing: "
            f"{self._construction_edges(payload)}",
        )

    def test_kotlin_bare_call_construction_routes_with_construction_resolved(self):
        files = {
            "src/Foo.kt": "class Foo()\n",
            "src/Bar.kt": "class Bar {\n    fun make(): Foo { return Foo() }\n}\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "Bar.make", "Foo.kt")
        self.assertIsNotNone(edge, f"Kotlin Foo() construction edge missing: {self._construction_edges(payload)}")

    def test_scala_bare_call_case_class_construction(self):
        files = {
            "src/Foo.scala": "case class Foo(x: Int)\n",
            "src/Bar.scala": "class Bar {\n  def make(): Foo = Foo(1)\n}\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "Bar.make", "Foo.scala")
        self.assertIsNotNone(edge, f"Scala Foo(1) construction edge missing: {self._construction_edges(payload)}")

    def test_ruby_dot_new_routes_with_construction_resolved(self):
        files = {
            "src/foo.rb": "class Foo\n  def initialize\n  end\nend\n",
            "src/bar.rb": "class Bar\n  def make\n    Foo.new\n  end\nend\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "bar.rb", "foo.rb")
        self.assertIsNotNone(edge, f"Ruby Foo.new construction edge missing: {self._construction_edges(payload)}")

    def test_rust_struct_literal_routes_with_construction_resolved(self):
        files = {
            "src/foo.rs": "pub struct Foo { pub x: i32 }\n",
            "src/bar.rs": "use crate::foo::Foo;\npub fn make() -> Foo { Foo { x: 1 } }\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "bar.rs::make", "foo.rs")
        self.assertIsNotNone(edge, f"Rust struct literal construction edge missing: {self._construction_edges(payload)}")

    def test_rust_associated_new_convention_routes(self):
        files = {
            "src/foo.rs": "pub struct Foo { pub x: i32 }\nimpl Foo { pub fn new() -> Foo { Foo { x: 1 } } }\n",
            "src/bar.rs": "use crate::foo::Foo;\npub fn make() -> Foo { Foo::new() }\n",
        }
        payload = self._build(files)
        edge = self._find_construction(payload, "bar.rs::make", "foo.rs")
        self.assertIsNotNone(edge, f"Rust Foo::new() convention construction edge missing: {self._construction_edges(payload)}")

    def test_go_composite_literal_routes_with_construction_resolved(self):
        files = {
            "src/foo.go": "package main\ntype Foo struct { X int }\n",
            "src/bar.go": "package main\nfunc makeLit() *Foo { return &Foo{X: 1} }\n",
        }
        payload = self._build(files)
        edges = self._construction_edges(payload)
        # Go composite-literal construction is tagged CONSTRUCTION_RESOLVED; the
        # cross-file rewrite to the project node depends on Go simple-name
        # indexing which is not in this change's scope. Accept either target.
        edge = next(
            (e for e in edges if "makeLit" in str(e.get("source", "")) and "Foo" in str(e.get("target", ""))),
            None,
        )
        self.assertIsNotNone(edge, f"Go composite-literal construction edge missing: {edges}")

    def test_go_new_builtin_routes_with_construction_resolved(self):
        files = {
            "src/foo.go": "package main\ntype Foo struct { X int }\n",
            "src/bar.go": "package main\nfunc makeNew() *Foo { return new(Foo) }\n",
        }
        payload = self._build(files)
        edges = self._construction_edges(payload)
        edge = next(
            (e for e in edges if "makeNew" in str(e.get("source", "")) and "Foo" in str(e.get("target", ""))),
            None,
        )
        self.assertIsNotNone(edge, f"Go new(Foo) construction edge missing: {edges}")

    def test_construction_not_triggered_by_lowercase_method_call(self):
        """Negative case: a lowercase function call must NOT route as construction."""
        files = {
            "src/foo.ts": "export class Foo { constructor() {} }\nexport function helper() { return 1; }\n",
            "src/bar.ts": "import { helper } from './foo';\nexport function make() { return helper(); }\n",
        }
        payload = self._build(files)
        # No CONSTRUCTION_RESOLVED edge should originate from `make` for the helper call.
        construction_from_make = [
            e for e in self._construction_edges(payload)
            if "bar.ts::make" in str(e.get("source", ""))
        ]
        self.assertFalse(
            construction_from_make,
            f"Lowercase helper() call mis-tagged as construction: {construction_from_make}",
        )


class ErrorWrappedClassRecoveryTests(unittest.TestCase):
    """1319v: tree-sitter ERROR-wrapped top-level class declaration recovery.

    Tree-sitter occasionally fails to parse a class body (parse-resistant interior
    construct) and emits an ERROR node wrapping the entire class declaration. Without
    recovery the class node never registers, the class/module merge can't fire, and
    cross-file ``external::ClassName`` CONSTRUCTION_RESOLVED edges lose their target
    project node. The recovery helper detects the pattern from the ERROR node's source-
    text prefix and a present ``type_identifier`` child.
    """

    def setUp(self):
        self.mod = load_graph_indexer()

    class _FakeNode:
        """Stand-in for a tree-sitter node — covers the attributes the recovery helper reads."""
        def __init__(self, *, node_type: str, start_byte: int, end_byte: int, named_children: list):
            self.type = node_type
            self.start_byte = start_byte
            self.end_byte = end_byte
            self.named_children = named_children

    def _identifier_child(self, source: bytes, name: str, *, kind: str = "type_identifier"):
        """Construct an identifier child whose byte range points at the name's location in source."""
        idx = source.find(name.encode())
        if idx < 0:
            idx = 0
        return self._FakeNode(node_type=kind, start_byte=idx, end_byte=idx + len(name), named_children=[])

    def _error_node(self, source: bytes, *, name: str | None = "StatusBarManager",
                    identifier_kind: str = "type_identifier"):
        """Construct an ERROR node with an identifier child pointing at `name` in source.

        Pass ``name=None`` to construct an ERROR node with no identifier children (false-positive guard test).
        """
        children = [self._identifier_child(source, name, kind=identifier_kind)] if name is not None else []
        return self._FakeNode(node_type="ERROR", start_byte=0, end_byte=len(source), named_children=children)

    def test_recovers_mainactor_class(self):
        src = b"@MainActor class StatusBarManager: ObservableObject {\n  init() {}\n}\n"
        result = self.mod._ts_recover_error_class(self._error_node(src), src, "swift")
        self.assertEqual(result, ("StatusBarManager", "class"))

    def test_recovers_plain_class(self):
        src = b"class Foo: Bar {}\n"
        self.assertEqual(self.mod._ts_recover_error_class(self._error_node(src, name="Foo"), src, "swift"), ("Foo", "class"))

    def test_recovers_struct_actor_enum_protocol(self):
        for keyword in ("struct", "actor", "enum", "protocol"):
            src = f"{keyword} Foo {{}}\n".encode()
            self.assertEqual(self.mod._ts_recover_error_class(self._error_node(src, name="Foo"), src, "swift"), ("Foo", "class"),
                             f"swift {keyword} recovery failed")

    def test_recovers_with_multiple_modifiers(self):
        src = b"@MainActor public final class Foo: Bar {}\n"
        self.assertEqual(self.mod._ts_recover_error_class(self._error_node(src, name="Foo"), src, "swift"), ("Foo", "class"))

    def test_recovers_attribute_with_arguments(self):
        src = b"@available(macOS 13.0, *) class Foo: Bar {}\n"
        self.assertEqual(self.mod._ts_recover_error_class(self._error_node(src, name="Foo"), src, "swift"), ("Foo", "class"))

    def test_recovers_when_identifier_is_simple_identifier(self):
        """1.3.2 regression: tree-sitter-swift's ERROR recovery emits the class name
        as ``simple_identifier`` rather than ``type_identifier``. 1.3.1's predicate
        accepted only ``type_identifier`` and silently missed every production
        ERROR-wrapped class. This test pins the broader child-kind acceptance."""
        src = b"@MainActor class StatusBarManager: ObservableObject {}\n"
        self.assertEqual(
            self.mod._ts_recover_error_class(
                self._error_node(src, identifier_kind="simple_identifier"), src, "swift"
            ),
            ("StatusBarManager", "class"),
        )

    def test_recovers_when_identifier_is_plain_identifier(self):
        """Grammar variant: some tree-sitter grammars use ``identifier`` rather
        than ``type_identifier`` or ``simple_identifier`` (e.g. tree-sitter-java
        in certain recovery paths)."""
        src = b"class Foo {}\n"
        self.assertEqual(
            self.mod._ts_recover_error_class(
                self._error_node(src, name="Foo", identifier_kind="identifier"), src, "swift"
            ),
            ("Foo", "class"),
        )

    def test_skips_when_not_error_node(self):
        src = b"class Foo {}\n"
        node = self._FakeNode(node_type="class_declaration", start_byte=0, end_byte=len(src),
                              named_children=[self._identifier_child(src, "Foo")])
        self.assertIsNone(self.mod._ts_recover_error_class(node, src, "swift"))

    def test_skips_when_no_identifier_child(self):
        src = b"class Foo {}\n"
        self.assertIsNone(self.mod._ts_recover_error_class(self._error_node(src, name=None), src, "swift"))

    def test_skips_when_identifier_child_text_does_not_match_name(self):
        """Independent gate: even if an identifier child exists, its text must
        equal the recovered name. Prevents false positives where ERROR wraps
        a non-class construct that happens to contain a PascalCase identifier."""
        src = b"class Foo {}\n"
        # Identifier child points at "Foo" location, but we'll set its byte range
        # to point at "class" instead (mismatched). Recovery should reject.
        child = self._FakeNode(node_type="type_identifier", start_byte=0, end_byte=5, named_children=[])
        node = self._FakeNode(node_type="ERROR", start_byte=0, end_byte=len(src), named_children=[child])
        self.assertIsNone(self.mod._ts_recover_error_class(node, src, "swift"))

    def test_skips_when_prefix_not_class_keyword(self):
        # Common false-positive risk: the word "class" embedded in another context.
        src = b"let metaclass = type(of: x)\n"
        self.assertIsNone(self.mod._ts_recover_error_class(self._error_node(src), src, "swift"))

    def test_skips_when_name_is_lowercase(self):
        # PascalCase requirement keeps the recovery conservative.
        src = b"class foo {}\n"
        self.assertIsNone(self.mod._ts_recover_error_class(self._error_node(src), src, "swift"))

    def test_skips_for_unsupported_language(self):
        src = b"class Foo {}\n"
        self.assertIsNone(self.mod._ts_recover_error_class(self._error_node(src), src, "python"))
        self.assertIsNone(self.mod._ts_recover_error_class(self._error_node(src), src, "javascript"))

    def test_walk_definitions_registers_recovered_class(self):
        """End-to-end: a Swift file with the recovery shape produces simple_name_index
        and a merged module node with kind=class, so a downstream construction edge
        from another file would resolve correctly."""
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available")

        # Direct unit-level check via the helper — guarantees the integration glue
        # in walk_definitions calls register_symbol with kind="class" for any future
        # parse-failure pattern that surfaces a matching ERROR node.
        src = b"@MainActor class StatusBarManager: ObservableObject {\n}\n"
        recovered = self.mod._ts_recover_error_class(self._error_node(src), src, "swift")
        self.assertIsNotNone(recovered)
        name, kind = recovered
        self.assertEqual(name, "StatusBarManager")
        self.assertEqual(kind, "class")

    def test_class_body_with_parse_error_still_resolves_construction_edge(self):
        """Integration regression: when a class body contains tree-sitter-swift's
        switch-case parse-failure pattern (non-declaration statement followed by a
        local class declaration within a case branch — confirmed minimal trigger
        from field validation), the class_declaration node remains intact
        with ``has_error=True``. The standard registration path still fires, the
        class/module merge runs, and a cross-file CONSTRUCTION_RESOLVED edge from
        another file resolves to the merged module node. This pins the bug class
        regardless of whether the parser localizes the failure (this test) or
        cascades it to a full top-level ERROR-wrap (covered by the helper unit tests
        — production case at scale)."""
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available")
        tmp = tempfile.TemporaryDirectory()
        try:
            root = Path(tmp.name)
            (root / "docs").mkdir()
            (root / "docs" / "workflow-config.json").write_text("{}")
            (root / "Sources").mkdir()
            (root / "Sources" / "StatusBarManager.swift").write_text(
                "@MainActor class StatusBarManager: ObservableObject {\n"
                "  init() {}\n"
                "  func method(group: String) {\n"
                "    switch group {\n"
                "    case \"start\":\n"
                "      print(\"hi\")\n"
                "      class Handler {}\n"
                "    case \"other\":\n"
                "      break\n"
                "    default:\n"
                "      break\n"
                "    }\n"
                "  }\n"
                "}\n"
            )
            (root / "Sources" / "AppDelegate.swift").write_text(
                "class AppDelegate: NSObject {\n"
                "  func applicationDidFinishLaunching() {\n"
                "    let manager = StatusBarManager()\n"
                "    _ = manager\n"
                "  }\n"
                "}\n"
            )
            files = [
                root / "Sources" / "StatusBarManager.swift",
                root / "Sources" / "AppDelegate.swift",
            ]
            meta = {
                "Sources/StatusBarManager.swift": {"hash": "1"},
                "Sources/AppDelegate.swift": {"hash": "2"},
            }
            payload = self.mod.update_graph_index(
                root=root, index_dir=root / ".wavefoundry" / "index",
                layer="project", files=files, current_file_meta=meta,
                changed=set(meta.keys()), removed=set(),
                walker_version="1", chunker_version="1", verbose=False,
            )
            nodes = {n["id"]: n for n in payload.get("nodes", [])}
            sbm = nodes.get("Sources/StatusBarManager.swift") or {}
            self.assertEqual(sbm.get("kind"), "class", "merge should fire — module node kind becomes class")
            self.assertTrue(sbm.get("collapsed_pair"), "merged module node should carry collapsed_pair=True")
            construction = [
                e for e in payload.get("edges", [])
                if e.get("relation") == "calls"
                and e.get("confidence") == "CONSTRUCTION_RESOLVED"
                and "applicationDidFinishLaunching" in str(e.get("source", ""))
                and e.get("target") == "Sources/StatusBarManager.swift"
            ]
            self.assertTrue(
                construction,
                "Construction edge from AppDelegate to StatusBarManager.swift missing "
                f"despite parse error in StatusBarManager body. Edges: "
                f"{[(e.get('source'), e.get('target'), e.get('confidence')) for e in payload.get('edges', []) if e.get('relation') == 'calls']}",
            )
        finally:
            tmp.cleanup()


class DirectoryAggregationTests(unittest.TestCase):
    """1319m: cross-language directory aggregation via collapse_package_to_directory_view."""

    def setUp(self):
        scripts = SCRIPTS_ROOT
        spec = importlib.util.spec_from_file_location("graph_query", scripts / "graph_query.py")
        self.gq = importlib.util.module_from_spec(spec)
        sys.modules["graph_query"] = self.gq
        spec.loader.exec_module(self.gq)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _make(self, files):
        payload_nodes = []
        for rel, src in files.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            payload_nodes.append({"id": rel, "label": rel.split("/")[-1], "kind": "module", "source_file": rel})
        payload = {"nodes": payload_nodes, "edges": []}
        return self.gq.collapse_package_to_directory_view(payload, root=self.root)

    def _pkg_nodes(self, payload):
        return [n for n in payload["nodes"] if n.get("kind") in ("package", "namespace")]

    def test_go_matching_package_collapses(self):
        out = self._make({
            "foo/a.go": "package foo\nfunc A() {}\n",
            "foo/b.go": "package foo\nfunc B() {}\n",
        })
        pkg = self._pkg_nodes(out)
        self.assertEqual(len(pkg), 1)
        self.assertEqual(pkg[0]["label"], "foo")
        self.assertEqual(sorted(pkg[0]["collapse_origin_files"]), ["foo/a.go", "foo/b.go"])

    def test_python_package_collapse_requires_init_py(self):
        # With __init__.py → collapse
        out = self._make({
            "myapp/__init__.py": "",
            "myapp/foo.py": "x = 1\n",
            "myapp/bar.py": "y = 2\n",
        })
        self.assertEqual(len(self._pkg_nodes(out)), 1)

    def test_python_without_init_py_does_not_collapse(self):
        out = self._make({
            "myapp/foo.py": "x = 1\n",
            "myapp/bar.py": "y = 2\n",
        })
        self.assertEqual(len(self._pkg_nodes(out)), 0)

    def test_java_matching_package_collapses(self):
        out = self._make({
            "com/example/Foo.java": "package com.example;\npublic class Foo {}\n",
            "com/example/Bar.java": "package com.example;\npublic class Bar {}\n",
        })
        pkg = self._pkg_nodes(out)
        self.assertEqual(len(pkg), 1)
        self.assertEqual(pkg[0]["label"], "com.example")

    def test_java_mixed_packages_blocks_collapse(self):
        out = self._make({
            "mixed/Foo.java": "package com.alpha;\nclass Foo {}\n",
            "mixed/Bar.java": "package com.beta;\nclass Bar {}\n",
        })
        self.assertEqual(len(self._pkg_nodes(out)), 0)

    def test_single_file_directory_not_collapsed(self):
        out = self._make({"lone/Solo.java": "package com.lone;\nclass Solo {}\n"})
        self.assertEqual(len(self._pkg_nodes(out)), 0)

    def test_swift_convention_collapse(self):
        out = self._make({"Sources/A.swift": "class A {}\n", "Sources/B.swift": "class B {}\n"})
        pkg = self._pkg_nodes(out)
        self.assertEqual(len(pkg), 1)

    def test_rust_excluded(self):
        out = self._make({"src/a.rs": "// rust\n", "src/b.rs": "// rust\n"})
        self.assertEqual(len(self._pkg_nodes(out)), 0)

    def test_csharp_namespace_collapse(self):
        out = self._make({
            "src/Foo.cs": "namespace MyApp.Core;\npublic class Foo {}\n",
            "src/Bar.cs": "namespace MyApp.Core;\npublic class Bar {}\n",
        })
        pkg = [n for n in out["nodes"] if n.get("kind") == "namespace"]
        self.assertEqual(len(pkg), 1)
        self.assertEqual(pkg[0]["label"], "MyApp.Core")


class GoRustScalaReceiverTypeTests(unittest.TestCase):
    """1319a: Go, Rust, Scala receiver-type resolution at graph-build time."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _calls(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "calls"]

    def test_go_phantom_method_routes_to_external(self):
        try:
            import tree_sitter_go  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_go not available")
        files = {
            "json.go": (
                "package json\n"
                "type JSON struct {}\n"
                "func (j JSON) WriteObject(o interface{}) {}\n"
            ),
            "registry.go": (
                "package main\n"
                "import \"io\"\n"
                "type Helper struct {}\n"
                "func (h Helper) CloneConnectionMap() {\n"
                "    var oos io.Writer\n"
                "    oos.WriteObject(\"x\")\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # No phantom edge from Helper.CloneConnectionMap → JSON.WriteObject.
        phantom = [
            e for e in calls
            if "Helper.CloneConnectionMap" in str(e.get("source", ""))
            and "JSON.WriteObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertFalse(phantom,
                         f"Phantom Go edge survived: {[(e.get('source'), e.get('target')) for e in phantom]}")

    def test_rust_phantom_method_routes_to_external(self):
        try:
            import tree_sitter_rust  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_rust not available")
        files = {
            "json.rs": (
                "struct JSON;\n"
                "impl JSON { fn write_object(&self, o: &str) {} }\n"
            ),
            "registry.rs": (
                "struct OutputStream;\n"
                "impl OutputStream { fn write_object(&self, o: &str) {} }\n"
                "struct Helper;\n"
                "impl Helper {\n"
                "    fn clone_connection_map(&self) {\n"
                "        let oos: OutputStream = OutputStream;\n"
                "        oos.write_object(\"x\");\n"
                "    }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # Helper.clone_connection_map → JSON.write_object should NOT exist.
        phantom = [
            e for e in calls
            if "Helper.clone_connection_map" in str(e.get("source", ""))
            and "JSON.write_object" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertFalse(phantom,
                         f"Phantom Rust edge survived: {[(e.get('source'), e.get('target')) for e in phantom]}")

    def test_scala_phantom_method_routes_to_external(self):
        try:
            import tree_sitter_scala  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_scala not available")
        files = {
            "JSON.scala": (
                "class JSON { def writeObject(o: Any): Unit = {} }\n"
            ),
            "Registry.scala": (
                "class OutputStream { def writeObject(o: Any): Unit = {} }\n"
                "class Helper {\n"
                "  def cloneConnectionMap(): Unit = {\n"
                "    val oos: OutputStream = new OutputStream\n"
                "    oos.writeObject(\"x\")\n"
                "  }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        phantom = [
            e for e in calls
            if "Helper.cloneConnectionMap" in str(e.get("source", ""))
            and "JSON.writeObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertFalse(phantom,
                         f"Phantom Scala edge survived: {[(e.get('source'), e.get('target')) for e in phantom]}")


class KotlinAndCSharpReceiverTypeTests(unittest.TestCase):
    """13194: Kotlin and C# receiver-type resolution at graph-build time.

    Mirrors the Java reproducer (1312l): phantom cross-class callers from
    simple-name attribution must be suppressed when the receiver type can
    be resolved. Conservative coverage: explicit type annotations,
    `this`/`base`, bare calls. Uncertain (var, nullable, extension) falls
    through.
    """

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _calls(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "calls"]

    # AC-5: Kotlin reproducer — oos.writeObject(object) where oos: ObjectOutputStream
    # routes to external::ObjectOutputStream.writeObject, not project JSON.writeObject.
    def test_kotlin_oos_writeobject_routes_to_external(self):
        try:
            import tree_sitter_kotlin  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_kotlin not available")
        files = {
            "JSON.kt": "class JSON { fun writeObject(o: Any) {} }\n",
            "JdbcRegistry.kt": (
                "import java.io.ObjectOutputStream\n"
                "class JdbcRegistry {\n"
                "    fun cloneConnectionMap(obj: Any) {\n"
                "        val oos: ObjectOutputStream = ObjectOutputStream()\n"
                "        oos.writeObject(obj)\n"
                "    }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # NO phantom edge to JSON.writeObject.
        phantom = [
            e for e in calls
            if "JdbcRegistry" in str(e.get("source", ""))
            and "JSON.writeObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertFalse(phantom,
                         f"Phantom Kotlin edge survived: {[(e.get('source'), e.get('target')) for e in phantom]}")

    # AC-5: Kotlin bare/this call from same class preserved.
    def test_kotlin_this_call_preserves(self):
        try:
            import tree_sitter_kotlin  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_kotlin not available")
        files = {
            "JSON.kt": (
                "class JSON {\n"
                "    fun writeObject(o: Any) {}\n"
                "    fun serialize(x: Any) { this.writeObject(x) }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # 13190 merge: JSON.kt + class JSON merge to file id `JSON.kt`.
        # Caller (`serialize`) → callee (`writeObject`) both inside JSON.
        legit = [
            e for e in calls
            if "JSON.kt::JSON.serialize" in str(e.get("source", ""))
            and "JSON.kt::JSON.writeObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertTrue(legit,
                        f"Kotlin this-call attribution lost: "
                        f"{[(e.get('source'), e.get('target')) for e in calls]}")

    # AC-6: C# reproducer — stream.WriteObject(obj) where stream: ObjectOutputStream
    # routes to external::ObjectOutputStream.WriteObject.
    def test_csharp_stream_writeobject_routes_to_external(self):
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available")
        files = {
            "JSON.cs": "class JSON { public void WriteObject(object o) {} }\n",
            "JdbcRegistry.cs": (
                "class JdbcRegistry {\n"
                "    public void CloneConnectionMap(object obj) {\n"
                "        ObjectOutputStream stream = new ObjectOutputStream();\n"
                "        stream.WriteObject(obj);\n"
                "    }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        phantom = [
            e for e in calls
            if "JdbcRegistry" in str(e.get("source", ""))
            and "JSON.WriteObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertFalse(phantom,
                         f"Phantom C# edge survived: {[(e.get('source'), e.get('target')) for e in phantom]}")

    # AC-6: C# bare/this call from same class preserved.
    def test_csharp_this_call_preserves(self):
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available")
        files = {
            "JSON.cs": (
                "class JSON {\n"
                "    public void WriteObject(object o) {}\n"
                "    public void Serialize(object x) { this.WriteObject(x); }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        legit = [
            e for e in calls
            if "JSON.cs::JSON.Serialize" in str(e.get("source", ""))
            and "JSON.cs::JSON.WriteObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertTrue(legit,
                        f"C# this-call attribution lost: "
                        f"{[(e.get('source'), e.get('target')) for e in calls]}")


class JavaReceiverTypeAttributionTests(unittest.TestCase):
    """1312l: Java receiver-type resolution at graph-build time eliminates
    phantom cross-class edges from simple-name attribution.

    The field reproducer: `oos.writeObject(...)` in `JdbcConnectionRegistry`
    where `oos` is `ObjectOutputStream` must NOT attribute to project
    `JSON.writeObject`. Receiver-type resolution emits
    `external::ObjectOutputStream.writeObject` instead.
    """

    def setUp(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _calls(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "calls"]

    # AC-2: field reproducer — oos.writeObject must NOT attribute to project JSON.writeObject.
    def test_phantom_oos_writeobject_not_attributed_to_project(self):
        files = {
            "src/JSON.java": "class JSON { public void writeObject(Object o) {} }\n",
            "src/JdbcRegistry.java": (
                "import java.io.ObjectOutputStream;\n"
                "import java.io.FileOutputStream;\n"
                "class JdbcRegistry {\n"
                "    public void cloneConnectionMap(Object object) throws Exception {\n"
                "        ObjectOutputStream oos = new ObjectOutputStream(new FileOutputStream(\"x\"));\n"
                "        oos.writeObject(object);\n"
                "    }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # Phantom edge NOT present: JdbcRegistry.cloneConnectionMap → JSON.writeObject.
        phantom = [
            e for e in calls
            if "JdbcRegistry.cloneConnectionMap" in str(e.get("source", ""))
            and "JSON.writeObject" in str(e.get("target", ""))
        ]
        self.assertFalse(
            phantom,
            f"Phantom cross-class edge survived: {[(e.get('source'), e.get('target')) for e in phantom]}",
        )
        # Qualified-external edge IS present.
        qualified_external = [
            e for e in calls
            if "JdbcRegistry.cloneConnectionMap" in str(e.get("source", ""))
            and e.get("target") == "external::ObjectOutputStream.writeObject"
        ]
        self.assertTrue(
            qualified_external,
            f"Qualified-external edge missing: {[(e.get('source'), e.get('target')) for e in calls]}",
        )

    # AC-6: bare call `process()` from inside JSON class still attributes to JSON.process.
    def test_bare_call_in_project_class_attributes_correctly(self):
        files = {
            "src/JSON.java": (
                "class JSON {\n"
                "    public void writeObject(Object o) {}\n"
                "    public void serialize(Object x) { writeObject(x); }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        legit = [
            e for e in calls
            if "JSON.serialize" in str(e.get("source", ""))
            and "JSON.writeObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertTrue(legit, f"Bare-call attribution lost: {[(e.get('source'), e.get('target')) for e in calls]}")

    # AC-6: this.method() call attributes to enclosing project class.
    def test_this_call_attributes_to_enclosing_class(self):
        files = {
            "src/JSON.java": (
                "class JSON {\n"
                "    public void writeObject(Object o) {}\n"
                "    public void serialize(Object x) { this.writeObject(x); }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        legit = [
            e for e in calls
            if "JSON.serialize" in str(e.get("source", ""))
            and "JSON.writeObject" in str(e.get("target", ""))
            and not str(e.get("target", "")).startswith("external::")
        ]
        self.assertTrue(legit, f"this-call attribution lost: {[(e.get('source'), e.get('target')) for e in calls]}")

    # AC-3: GRAPH_BUILDER_VERSION reflects the latest wave-13129 bump.
    # 1312l bumped 12→13 (Java receiver-type attribution).
    # 1316l bumped 13→14 (Swift class/module merge).
    # 1319s bumped 14→15 (cross-language construction-call edges to class node).
    # 1319v bumped 15→16 (ERROR-wrapped top-level class declaration recovery).
    # 1319v bumped 16→17 (broaden recovery predicate to accept simple_identifier/identifier children).
    # 1p2q3 (1p2q9 C / 1p2tf / 1p2td) bumped 17→18 to invalidate consumer caches for the
    # .gen.ts classifier, cross-file receiver-type via imports, and self_edge_kind shape change.
    # 1p2q3 (1p2tz) bumped 18→19 to invalidate caches for the barrel re-export resolution
    # (method calls) + leading-@ specifier preservation.
    # 1p2q3 (1p2tz post-ship) bumped 19→20 to invalidate caches for the direct-function-call
    # import_targets promotion + bundler-mode .js→.ts extension swap.
    # 1p2q3 (1p2tz post-ship-2) bumped 20→21 to invalidate caches for arrow-const node registration
    # (`export const foo = () => {}` dominates modern TS; was never being emitted as a graph node).
    # 1p2q3 (1p2tz post-ship-5) bumped 22→23 to invalidate caches for TS/JS symbol-table
    # promotion — intra-file (and cross-file unique-simple-name) calls where
    # `_ts_resolve_target` bound directly to a project node now land as
    # RECEIVER_RESOLVED instead of EXTRACTED. Closes the v22 gap where
    # `getRootToken`-style intra-file arrow-const callers were invisible to
    # the `receiver_resolved` attribution bucket.
    def test_graph_builder_version_is_at_or_above_latest_bump(self):
        runtime = int(self.mod.GRAPH_BUILDER_VERSION)
        self.assertGreaterEqual(runtime, 23,
                                "GRAPH_BUILDER_VERSION must be ≥ 23 (wave 1p2q3 extractor-shape changes — "
                                "TS/JS symbol-table promotion of intra-file calls to RECEIVER_RESOLVED). "
                                "Bump in the same change as any future extractor-output shape modification.")


class HeuristicImpactUnsupportedLanguageTests(unittest.TestCase):
    """AC-12: code_impact path= heuristic returns explicit unsupported_language
    diagnostic for languages whose imports are not parsed (Swift, Java, etc.)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # Load server_impl
        scripts_root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location(
            "server_impl", scripts_root / "server_impl.py"
        )
        self.server_impl = importlib.util.module_from_spec(spec)
        sys.modules["server_impl"] = self.server_impl
        spec.loader.exec_module(self.server_impl)
        # The flat file is a sys.modules alias (wave 1yzd0); keep the package module.
        self.server_impl = sys.modules["server_impl"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_swift_path_returns_unsupported_language(self):
        swift_file = self.root / "src" / "Foo.swift"
        swift_file.parent.mkdir(parents=True, exist_ok=True)
        swift_file.write_text("class Foo {}\n", encoding="utf-8")
        result = self.server_impl._code_impact_heuristic_response(
            self.root, "src/Foo.swift",
        )
        data = result.get("data") or result
        self.assertTrue(
            data.get("unsupported_language"),
            f"Expected unsupported_language=True for .swift; got {data}",
        )
        self.assertEqual(data.get("importers"), [])
        self.assertEqual(data.get("total_found"), 0)
        diagnostics = result.get("diagnostics") or []
        self.assertTrue(
            any(d.get("code") == "unsupported_language" for d in diagnostics),
            f"Expected unsupported_language diagnostic; got {diagnostics}",
        )

    def test_python_path_still_works(self):
        py_file = self.root / "src" / "tool.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text("def t(): pass\n", encoding="utf-8")
        result = self.server_impl._code_impact_heuristic_response(
            self.root, "src/tool.py",
        )
        data = result.get("data") or result
        # Python is supported — no unsupported_language flag.
        self.assertFalse(data.get("unsupported_language", False))


class GeneratedCodeClassifierTests(unittest.TestCase):
    """130rj-enh generated-code-classifier-and-filters: header + path + gitattributes detection."""

    def setUp(self):
        self.mod = load_graph_indexer()

    def _classify(self, rel_path, source_text, gitattrs=frozenset()):
        return self.mod._classify_generated(
            rel_path,
            source_text.encode("utf-8") if source_text is not None else None,
            gitattrs,
        )

    # AC-1: Java/JVM header markers
    def test_javacc_header_marks_generated(self):
        self.assertTrue(self._classify("src/ELParser.java", "/* Generated By:JJTree&JavaCC: Do not edit this line. ELParser.java */\nclass ELParser {}"))

    def test_javacc_alternate_header(self):
        self.assertTrue(self._classify("src/Parser.java", "/* Generated By:JavaCC */\nclass Parser {}"))

    def test_antlr_header_marks_generated(self):
        self.assertTrue(self._classify("src/MyLexer.java", "// Generated from MyGrammar.g4 by ANTLR 4.13.1\npublic class MyLexer {}"))

    def test_protobuf_do_not_edit_marks_generated(self):
        self.assertTrue(self._classify("src/Foo.java", "// DO NOT EDIT! This file was generated by protoc.\npackage com.example;"))

    def test_jsr250_generated_annotation_marks_generated(self):
        self.assertTrue(self._classify("src/Gen.java", "@javax.annotation.Generated(\"foo\")\nclass Gen {}"))

    def test_jakarta_generated_annotation_marks_generated(self):
        self.assertTrue(self._classify("src/Gen.java", "@jakarta.annotation.Generated(\"foo\")\nclass Gen {}"))

    # AC-1a: C# / .NET header markers
    def test_csharp_auto_generated_marks_generated(self):
        self.assertTrue(self._classify("Foo.cs", "//------------------------------------------------------------------------------\n// <auto-generated>\n//     This code was generated by a tool.\n// </auto-generated>\nnamespace Foo {}"))

    def test_csharp_auto_generated_self_closing_marks_generated(self):
        self.assertTrue(self._classify("Foo.cs", "// <auto-generated/>\nnamespace Foo {}"))

    def test_csharp_generated_code_attribute_marks_generated(self):
        self.assertTrue(self._classify("Foo.cs", "using System.CodeDom.Compiler;\n[GeneratedCode(\"Tool\", \"1.0\")]\nclass Foo {}"))

    # AC-2: generic generated directory segments
    def test_generated_sources_dir_marks_generated(self):
        self.assertTrue(self._classify("generated-sources/foo/Bar.java", "class Bar {}"))

    def test_build_generated_dir_marks_generated(self):
        self.assertTrue(self._classify("build/generated/Bar.java", "class Bar {}"))

    def test_generated_dir_marks_generated(self):
        self.assertTrue(self._classify("src/generated/Bar.java", "class Bar {}"))

    # AC-2: C#-specific generated directories
    def test_service_references_dir_marks_generated(self):
        self.assertTrue(self._classify("Project/Service References/Foo/Reference.cs", "namespace Foo {}"))

    def test_connected_services_dir_marks_generated(self):
        self.assertTrue(self._classify("Project/Connected Services/Foo/Reference.cs", "namespace Foo {}"))

    # AC-2a: C# filename suffix patterns
    def test_designer_cs_suffix_marks_generated(self):
        self.assertTrue(self._classify("Forms/Form1.designer.cs", "namespace Forms {}"))

    def test_g_cs_suffix_marks_generated(self):
        self.assertTrue(self._classify("Pages/Index.g.cs", "// Razor generated\nnamespace Pages {}"))

    def test_g_i_cs_suffix_marks_generated(self):
        self.assertTrue(self._classify("Pages/Index.g.i.cs", "namespace Pages {}"))

    # AC-3: .gitattributes linguist-generated patterns
    def test_gitattributes_pattern_marks_generated(self):
        gitattrs = frozenset({"vendor/*.go", "src/proto/*.pb.go"})
        self.assertTrue(self._classify("src/proto/foo.pb.go", "package foo", gitattrs))
        self.assertTrue(self._classify("vendor/external.go", "package external", gitattrs))

    # AC-4: false-positive guards
    def test_handwritten_code_generator_py_not_marked(self):
        self.assertFalse(self._classify(
            "src/code_generator.py",
            "def generate_code(spec):\n    \"\"\"Generates code from spec.\"\"\"\n    return 'pass'",
        ))

    def test_handwritten_file_with_generated_in_docstring_not_marked(self):
        self.assertFalse(self._classify(
            "src/util.py",
            "def util():\n    # This function helps with generated output but is hand-written.\n    return 1",
        ))

    def test_handwritten_file_with_generator_in_filename_not_marked(self):
        self.assertFalse(self._classify(
            "src/MyGenerator.cs",
            "namespace App {\n    public class MyGenerator {}\n}",
        ))

    def test_header_match_bounded_to_first_200_bytes(self):
        # If the canonical header appears beyond 200 bytes, classifier should NOT trip on it
        # (prevents false positives from docstrings or string literals deep in the file).
        prefix = "// Copyright 2026\nclass Foo {\n" + ("    // padding\n" * 30)
        self.assertGreater(len(prefix), 200)
        source = prefix + "// <auto-generated/>\n}"
        self.assertFalse(self._classify("Foo.cs", source))

    # Wave 1p2q3 (1p2q9 C): JS/TS generated-file conventions.
    def test_tanstack_router_gen_ts_marks_generated(self):
        self.assertTrue(self._classify("apps/web/src/routeTree.gen.ts",
                                       "// Generated by TanStack Router\nexport const routeTree = {};"))

    def test_gen_tsx_suffix_marks_generated(self):
        self.assertTrue(self._classify("src/components/icons.gen.tsx",
                                       "export const Icon = () => null;"))

    def test_generated_ts_suffix_marks_generated(self):
        self.assertTrue(self._classify("src/api/schema.generated.ts",
                                       "export type Foo = { id: string };"))

    def test_generated_jsx_suffix_marks_generated(self):
        self.assertTrue(self._classify("src/forms/widgets.generated.jsx",
                                       "export const Widget = () => null;"))

    def test_underscore_generated_dir_marks_generated(self):
        self.assertTrue(self._classify("src/__generated__/types.ts", "export type T = number;"))

    def test_dot_generated_dir_marks_generated(self):
        self.assertTrue(self._classify("src/.generated/api.ts", "export const api = {};"))

    def test_handwritten_ts_not_marked(self):
        self.assertFalse(self._classify("src/components/Button.tsx",
                                        "export const Button = () => null;"))


class TsConfigPathAliasResolutionTests(unittest.TestCase):
    """Wave 1p2q3 (1p2q9 A): tsconfig.json `paths` alias resolution for TS imports."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.mod._TSCONFIG_PATHS_CACHE.clear()
        self.mod._TSCONFIG_DISCOVERY_CACHE.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def _write_tsconfig(self, content, name="tsconfig.base.json"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, str):
            path.write_text(content, encoding="utf-8")
        else:
            import json as _json
            path.write_text(_json.dumps(content), encoding="utf-8")
        return path

    def _touch(self, rel, content="// stub\n"):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_strip_jsonc_comments_handles_line_and_block_comments(self):
        raw = """{
            // line comment
            "compilerOptions": {
                /* block comment */
                "paths": {"@a/*": ["libs/a/*"]},
                "url": "https://example.com",
            }
        }"""
        import json as _json
        data = _json.loads(self.mod._strip_jsonc_comments(raw))
        self.assertEqual(data["compilerOptions"]["paths"]["@a/*"], ["libs/a/*"])
        self.assertEqual(data["compilerOptions"]["url"], "https://example.com")

    def test_discover_tsconfig_base_preferred_over_tsconfig(self):
        self._write_tsconfig({"compilerOptions": {"paths": {"@a/*": ["libs/a/*"]}}}, "tsconfig.base.json")
        self._write_tsconfig({"compilerOptions": {}}, "tsconfig.json")
        src = self._touch("apps/web/src/main.ts")
        found = self.mod._discover_tsconfig_for_file(src, self.root)
        self.assertIsNotNone(found)
        self.assertTrue(found.endswith("tsconfig.base.json"))

    def test_wildcard_alias_resolves_to_real_file(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": ".", "paths": {"@scope/*": ["libs/*/src/index.ts"]}}})
        self._touch("libs/marketplace/src/index.ts", "export const f = 1;\n")
        src = self._touch("apps/web/src/main.ts")
        resolved = self.mod._resolve_ts_import_via_tsconfig("@scope/marketplace", str(src.relative_to(self.root)), self.root)
        self.assertEqual(resolved, "libs/marketplace/src/index.ts")

    def test_wildcard_alias_with_extension_probe(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": ".", "paths": {"@scope/*": ["libs/*"]}}})
        self._touch("libs/foo.ts", "export const x = 1;\n")
        src = self._touch("apps/web/src/main.ts")
        resolved = self.mod._resolve_ts_import_via_tsconfig("@scope/foo", str(src.relative_to(self.root)), self.root)
        self.assertEqual(resolved, "libs/foo.ts")

    def test_directory_alias_probes_index_file(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": ".", "paths": {"@scope/*": ["libs/*"]}}})
        self._touch("libs/marketplace/index.tsx", "export const x = 1;\n")
        src = self._touch("apps/web/src/main.ts")
        resolved = self.mod._resolve_ts_import_via_tsconfig("@scope/marketplace", str(src.relative_to(self.root)), self.root)
        self.assertEqual(resolved, "libs/marketplace/index.tsx")

    def test_exact_alias_resolves(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": ".", "paths": {"@scope/marketplace": ["libs/marketplace/src/index.ts"]}}})
        self._touch("libs/marketplace/src/index.ts", "export const f = 1;\n")
        src = self._touch("apps/web/src/main.ts")
        resolved = self.mod._resolve_ts_import_via_tsconfig("@scope/marketplace", str(src.relative_to(self.root)), self.root)
        self.assertEqual(resolved, "libs/marketplace/src/index.ts")

    def test_no_match_returns_none(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": ".", "paths": {"@scope/*": ["libs/*/src/index.ts"]}}})
        src = self._touch("apps/web/src/main.ts")
        self.assertIsNone(self.mod._resolve_ts_import_via_tsconfig("react", str(src.relative_to(self.root)), self.root))
        self.assertIsNone(self.mod._resolve_ts_import_via_tsconfig("@scope/missing", str(src.relative_to(self.root)), self.root))

    def test_relative_imports_skip_alias_resolution(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": ".", "paths": {"./local/*": ["libs/local/*"]}}})
        src = self._touch("apps/web/src/main.ts")
        self.assertIsNone(self.mod._resolve_ts_import_via_tsconfig("./helper", str(src.relative_to(self.root)), self.root))
        self.assertIsNone(self.mod._resolve_ts_import_via_tsconfig("../sibling", str(src.relative_to(self.root)), self.root))

    def test_baseurl_resolves_paths_relative_to_tsconfig(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": "./packages", "paths": {"@x/*": ["x/*"]}}})
        self._touch("packages/x/foo.ts", "export const y = 1;\n")
        src = self._touch("apps/web/main.ts")
        resolved = self.mod._resolve_ts_import_via_tsconfig("@x/foo", str(src.relative_to(self.root)), self.root)
        self.assertEqual(resolved, "packages/x/foo.ts")

    def test_no_paths_configured_returns_none(self):
        self._write_tsconfig({"compilerOptions": {}})
        src = self._touch("apps/web/src/main.ts")
        self.assertIsNone(self.mod._resolve_ts_import_via_tsconfig("@x/y", str(src.relative_to(self.root)), self.root))

    def test_malformed_tsconfig_returns_none(self):
        self._write_tsconfig("{ not json at all }}}")
        src = self._touch("apps/web/src/main.ts")
        self.assertIsNone(self.mod._resolve_ts_import_via_tsconfig("@x/y", str(src.relative_to(self.root)), self.root))

    def test_results_cached_per_tsconfig(self):
        self._write_tsconfig({"compilerOptions": {"baseUrl": ".", "paths": {"@a/*": ["libs/*"]}}})
        self._touch("libs/foo.ts", "export const x = 1;\n")
        src = self._touch("apps/web/src/main.ts")
        self.mod._resolve_ts_import_via_tsconfig("@a/foo", str(src.relative_to(self.root)), self.root)
        self.assertEqual(len(self.mod._TSCONFIG_PATHS_CACHE), 1)
        self.assertEqual(len(self.mod._TSCONFIG_DISCOVERY_CACHE), 1)
        src2 = self._touch("apps/api/src/main.ts")
        self.mod._resolve_ts_import_via_tsconfig("@a/foo", str(src2.relative_to(self.root)), self.root)
        self.assertEqual(len(self.mod._TSCONFIG_PATHS_CACHE), 1)
        self.assertEqual(len(self.mod._TSCONFIG_DISCOVERY_CACHE), 2)


class OverloadSelfEdgeClassificationTests(unittest.TestCase):
    """Wave 1p2q3 (1p2td): self-edge classification for overloaded methods.

    A self-edge on a per-file qname-merged overload node is tagged as either
    `recursion` (call signature matches enclosing overload), `overload_forwarding`
    (call signature matches a different overload registered on the same node),
    or `unknown` (signatures missing or ambiguous).
    """

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _self_edges(self, payload):
        return [
            e for e in payload.get("edges", [])
            if e.get("relation") == "calls" and e.get("source") == e.get("target")
        ]

    # AC-2/3: Swift label-fingerprint case (field reproducer).
    def test_swift_overload_forwarding_classified_as_overload_forwarding(self):
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available")
        # 3-param convenience overload forwards to 4-param implementation.
        files = {
            "Controller.swift": (
                "class Controller {\n"
                "  func calc(base: Int, offset: Int, custom: Int) -> Int {\n"
                "    return calc(base: base, offset: offset, custom: custom, roll: true)\n"
                "  }\n"
                "  func calc(base: Int, offset: Int, custom: Int, roll: Bool) -> Int {\n"
                "    return base + offset + custom\n"
                "  }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        self_edges = self._self_edges(payload)
        # The 3-param overload's forwarding call is a self-edge after merge.
        forwarding = [e for e in self_edges if e.get("self_edge_kind") == "overload_forwarding"]
        self.assertTrue(
            forwarding,
            f"expected an overload_forwarding self-edge; got self-edges: {self_edges}",
        )

    def test_swift_recursion_classified_as_recursion(self):
        try:
            import tree_sitter_swift  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_swift not available")
        # Same-signature recursive call.
        files = {
            "Rec.swift": (
                "class Rec {\n"
                "  func loop(n: Int) -> Int {\n"
                "    if n <= 0 { return 0 }\n"
                "    return loop(n: n - 1) + 1\n"
                "  }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        self_edges = self._self_edges(payload)
        recursion = [e for e in self_edges if e.get("self_edge_kind") == "recursion"]
        self.assertTrue(
            recursion,
            f"expected a recursion self-edge; got self-edges: {self_edges}",
        )

    # AC-4/5: Java arity-fingerprint cases.
    def test_java_overload_forwarding_classified_as_overload_forwarding(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available")
        files = {
            "src/Calc.java": (
                "class Calc {\n"
                "    int calc(int a, int b) { return calc(a, b, 0); }\n"
                "    int calc(int a, int b, int c) { return a + b + c; }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        self_edges = self._self_edges(payload)
        forwarding = [e for e in self_edges if e.get("self_edge_kind") == "overload_forwarding"]
        self.assertTrue(
            forwarding,
            f"expected an overload_forwarding self-edge; got self-edges: {self_edges}",
        )

    def test_java_recursion_classified_as_recursion(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available")
        files = {
            "src/Rec.java": (
                "class Rec {\n"
                "    int loop(int n) {\n"
                "        if (n <= 0) return 0;\n"
                "        return loop(n - 1) + 1;\n"
                "    }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        self_edges = self._self_edges(payload)
        recursion = [e for e in self_edges if e.get("self_edge_kind") == "recursion"]
        self.assertTrue(
            recursion,
            f"expected a recursion self-edge; got self-edges: {self_edges}",
        )

    # AC-7: non-overloading language → no field added.
    def test_python_self_edge_carries_no_self_edge_kind(self):
        # Python isn't in _OVERLOAD_LANGUAGES — self-edge stays bare.
        files = {
            "src/rec.py": (
                "def loop(n):\n"
                "    if n <= 0:\n"
                "        return 0\n"
                "    return loop(n - 1) + 1\n"
            ),
        }
        payload = self._build(files)
        self_edges = self._self_edges(payload)
        for e in self_edges:
            self.assertNotIn(
                "self_edge_kind", e,
                f"non-overloading languages must not gain self_edge_kind; got: {e}",
            )

    # AC-8: param_signatures on the merged node.
    def test_param_signatures_attached_to_merged_overload_node(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available")
        files = {
            "src/Calc.java": (
                "class Calc {\n"
                "    int calc(int a) { return 1; }\n"
                "    int calc(int a, int b) { return 2; }\n"
                "    int calc(int a, int b, int c) { return 3; }\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calc_nodes = [n for n in payload.get("nodes", []) if n.get("id", "").endswith("::Calc.calc")]
        self.assertTrue(calc_nodes, "expected Calc.calc node in payload")
        sigs = calc_nodes[0].get("param_signatures") or []
        # Three overloads with arity 1/2/3.
        self.assertEqual(sorted(sigs), ["arity:1", "arity:2", "arity:3"])


class TsImportedNameExtractionTests(unittest.TestCase):
    """Wave 1p2q3 (1p2tf): _ts_extract_imported_names handles named, default,
    namespace, type-only, and aliased import shapes."""

    def setUp(self):
        try:
            import tree_sitter_typescript  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_typescript not available")
        self.mod = load_graph_indexer()

    def _parse_imports(self, source: str):
        import tree_sitter_typescript
        from tree_sitter import Language, Parser
        lang = Language(tree_sitter_typescript.language_typescript())
        parser = Parser(lang)
        tree = parser.parse(source.encode("utf-8"))
        nodes = []
        def walk(n):
            if n.type == "import_statement":
                nodes.append(n)
            for c in n.children:
                walk(c)
        walk(tree.root_node)
        return nodes, source.encode("utf-8")

    def test_named_import_extracts_each_name(self):
        nodes, src = self._parse_imports("import { Foo, Bar } from '@a/b';")
        self.assertEqual(self.mod._ts_extract_imported_names(nodes[0], src), ["Foo", "Bar"])

    def test_default_import_extracts_default_name(self):
        nodes, src = self._parse_imports("import Default from './x';")
        self.assertEqual(self.mod._ts_extract_imported_names(nodes[0], src), ["Default"])

    def test_namespace_import_extracts_namespace_name(self):
        nodes, src = self._parse_imports("import * as Util from './u';")
        self.assertEqual(self.mod._ts_extract_imported_names(nodes[0], src), ["Util"])

    def test_type_only_named_import_extracts_name(self):
        nodes, src = self._parse_imports("import type { Foo } from '@a/b';")
        self.assertEqual(self.mod._ts_extract_imported_names(nodes[0], src), ["Foo"])

    def test_aliased_named_import_uses_local_alias(self):
        nodes, src = self._parse_imports("import { Foo as F } from '@a/b';")
        self.assertEqual(self.mod._ts_extract_imported_names(nodes[0], src), ["F"])

    def test_combined_default_plus_named_extracts_both(self):
        nodes, src = self._parse_imports("import Def, { Foo, Bar } from '@a/b';")
        names = self.mod._ts_extract_imported_names(nodes[0], src)
        self.assertIn("Def", names)
        self.assertIn("Foo", names)
        self.assertIn("Bar", names)

    def test_side_effect_import_returns_empty(self):
        nodes, src = self._parse_imports("import './polyfill';")
        self.assertEqual(self.mod._ts_extract_imported_names(nodes[0], src), [])


class TsReceiverTypeViaImportsTests(unittest.TestCase):
    """Wave 1p2q3 (1p2tf): receiver-type resolution via tsconfig.paths-resolved
    imports. The Nx monorepo case — imported types on aliased specifiers must
    bind cross-package calls to project nodes with RECEIVER_RESOLVED confidence."""

    def setUp(self):
        try:
            import tree_sitter_typescript  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_typescript not available")
        self.mod = load_graph_indexer()
        self.mod._TSCONFIG_PATHS_CACHE.clear()
        self.mod._TSCONFIG_DISCOVERY_CACHE.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")
        # Synthetic Nx-shaped layout with tsconfig.base.json.
        (self.root / "tsconfig.base.json").write_text(
            '{"compilerOptions": {"baseUrl": ".", "paths": {"@scope/*": ["libs/*/src/index.ts"]}}}',
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _calls(self, payload):
        return [e for e in payload.get("edges", []) if e.get("relation") == "calls"]

    def test_aliased_import_call_resolves_to_project_with_receiver_resolved(self):
        files = {
            "libs/lib/src/index.ts": (
                "export class Foo {\n"
                "  bar(): number { return 1; }\n"
                "}\n"
            ),
            "apps/web/src/main.ts": (
                "import { Foo } from '@scope/lib';\n"
                "export function caller(foo: Foo): number {\n"
                "  return foo.bar();\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # Expect a RECEIVER_RESOLVED edge from caller → libs/lib/src/index.ts::Foo.bar
        receiver_edges = [
            e for e in calls
            if e.get("confidence") == "RECEIVER_RESOLVED"
            and e.get("target") == "libs/lib/src/index.ts::Foo.bar"
        ]
        self.assertTrue(
            receiver_edges,
            f"expected RECEIVER_RESOLVED edge to project Foo.bar; got calls: {calls}",
        )

    def test_external_import_does_not_get_promoted(self):
        # `react` doesn't have a paths alias and there's no `react` file on disk;
        # the receiver type must stay external::*.
        files = {
            "apps/web/src/main.ts": (
                "import React from 'react';\n"
                "export function caller(r: React): string {\n"
                "  return r.useState();\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = self._calls(payload)
        # No edge should target a project node for React.useState.
        for e in calls:
            target = str(e.get("target") or "")
            self.assertFalse(
                target.endswith("React.useState") and not target.startswith("external::"),
                f"react should stay external; got: {e}",
            )

    def test_nx_project_detected_when_nx_json_present(self):
        (self.root / "nx.json").write_text('{"version": "1.0.0"}', encoding="utf-8")
        files = {
            "apps/web/src/main.ts": "export const x = 1;\n",
        }
        payload = self._build(files)
        self.assertTrue(payload.get("nx_project_detected"))

    def test_nx_project_not_detected_without_nx_json(self):
        files = {
            "apps/web/src/main.ts": "export const x = 1;\n",
        }
        payload = self._build(files)
        self.assertFalse(payload.get("nx_project_detected", False))

    def test_attribution_counts_receiver_resolved_gt_zero_on_nx_fixture(self):
        files = {
            "libs/lib/src/index.ts": (
                "export class Foo {\n"
                "  bar(): number { return 1; }\n"
                "}\n"
            ),
            "apps/web/src/main.ts": (
                "import { Foo } from '@scope/lib';\n"
                "export function caller(foo: Foo): number { return foo.bar(); }\n"
            ),
        }
        payload = self._build(files)
        # Count receiver-resolved TS edges in the merged payload.
        receiver_resolved = sum(
            1 for e in payload.get("edges", [])
            if e.get("relation") == "calls"
            and e.get("confidence") == "RECEIVER_RESOLVED"
            and str(e.get("source") or "").endswith(".ts::caller")
        )
        self.assertGreater(
            receiver_resolved, 0,
            f"expected at least one RECEIVER_RESOLVED TS edge; got 0",
        )


class TsBarrelReExportResolutionTests(unittest.TestCase):
    """Wave 1p2q3 (1p2tz): barrel re-export following. tsconfig.paths aliases
    on Nx-shaped monorepos point at `src/index.ts` barrels that re-export from
    `./lib/<name>`. The receiver-type resolver must walk through the barrel
    chain so import_targets points at the actual definition file, not the
    barrel index.

    Per a field configuration supplement: every alias in the tsconfig.base.json
    resolves to a single-file barrel; the dominant Nx pattern.
    """

    def setUp(self):
        try:
            import tree_sitter_typescript  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_typescript not available")
        self.mod = load_graph_indexer()
        self.mod._TSCONFIG_PATHS_CACHE.clear()
        self.mod._TSCONFIG_DISCOVERY_CACHE.clear()
        self.mod._TS_BARREL_PARSE_CACHE.clear()
        self.mod._TS_BARREL_WILDCARDS_CACHE.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    # Helper unit tests for the resolver itself.

    def test_parse_barrel_named_reexport(self):
        barrel = self.root / "lib" / "index.ts"
        barrel.parent.mkdir(parents=True, exist_ok=True)
        barrel.write_text("export { Foo, Bar } from './impl';\n", encoding="utf-8")
        named, wildcards = self.mod._parse_barrel(barrel)
        self.assertEqual(named, {"Foo": "./impl", "Bar": "./impl"})
        self.assertEqual(wildcards, [])

    def test_parse_barrel_renamed_reexport(self):
        barrel = self.root / "lib" / "index.ts"
        barrel.parent.mkdir(parents=True, exist_ok=True)
        barrel.write_text("export { Foo as Bar } from './impl';\n", encoding="utf-8")
        named, _ = self.mod._parse_barrel(barrel)
        self.assertEqual(named, {"Bar": "./impl"})

    def test_parse_barrel_default_reexport(self):
        barrel = self.root / "lib" / "index.ts"
        barrel.parent.mkdir(parents=True, exist_ok=True)
        barrel.write_text("export { default as Foo } from './impl';\n", encoding="utf-8")
        named, _ = self.mod._parse_barrel(barrel)
        self.assertEqual(named, {"Foo": "./impl"})

    def test_parse_barrel_wildcard_reexport(self):
        barrel = self.root / "lib" / "index.ts"
        barrel.parent.mkdir(parents=True, exist_ok=True)
        barrel.write_text("export * from './types';\nexport * from './utils';\n", encoding="utf-8")
        _, wildcards = self.mod._parse_barrel(barrel)
        self.assertEqual(sorted(wildcards), ["./types", "./utils"])

    def test_parse_barrel_cache_keyed_on_mtime(self):
        barrel = self.root / "lib" / "index.ts"
        barrel.parent.mkdir(parents=True, exist_ok=True)
        barrel.write_text("export { Foo } from './a';\n", encoding="utf-8")
        n1, _ = self.mod._parse_barrel(barrel)
        # Cache populated.
        self.assertGreater(
            len([k for k in self.mod._TS_BARREL_PARSE_CACHE if not (isinstance(k, tuple) and len(k) == 3)]),
            0,
        )
        n2, _ = self.mod._parse_barrel(barrel)
        self.assertEqual(n1, n2)

    def test_resolve_through_barrel_named_chain(self):
        # Two-hop chain: index.ts -> lib/impl.ts (declares Foo)
        (self.root / "libs" / "utils" / "src").mkdir(parents=True, exist_ok=True)
        (self.root / "libs" / "utils" / "src" / "index.ts").write_text(
            "export { Foo } from './lib/impl';\n", encoding="utf-8",
        )
        (self.root / "libs" / "utils" / "src" / "lib").mkdir(parents=True, exist_ok=True)
        (self.root / "libs" / "utils" / "src" / "lib" / "impl.ts").write_text(
            "export class Foo { bar() {} }\n", encoding="utf-8",
        )
        result = self.mod._resolve_through_barrel(
            "Foo", "libs/utils/src/index.ts", self.root,
        )
        self.assertEqual(result, "libs/utils/src/lib/impl.ts")

    def test_resolve_through_barrel_renamed_chain(self):
        # Imported as Bar locally, exported by impl.ts as Foo.
        (self.root / "libs" / "utils" / "src").mkdir(parents=True, exist_ok=True)
        (self.root / "libs" / "utils" / "src" / "index.ts").write_text(
            "export { Foo as Bar } from './lib/impl';\n", encoding="utf-8",
        )
        (self.root / "libs" / "utils" / "src" / "lib").mkdir(parents=True, exist_ok=True)
        (self.root / "libs" / "utils" / "src" / "lib" / "impl.ts").write_text(
            "export class Foo { bar() {} }\n", encoding="utf-8",
        )
        # Caller imports Bar; resolver should land on impl.ts (where Foo lives).
        result = self.mod._resolve_through_barrel(
            "Bar", "libs/utils/src/index.ts", self.root,
        )
        self.assertEqual(result, "libs/utils/src/lib/impl.ts")

    def test_resolve_through_barrel_wildcard_finds_declaration(self):
        (self.root / "libs" / "utils" / "src").mkdir(parents=True, exist_ok=True)
        (self.root / "libs" / "utils" / "src" / "index.ts").write_text(
            "export * from './lib/types';\n", encoding="utf-8",
        )
        (self.root / "libs" / "utils" / "src" / "lib").mkdir(parents=True, exist_ok=True)
        (self.root / "libs" / "utils" / "src" / "lib" / "types.ts").write_text(
            "export interface Foo { bar: string; }\n", encoding="utf-8",
        )
        result = self.mod._resolve_through_barrel(
            "Foo", "libs/utils/src/index.ts", self.root,
        )
        self.assertEqual(result, "libs/utils/src/lib/types.ts")

    def test_resolve_through_barrel_no_declaration_falls_back_to_barrel(self):
        (self.root / "libs" / "utils" / "src").mkdir(parents=True, exist_ok=True)
        (self.root / "libs" / "utils" / "src" / "index.ts").write_text(
            "// no re-exports here\n", encoding="utf-8",
        )
        result = self.mod._resolve_through_barrel(
            "Foo", "libs/utils/src/index.ts", self.root,
        )
        # Falls back to barrel since no chain leads to a declaration.
        self.assertEqual(result, "libs/utils/src/index.ts")

    def test_resolve_through_barrel_cycle_detection(self):
        # Set up a cycle: a/index.ts re-exports from ../b, b/index.ts re-exports from ../a.
        (self.root / "a").mkdir(parents=True, exist_ok=True)
        (self.root / "a" / "index.ts").write_text(
            "export { Foo } from '../b';\n", encoding="utf-8",
        )
        (self.root / "b").mkdir(parents=True, exist_ok=True)
        (self.root / "b" / "index.ts").write_text(
            "export { Foo } from '../a';\n", encoding="utf-8",
        )
        # Should terminate without infinite loop.
        result = self.mod._resolve_through_barrel("Foo", "a/index.ts", self.root)
        # Falls back to one of the barrels — either is acceptable, just must not hang.
        self.assertIn(result, ("a/index.ts", "b/index.ts"))

    # End-to-end Nx-shaped fixture mirroring a field tsconfig.paths layout.

    def test_aliased_import_through_barrel_resolves_to_definition_file(self):
        (self.root / "tsconfig.base.json").write_text(
            '{"compilerOptions": {"baseUrl": ".", "paths": {"@scope/utils": ["libs/utils/src/index.ts"]}}}',
            encoding="utf-8",
        )
        files = {
            "libs/utils/src/index.ts": (
                "export { HttpRequest } from './lib/http-request';\n"
            ),
            "libs/utils/src/lib/http-request.ts": (
                "export class HttpRequest {\n"
                "  send(): number { return 1; }\n"
                "}\n"
            ),
            "apps/web/src/main.ts": (
                "import { HttpRequest } from '@scope/utils';\n"
                "export function caller(h: HttpRequest): number {\n"
                "  return h.send();\n"
                "}\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        # Expect a RECEIVER_RESOLVED edge targeting the DEFINITION file, not the barrel.
        definition_edges = [
            e for e in calls
            if e.get("confidence") == "RECEIVER_RESOLVED"
            and e.get("target") == "libs/utils/src/lib/http-request.ts::HttpRequest.send"
        ]
        self.assertTrue(
            definition_edges,
            f"expected RECEIVER_RESOLVED edge through barrel to definition file; got calls: "
            f"{[(e.get('source'), e.get('target'), e.get('confidence')) for e in calls]}",
        )
        # Negative: NO edge should target the barrel directly for this call.
        for e in definition_edges:
            self.assertNotEqual(e.get("target"), "libs/utils/src/index.ts::HttpRequest.send")

    def test_intra_package_relative_import_arrow_const_resolves(self):
        """Wave 1p2q3 (1p2tz post-ship-3 per field v22 prediction): intra-package
        callers using relative imports (`./events`) to call arrow-const-bound
        functions must land RECEIVER_RESOLVED at the definition file. Before
        this fix, the relative-path prefix was lost in `_ts_clean_name`, the
        resolver couldn't tell `./events` apart from `events`, so import_targets
        ended up as `external::events`. The cross-file rewrite pass then
        promoted the edge to the right project node but kept it at EXTRACTED.

        This is the load-bearing case for the 9,379 EXTRACTED edges
        observed in 1.3.11 — intra-package direct calls to arrow-const targets.
        """
        files = {
            "libs/backend/src/lib/events.ts": (
                "export const getRootApp = async (): Promise<number> => { return 1; };\n"
            ),
            "libs/backend/src/lib/caller.ts": (
                "import { getRootApp } from './events';\n"
                "export const callerFn = async (): Promise<number> => { return await getRootApp(); };\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        receiver_edges = [
            e for e in calls
            if e.get("confidence") == "RECEIVER_RESOLVED"
            and e.get("target") == "libs/backend/src/lib/events.ts::getRootApp"
        ]
        self.assertTrue(
            receiver_edges,
            f"expected RECEIVER_RESOLVED edge for intra-package relative-import call to "
            f"arrow-const target; got: {calls}",
        )

    def test_parent_relative_import_arrow_const_resolves(self):
        """Cover `../parent` relative imports too."""
        files = {
            "libs/backend/src/lib/utils/helper.ts": (
                "export const helper = (): number => 1;\n"
            ),
            "libs/backend/src/lib/handlers/main.ts": (
                "import { helper } from '../utils/helper';\n"
                "export const handler = (): number => helper();\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        receiver_edges = [
            e for e in calls
            if e.get("confidence") == "RECEIVER_RESOLVED"
            and e.get("target") == "libs/backend/src/lib/utils/helper.ts::helper"
        ]
        self.assertTrue(
            receiver_edges,
            f"expected RECEIVER_RESOLVED on parent-relative import; got: {calls}",
        )

    def test_extract_import_module_specifier_preserves_dot_prefix(self):
        """The raw-spec helper must preserve `./` and `../` prefixes that
        `_ts_clean_name` strips."""
        try:
            import tree_sitter_typescript  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_typescript not available")
        from tree_sitter import Language, Parser
        import tree_sitter_typescript
        lang = Language(tree_sitter_typescript.language_typescript())
        parser = Parser(lang)
        cases = [
            ("import { x } from './foo';", "./foo"),
            ("import { x } from '../bar/baz';", "../bar/baz"),
            ("import { x } from '@scope/pkg';", "@scope/pkg"),
            ('import { x } from "double-quote";', "double-quote"),
            ("import './side-effect';", "./side-effect"),
        ]
        for source, expected in cases:
            tree = parser.parse(source.encode("utf-8"))
            import_node = None
            for child in tree.root_node.children:
                if child.type == "import_statement":
                    import_node = child
                    break
            self.assertIsNotNone(import_node, f"no import_statement found in {source!r}")
            spec = self.mod._ts_extract_import_module_specifier(import_node, source.encode("utf-8"))
            self.assertEqual(spec, expected, f"raw spec for {source!r}")

    def test_arrow_const_registers_as_function_node(self):
        """Wave 1p2q3 (1p2tz post-ship-2 per field validation): modern
        TS code uses `export const foo = async (args) => { ... }` as the
        dominant function shape. The field smoke test confirmed all three
        target symbols (getRootApplicationForInstallation, setupCognitoUser,
        findOrCreateUserPool) are arrow-const and zero were registered as
        graph nodes on 1.3.10. This test guards the fix end-to-end.
        """
        files = {
            "libs/backend/events.ts": (
                "export const getRootApplicationForInstallation = async (i: any) => { return null; };\n"
                "export const setupCognitoUser = async (i: any) => { return null; };\n"
                "export const findOrCreateUserPool = async () => { return null; };\n"
            ),
        }
        payload = self._build(files)
        node_ids = {n.get("id") for n in payload.get("nodes", [])}
        for name in (
            "getRootApplicationForInstallation",
            "setupCognitoUser",
            "findOrCreateUserPool",
        ):
            expected = f"libs/backend/events.ts::{name}"
            self.assertIn(
                expected, node_ids,
                f"arrow-const symbol {name!r} must register as a graph node",
            )
            # Verify it's registered as kind=function, not kind=variable.
            for n in payload.get("nodes", []):
                if n.get("id") == expected:
                    self.assertEqual(n.get("kind"), "function")
                    break

    def test_arrow_const_function_expression_also_registers(self):
        """Cover the second canonical form: `const X = function() { ... }`."""
        files = {
            "libs/utils/helpers.ts": (
                "export const computeTotal = function(items: number[]): number {\n"
                "  return items.reduce((a, b) => a + b, 0);\n"
                "};\n"
            ),
        }
        payload = self._build(files)
        node_ids = {n.get("id") for n in payload.get("nodes", [])}
        self.assertIn("libs/utils/helpers.ts::computeTotal", node_ids)

    def test_arrow_const_call_inside_attributes_to_const_name(self):
        """Calls FROM inside an arrow-const-bound function should attribute to
        the const name (not the file), so the caller side of the edge is the
        expected symbol when reviewers run code_callhierarchy."""
        files = {
            "libs/svc/index.ts": (
                "export const helperFunc = (): number => { return 1; };\n"
                "export const callerFunc = (): number => { return helperFunc(); };\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        caller_edges = [
            e for e in calls
            if e.get("source") == "libs/svc/index.ts::callerFunc"
        ]
        self.assertTrue(
            caller_edges,
            f"expected `calls` edge sourced at libs/svc/index.ts::callerFunc; got: {calls}",
        )

    def test_intra_file_arrow_const_call_lands_receiver_resolved(self):
        """Wave 1p2q3 (1p2tz post-ship-5 per field v22 stable-state data):
        an intra-file caller of an arrow-const-bound function must produce a
        RECEIVER_RESOLVED edge. The pre-fix code resolved the target correctly
        (`_ts_resolve_target` returned the local symbol id via symbol_lookup)
        but tagged the edge as EXTRACTED — making it invisible to the
        `receiver_resolved` attribution bucket. A `getRootToken` field case had 5
        incoming intra-file callers all landing as EXTRACTED; this test guards
        the promotion."""
        files = {
            "libs/svc/auth.ts": (
                "export const getRootToken = (): string => { return 'tok'; };\n"
                "export const caller1 = (): string => getRootToken();\n"
                "export const caller2 = async (): Promise<string> => await getRootToken();\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        token_edges = [
            e for e in calls
            if e.get("target") == "libs/svc/auth.ts::getRootToken"
        ]
        self.assertTrue(
            token_edges,
            f"expected call edges targeting libs/svc/auth.ts::getRootToken; got: {calls}",
        )
        for e in token_edges:
            self.assertEqual(
                e.get("confidence"), "RECEIVER_RESOLVED",
                f"intra-file arrow-const call must land RECEIVER_RESOLVED, "
                f"not {e.get('confidence')!r}; edge: {e}",
            )

    def test_cross_file_unique_simple_name_call_lands_receiver_resolved(self):
        """The same promotion applies when `symbol_lookup` resolves a unique
        cross-file simple-name match at extraction time. The walker populates
        symbol_lookup from `simple_names` entries with `len(items) == 1`, so
        unambiguous cross-file bare-identifier calls bind directly during
        extraction (not via the cross-file rewrite pass). Confidence must be
        RECEIVER_RESOLVED in that case too."""
        files = {
            "libs/util/format.ts": (
                "export const uniqueFormatterX = (n: number): string => String(n);\n"
            ),
            "libs/app/main.ts": (
                "export const useFormatter = (n: number): string => uniqueFormatterX(n);\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        target_edges = [
            e for e in calls
            if e.get("target") == "libs/util/format.ts::uniqueFormatterX"
            and e.get("source") == "libs/app/main.ts::useFormatter"
        ]
        self.assertTrue(
            target_edges,
            f"expected cross-file unique-simple-name binding edge; got: {calls}",
        )
        self.assertEqual(
            target_edges[0].get("confidence"), "RECEIVER_RESOLVED",
            f"unique cross-file simple-name match must land RECEIVER_RESOLVED; "
            f"got {target_edges[0]}",
        )

    def test_direct_function_call_through_barrel_resolves_to_definition(self):
        """Wave 1p2q3 (1p2tz post-ship): direct function-call dispatch through
        an aliased barrel must produce a RECEIVER_RESOLVED edge at the
        definition file. Per field validation on 1.3.9: barrel method-
        call resolution worked but free-function calls (the majority of
        aliased imports on real codebases) still dropped to external::*.
        """
        (self.root / "tsconfig.base.json").write_text(
            '{"compilerOptions": {"baseUrl": ".", "paths": {"@scope/utils": ["libs/utils/src/index.ts"]}}}',
            encoding="utf-8",
        )
        files = {
            "libs/utils/src/index.ts": (
                "export { httpRequester } from './lib/http-request';\n"
            ),
            "libs/utils/src/lib/http-request.ts": (
                "export function httpRequester(url: string): number { return 1; }\n"
            ),
            "apps/web/src/main.ts": (
                "import { httpRequester } from '@scope/utils';\n"
                "export function caller(): number { return httpRequester('https://x.com'); }\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        receiver_edges = [
            e for e in calls
            if e.get("confidence") == "RECEIVER_RESOLVED"
            and e.get("target") == "libs/utils/src/lib/http-request.ts::httpRequester"
        ]
        self.assertTrue(
            receiver_edges,
            f"expected RECEIVER_RESOLVED edge for direct-function call through barrel; got calls: "
            f"{[(e.get('source'), e.get('target'), e.get('confidence')) for e in calls]}",
        )

    def test_bundler_mode_dot_js_extension_resolves_to_dot_ts(self):
        """Wave 1p2q3 (1p2tz post-ship): TS bundler-mode (TS 5.x) allows source
        to write `./foo.js` and have it resolve to `./foo.ts` at compile time.
        Barrel re-exports written this way must still walk through to the
        definition file.
        """
        (self.root / "tsconfig.base.json").write_text(
            '{"compilerOptions": {"baseUrl": ".", "paths": {"@scope/lib": ["libs/lib/src/index.ts"]}}}',
            encoding="utf-8",
        )
        files = {
            # Barrel uses .js extension; actual file is .ts (bundler-mode).
            "libs/lib/src/index.ts": (
                "export { Worker } from './lib/worker.js';\n"
            ),
            "libs/lib/src/lib/worker.ts": (
                "export class Worker { run(): number { return 1; } }\n"
            ),
            "apps/web/src/main.ts": (
                "import { Worker } from '@scope/lib';\n"
                "export function caller(w: Worker): number { return w.run(); }\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        receiver_edges = [
            e for e in calls
            if e.get("confidence") == "RECEIVER_RESOLVED"
            and e.get("target") == "libs/lib/src/lib/worker.ts::Worker.run"
        ]
        self.assertTrue(
            receiver_edges,
            f"expected bundler-mode .js→.ts resolution; got calls: {calls}",
        )

    def test_alias_collision_both_resolve_to_same_definition(self):
        # Per field supplement: @scope/hooks and @acme/hooks both map to libs/hooks/src/index.ts.
        (self.root / "tsconfig.base.json").write_text(
            '{"compilerOptions": {"baseUrl": ".", "paths": {'
            '"@scope/hooks": ["libs/hooks/src/index.ts"],'
            '"@acme/hooks":  ["libs/hooks/src/index.ts"]'
            '}}}',
            encoding="utf-8",
        )
        files = {
            "libs/hooks/src/index.ts": (
                "export { UseSession } from './lib/use-session';\n"
            ),
            "libs/hooks/src/lib/use-session.ts": (
                "export class UseSession { compute(): number { return 1; } }\n"
            ),
            "apps/scope/src/main.ts": (
                "import { UseSession } from '@scope/hooks';\n"
                "export function scopeCaller(u: UseSession): number { return u.compute(); }\n"
            ),
            "apps/acme/src/main.ts": (
                "import { UseSession } from '@acme/hooks';\n"
                "export function acmeCaller(u: UseSession): number { return u.compute(); }\n"
            ),
        }
        payload = self._build(files)
        calls = [e for e in payload.get("edges", []) if e.get("relation") == "calls"]
        # Both callers should land receiver-resolved edges at the same definition file.
        targets = [
            e.get("target") for e in calls
            if e.get("confidence") == "RECEIVER_RESOLVED"
            and "UseSession.compute" in str(e.get("target") or "")
        ]
        self.assertTrue(targets, f"expected RECEIVER_RESOLVED edges from both aliases; got calls: {calls}")
        # Every receiver-resolved edge for UseSession.compute must land at the same file.
        for t in targets:
            self.assertEqual(t, "libs/hooks/src/lib/use-session.ts::UseSession.compute")


class GeneratedCodeIntegrationTests(unittest.TestCase):
    """End-to-end: generated tag propagates to node payload, cluster fraction, report filters."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict[str, str]) -> dict:
        paths = []
        meta = {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content[:8]}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta.keys()),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def test_generated_tag_propagates_to_nodes(self):
        """A generated-classified file's nodes carry `generated: true` in the merged graph."""
        payload = self._build({
            "src/handwritten.py": "def foo():\n    return 1\n",
            "src/ELParser.java": "/* Generated By:JJTree */\npublic class ELParser { public int parse() { return 1; } }",
        })
        nodes_by_id = {n["id"]: n for n in payload["nodes"]}
        # Handwritten file's nodes are NOT marked generated.
        for nid, node in nodes_by_id.items():
            if nid.startswith("src/handwritten.py"):
                self.assertFalse(node.get("generated"), f"handwritten node tagged generated: {nid}")
        # Generated file's nodes ARE marked generated.
        generated_node_ids = [nid for nid, node in nodes_by_id.items() if node.get("generated")]
        self.assertTrue(
            any(nid.startswith("src/ELParser.java") for nid in generated_node_ids),
            f"Expected ELParser nodes to carry generated: true; got {generated_node_ids}"
        )


class ParallelExtractionSpawnModeTests(unittest.TestCase):
    """Wave 1p2q3 (1p2wd / Bug 4): parallel extraction uses spawn start
    method + worker initializer that registers `graph_indexer` in each
    worker's sys.modules before task unpickling. These tests verify the
    wiring (start method + initializer args) and the initializer's effect.
    The full end-to-end pool spawn is exercised by AC-1's manual
    `build_pack --version <next>` validation step rather than by unit
    tests, because spawning real worker subprocesses materially slows the
    suite for low marginal value (the wiring tests already pin the
    contract).
    """

    def setUp(self):
        self.mod = load_graph_indexer()

    def test_worker_initializer_registers_graph_indexer_in_sys_modules(self):
        """AC-3: the initializer registers `graph_indexer` under that
        canonical name so spawn-mode workers can unpickle the function
        reference `graph_indexer._extract_artifact_for_worker`."""
        import importlib.util as _iu
        import sys as _sys
        graph_indexer_path = str(
            Path(self.mod.__file__).resolve()
            if hasattr(self.mod, "__file__") and self.mod.__file__
            else Path(__file__).resolve().parents[1] / "graph_indexer.py"
        )
        # Snapshot whatever's currently registered (the test runs after
        # load_graph_indexer, which uses a uniquified module name) and
        # restore afterwards so we don't leak state into sibling tests.
        prior = _sys.modules.pop("graph_indexer", None)
        try:
            self.mod._worker_init_graph_indexer(graph_indexer_path)
            self.assertIn("graph_indexer", _sys.modules,
                          "initializer must register the module under the canonical 'graph_indexer' name")
            registered = _sys.modules["graph_indexer"]
            # The registered module must expose the worker entry point so
            # `pool.map(_extract_artifact_for_worker, ...)` unpickling finds it.
            self.assertTrue(hasattr(registered, "_extract_artifact_for_worker"),
                            "registered module lacks _extract_artifact_for_worker — "
                            "unpickling in workers will fail")
            self.assertTrue(callable(registered._extract_artifact_for_worker))
        finally:
            if prior is None:
                _sys.modules.pop("graph_indexer", None)
            else:
                _sys.modules["graph_indexer"] = prior

    def test_auto_scale_worker_count_tiers(self):
        """Wave 1p2q3 (1p2wd post-ship 1.3.30): worker-count auto-scale tiers
        by file count when `WAVEFOUNDRY_GRAPH_PARALLEL_WORKERS` is not set.
        Pin the breakpoints + the full-P-cores cap so a future inadvertent
        change shows up."""
        from unittest.mock import patch
        # Force override-None, simulate an 8-P-core machine so the cap
        # equals 8 P-cores and only binds in the ≥500 tier.
        with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", None), \
             patch.object(self.mod, "_physical_perf_core_count", return_value=8), \
             patch("os.cpu_count", return_value=8):
            # Below 200 files: 2 workers
            self.assertEqual(self.mod._auto_scale_worker_count(0), 2)
            self.assertEqual(self.mod._auto_scale_worker_count(100), 2)
            self.assertEqual(self.mod._auto_scale_worker_count(199), 2)
            # 200-499 files: 3 workers
            self.assertEqual(self.mod._auto_scale_worker_count(200), 3)
            self.assertEqual(self.mod._auto_scale_worker_count(499), 3)
            # ≥500 files: P_cores = 8 with 8 P-cores
            self.assertEqual(self.mod._auto_scale_worker_count(500), 8)
            self.assertEqual(self.mod._auto_scale_worker_count(10_000), 8)

    def test_auto_scale_respects_cpu_count_cap_on_small_machines(self):
        """On a 2-physical-core machine the floor of `max(2, ...)` kicks
        in at every tier."""
        from unittest.mock import patch
        with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", None), \
             patch.object(self.mod, "_physical_perf_core_count", return_value=2), \
             patch("os.cpu_count", return_value=2):
            self.assertEqual(self.mod._auto_scale_worker_count(50), 2)
            self.assertEqual(self.mod._auto_scale_worker_count(300), 2)
            self.assertEqual(self.mod._auto_scale_worker_count(5000), 2)

    def test_auto_scale_uses_cpu_count_fallback_on_non_macos(self):
        """On Linux/Windows where P-core detection isn't applicable,
        `_system_cpu_cap` falls back to `cpu_count() // 2` (approximates
        physical core count on SMT-enabled CPUs)."""
        from unittest.mock import patch
        with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", None), \
             patch.object(self.mod, "_physical_perf_core_count", return_value=None), \
             patch("os.cpu_count", return_value=12):
            # 12-logical-core SMT machine → physical ≈ 6 → cap = 6
            self.assertEqual(self.mod._auto_scale_worker_count(10_000), 6)

    def test_auto_scale_override_wins_unconditionally(self):
        """`WAVEFOUNDRY_GRAPH_PARALLEL_WORKERS=N` overrides auto-scale,
        including the special case of `1` (which disables parallel by
        making `use_parallel` False at the gate)."""
        from unittest.mock import patch
        with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 1):
            self.assertEqual(self.mod._auto_scale_worker_count(10_000), 1)
        with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 7):
            self.assertEqual(self.mod._auto_scale_worker_count(50), 7)
            self.assertEqual(self.mod._auto_scale_worker_count(50_000), 7)

    def test_worker_initializer_swallows_failures_silently(self):
        """The initializer wraps the load in try/except so a malformed
        path doesn't raise out of the worker's startup hook (which would
        leave the worker in a broken state without a clear failure
        signal). The worker will then fail at first-task unpickling with
        a clear ImportError — caught by the parent's graceful-fallback
        branch."""
        # Intentionally bogus path — exec_module would raise.
        try:
            self.mod._worker_init_graph_indexer("/nonexistent/path/to/graph_indexer.py")
        except Exception as exc:  # pragma: no cover — test asserts no exception
            self.fail(f"initializer must swallow load failures; raised {exc!r}")

    def test_parallel_branch_end_to_end_with_real_spawn_workers(self):
        """AC-1 in-suite: spawn-mode workers complete end-to-end on a tiny
        fixture without hanging. Catches regressions where the
        parent's sys.path is not propagated to spawned children — a class
        of bug where the wiring (start method, initializer) looks correct
        but unpickling fails at worker boot. Costs ~3-5s for real
        ProcessPoolExecutor startup; flagged as the load-bearing
        regression for Bug 4 and worth the cost."""
        from unittest.mock import patch

        tmp = tempfile.TemporaryDirectory()
        try:
            root = Path(tmp.name)
            _make_repo(root)
            files: list[Path] = []
            meta: dict = {}
            for i in range(4):
                rel = f"src/m{i}.py"
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(
                    f"def fn_{i}(x):\n    return x + {i}\n\n\nclass C{i}:\n    def m(self):\n        return fn_{i}(1)\n",
                    encoding="utf-8",
                )
                files.append(p)
                meta[rel] = {"hash": f"h{i}"}

            # First: capture the serial-path payload for byte-equivalence
            # comparison. Override resolves to "1 worker → serial path".
            with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 1):
                serial_payload = self.mod.update_graph_index(
                    root=root,
                    index_dir=root / ".wavefoundry" / "index",
                    layer="project",
                    files=files,
                    current_file_meta=meta,
                    changed=set(meta.keys()),
                    removed=set(),
                    walker_version="1",
                    chunker_version="1",
                    verbose=False,
                )

            # Now exercise the parallel branch with real spawn workers. The
            # override forces 2 workers regardless of auto-scale's per-file
            # tier choice. Explicitly request the process backend — the 1.3.27
            # default is threads, but this test specifically exercises the
            # spawn-mode plumbing.
            with patch.object(self.mod, "_PARALLEL_EXTRACTION_THRESHOLD", 2), \
                 patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 2), \
                 patch.object(self.mod, "_PARALLEL_EXTRACTION_BACKEND", "processes"):
                parallel_payload = self.mod.update_graph_index(
                    root=root,
                    index_dir=root / ".wavefoundry" / "index",
                    layer="project",
                    files=files,
                    current_file_meta=meta,
                    changed=set(meta.keys()),
                    removed=set(),
                    walker_version="1",
                    chunker_version="1",
                    verbose=False,
                )
        finally:
            tmp.cleanup()

        # Counts and structure must be identical between serial and parallel
        # paths. The node/edge lists are pre-sorted in `update_graph_index`'s
        # output, so direct equality is meaningful.
        self.assertEqual(
            serial_payload["counts"], parallel_payload["counts"],
            f"serial counts={serial_payload['counts']}, "
            f"parallel counts={parallel_payload['counts']} — "
            "spawn-mode parallel must produce identical output",
        )
        self.assertEqual(
            len(serial_payload["nodes"]), len(parallel_payload["nodes"]),
            "node counts diverged between serial and parallel paths",
        )
        self.assertEqual(
            {n["id"] for n in serial_payload["nodes"]},
            {n["id"] for n in parallel_payload["nodes"]},
            "node id sets diverged between serial and parallel paths",
        )

    def test_thread_backend_end_to_end(self):
        """Wave 1p2q3 (1p2wd post-ship 1.3.27): thread backend (default)
        produces byte-identical output to serial. No spawn, no IPC, no
        pickle — just `ThreadPoolExecutor.map` over the same per-file
        worker function."""
        from unittest.mock import patch

        tmp = tempfile.TemporaryDirectory()
        try:
            root = Path(tmp.name)
            _make_repo(root)
            files: list[Path] = []
            meta: dict = {}
            for i in range(4):
                rel = f"src/m{i}.py"
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(
                    f"def fn_{i}(x):\n    return x + {i}\n\n\nclass C{i}:\n    def m(self):\n        return fn_{i}(1)\n",
                    encoding="utf-8",
                )
                files.append(p)
                meta[rel] = {"hash": f"h{i}"}

            # Serial baseline.
            with patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 1):
                serial_payload = self.mod.update_graph_index(
                    root=root,
                    index_dir=root / ".wavefoundry" / "index",
                    layer="project",
                    files=files,
                    current_file_meta=meta,
                    changed=set(meta.keys()),
                    removed=set(),
                    walker_version="1",
                    chunker_version="1",
                    verbose=False,
                )

            # Thread backend (default in 1.3.27).
            with patch.object(self.mod, "_PARALLEL_EXTRACTION_THRESHOLD", 2), \
                 patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 2), \
                 patch.object(self.mod, "_PARALLEL_EXTRACTION_BACKEND", "threads"):
                parallel_payload = self.mod.update_graph_index(
                    root=root,
                    index_dir=root / ".wavefoundry" / "index",
                    layer="project",
                    files=files,
                    current_file_meta=meta,
                    changed=set(meta.keys()),
                    removed=set(),
                    walker_version="1",
                    chunker_version="1",
                    verbose=False,
                )
        finally:
            tmp.cleanup()

        self.assertEqual(
            serial_payload["counts"], parallel_payload["counts"],
            f"thread backend output must match serial; "
            f"serial counts={serial_payload['counts']}, "
            f"parallel counts={parallel_payload['counts']}",
        )
        self.assertEqual(
            {n["id"] for n in serial_payload["nodes"]},
            {n["id"] for n in parallel_payload["nodes"]},
        )

    def test_parallel_branch_wires_spawn_and_initializer(self):
        """AC-2 wiring: when the use_parallel branch fires, the
        ProcessPoolExecutor is constructed with the spawn start method and
        with `_worker_init_graph_indexer` as the initializer. Verifies
        the contract without actually spawning workers (we spy on the
        executor construction)."""
        from unittest.mock import patch, MagicMock

        captured: dict = {}

        class _SpyExecutor:
            def __init__(self, *args, **kwargs):
                captured["args"] = args
                captured["kwargs"] = kwargs

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def map(self, fn, args, chunksize=1):
                # Run the task function in-process so the test exercises
                # the same code path the workers would, without forking.
                for item in args:
                    yield fn(item)

        # The parallel branch only fires when there are ≥THRESHOLD code
        # files AND the auto-scaled worker count is > 1. We patch the
        # threshold to a low value and force the worker count via the
        # `_PARALLEL_EXTRACTION_WORKERS_OVERRIDE` (which trumps auto-scale).
        tmp = tempfile.TemporaryDirectory()
        try:
            root = Path(tmp.name)
            _make_repo(root)
            files: list[Path] = []
            meta: dict = {}
            for i in range(3):
                rel = f"src/m{i}.py"
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(f"def fn_{i}():\n    return {i}\n", encoding="utf-8")
                files.append(p)
                meta[rel] = {"hash": f"h{i}"}

            with patch.object(self.mod, "_PARALLEL_EXTRACTION_THRESHOLD", 2), \
                 patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", 2), \
                 patch.object(self.mod, "_PARALLEL_EXTRACTION_BACKEND", "processes"), \
                 patch("concurrent.futures.ProcessPoolExecutor", _SpyExecutor):
                self.mod.update_graph_index(
                    root=root,
                    index_dir=root / ".wavefoundry" / "index",
                    layer="project",
                    files=files,
                    current_file_meta=meta,
                    changed=set(meta.keys()),
                    removed=set(),
                    walker_version="1",
                    chunker_version="1",
                    verbose=False,
                )
        finally:
            tmp.cleanup()

        # The pool MUST have been constructed with our initializer wired.
        kwargs = captured.get("kwargs") or {}
        self.assertIs(
            kwargs.get("initializer"),
            self.mod._worker_init_graph_indexer,
            "ProcessPoolExecutor must be constructed with _worker_init_graph_indexer as initializer; "
            f"got initializer={kwargs.get('initializer')!r}",
        )
        initargs = kwargs.get("initargs")
        self.assertIsNotNone(initargs)
        self.assertEqual(len(initargs), 1,
                         "initargs must be a single-element tuple carrying the graph_indexer.py path")
        self.assertTrue(
            Path(initargs[0]).name == "graph_indexer.py",
            f"initargs[0] should be the absolute path to graph_indexer.py; got {initargs[0]!r}",
        )
        # And the start method must be spawn (verified through the mp_context).
        mp_ctx = kwargs.get("mp_context")
        self.assertIsNotNone(mp_ctx, "mp_context must be passed to ProcessPoolExecutor")
        self.assertEqual(mp_ctx.get_start_method(), "spawn",
                         f"start method must be 'spawn' (Bug 4 fix); got {mp_ctx.get_start_method()!r}")


class ConstantGraphTests(unittest.TestCase):
    """Wave 1p4ls: constant nodes (kind="constant") + faithfulness-gated function->constant
    `reads` edges across all core languages. Reuses the 1p4mf chunk-lane detection (one detector,
    two consumers). Reader names are >2 chars so the short-symbol prune keeps them."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict) -> dict:
        paths, meta = [], {}
        for rel, content in files.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            paths.append(p)
            meta[rel] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index", layer="project",
            files=paths, current_file_meta=meta, changed=set(meta), removed=set(),
            walker_version="1", chunker_version="1", verbose=False)

    # (rel_path, source, const_simple_suffix, reader_simple_suffix)
    _CASES = [
        ("python", "ind.py",
         'RERANKER_MODEL = "example/reranker"\n\ndef get_model():\n    return RERANKER_MODEL\n',
         "RERANKER_MODEL", "get_model"),
        ("go", "a.go",
         "package main\nconst MaxRetries = 3\nfunc compute() int { return MaxRetries }\n",
         "MaxRetries", "compute"),
        ("java", "B.java",
         "class B {\n  static final int MAX_SIZE = 100;\n  int compute() { return MAX_SIZE; }\n}\n",
         "MAX_SIZE", "compute"),
        ("rust", "c.rs",
         "const LIMIT: u32 = 3;\nfn compute() -> u32 { LIMIT }\n",
         "LIMIT", "compute"),
        ("kotlin", "d.kt",
         'const val API_URL = "x"\nfun fetchUrl(): String { return API_URL }\n',
         "API_URL", "fetchUrl"),
        ("csharp", "E.cs",
         "class E { const int MaxRetries = 3; int compute() { return MaxRetries; } }",
         "MaxRetries", "compute"),
        ("swift", "f.swift",
         'let apiURL = "x"\nfunc fetchUrl() -> String { return apiURL }\n',
         "apiURL", "fetchUrl"),
        ("ruby", "g.rb",
         "class Svc\n  LIMIT = 5\n  def compute\n    LIMIT\n  end\nend\n",
         "LIMIT", "compute"),
        ("php", "h.php",
         "<?php\nconst MAX_SIZE = 100;\nfunction compute() { return MAX_SIZE; }\n",
         "MAX_SIZE", "compute"),
        ("typescript", "i.ts",
         'const API_URL = "x";\nfunction fetchUrl() { return API_URL; }\n',
         "API_URL", "fetchUrl"),
    ]

    def test_constant_node_and_reads_edge_per_language(self):
        """AC-1 + AC-2: each core language emits a kind="constant" node and a reader->constant
        `reads` edge. A grammar that silently failed would drop both, FAILing here (not skipping)."""
        for lang, rel, src, const_suffix, reader_suffix in self._CASES:
            with self.subTest(language=lang):
                payload = self._build({rel: src})
                consts = [n for n in payload["nodes"]
                          if n.get("kind") == "constant" and n["id"].split("::")[-1].split(".")[-1] == const_suffix]
                self.assertTrue(consts, f"[{lang}] no constant node ending in {const_suffix}; "
                                        f"got {[n['id'] for n in payload['nodes'] if n.get('kind')=='constant']}")
                const_id = consts[0]["id"]
                reads = [e for e in payload["edges"]
                         if e.get("relation") == "reads" and e.get("target") == const_id
                         and e.get("source", "").split("::")[-1].split(".")[-1] == reader_suffix]
                self.assertTrue(reads, f"[{lang}] no reads edge {reader_suffix}->{const_id}; "
                                       f"reads={[(e['source'],e['target']) for e in payload['edges'] if e.get('relation')=='reads']}")

    def test_constant_value_captured(self):
        """AC-1: a simple-literal RHS is captured on the node's `value`."""
        payload = self._build({"ind.py": 'RERANKER_MODEL = "example/reranker"\n'})
        node = next(n for n in payload["nodes"] if n["id"].endswith("::RERANKER_MODEL"))
        self.assertEqual(node.get("kind"), "constant")
        self.assertIn("example/reranker", str(node.get("value")))

    def test_python_local_shadow_not_bound(self):
        """AC-5: a function-local assignment shadowing a module constant must NOT emit a reads
        edge to the module constant (the local-shadow guard)."""
        payload = self._build({"ind.py":
            "MAX_RETRIES = 3\n\ndef shadower():\n    MAX_RETRIES = 99\n    return MAX_RETRIES\n"})
        reads = [e for e in payload["edges"]
                 if e.get("relation") == "reads" and e.get("source", "").endswith("::shadower")]
        self.assertEqual(reads, [], "local shadow must not bind the module constant")

    def test_ambiguous_twin_constant_stays_unresolved(self):
        """AC-5: a bare read of a constant name defined in TWO modules (no import) must NOT bind a
        coincidental twin — symbol_lookup uniqueness keeps it unresolved."""
        payload = self._build({
            "a.py": "LIMIT = 1\n",
            "b.py": "LIMIT = 2\n",
            "c.py": "def use_limit():\n    return LIMIT\n",
        })
        reads = [e for e in payload["edges"]
                 if e.get("relation") == "reads" and e.get("source", "").endswith("::use_limit")]
        self.assertEqual(reads, [], f"ambiguous twin must stay unresolved; got {reads}")

    def test_constant_excluded_function_local(self):
        """A function-local constant is NOT a constant node (scope gate)."""
        payload = self._build({"ind.py":
            "def f():\n    LOCAL_CONST = 9\n    return LOCAL_CONST\n"})
        self.assertEqual(
            [n["id"] for n in payload["nodes"] if n.get("kind") == "constant"], [],
            "function-local constants must not be graph nodes")

    def test_cross_module_imported_constant_read(self):
        """AC-2 (imported): a function reading a constant imported from ANOTHER module gets a reads
        edge (resolved cross-module in finalize). An imported FUNCTION is NOT bound as a read."""
        payload = self._build({
            "consts.py": 'RERANKER_MODEL = "bge"\n\ndef helper():\n    return 1\n',
            "reader.py": "from consts import RERANKER_MODEL, helper\n\n"
                         "def use_model():\n    x = helper()\n    return RERANKER_MODEL\n",
        })
        reads = [(e["source"].split("::")[-1], e["target"]) for e in payload["edges"]
                 if e.get("relation") == "reads"]
        self.assertIn(("use_model", "consts.py::RERANKER_MODEL"), reads)
        self.assertFalse(any("helper" in tgt for _, tgt in reads),
                         "imported FUNCTION must not be bound as a constant read")
        self.assertFalse(any(tgt.startswith("external::") for _, tgt in reads),
                         "unresolved external:: reads must be dropped, not persisted")

    def test_typescript_enum_members_are_constant_nodes(self):
        """AC-3 (1p4q4): TS `enum` / `const enum` / `export enum` members become `kind="constant"`
        nodes (`Enum.Member`) carrying their literal value; the enum TYPE stays a class node."""
        payload = self._build({"e.ts":
            'enum Status { ACTIVE = 0, FAILED = 1 }\n'
            'const enum Dir { Upward, Downward }\n'
            'export enum Color { Crimson = "r" }\n'})
        consts = {n["id"].split("::")[-1]: n.get("value")
                  for n in payload["nodes"] if n.get("kind") == "constant"}
        for m in ("Status.ACTIVE", "Status.FAILED", "Dir.Upward", "Dir.Downward", "Color.Crimson"):
            self.assertIn(m, consts, f"enum member {m} not a constant node; got {sorted(consts)}")
        self.assertEqual(consts["Status.ACTIVE"], "0")
        self.assertEqual(consts["Color.Crimson"], '"r"')
        classes = {n["id"].split("::")[-1] for n in payload["nodes"] if n.get("kind") == "class"}
        self.assertIn("Status", classes, "the enum type stays a class node alongside its member constants")

    def test_short_enum_members_survive_short_symbol_prune(self):
        """Review D2/F1: short (≤2-char) enum members like `Status.OK` / `Dir.Up` — the wave's own
        canonical AC examples — are value-carrying constant nodes and must NOT be dropped by the
        short-symbol prune (constants are exempt). `code_definition("OK")` depends on this."""
        payload = self._build({"s.ts":
            "enum Status { OK = 0, FAIL = 1 }\nconst enum Dir { Up, Down }\n"})
        consts = {n["id"].split("::")[-1]: n.get("value")
                  for n in payload["nodes"] if n.get("kind") == "constant"}
        for m in ("Status.OK", "Status.FAIL", "Dir.Up", "Dir.Down"):
            self.assertIn(m, consts, f"short enum member {m} pruned from graph; got {sorted(consts)}")
        self.assertEqual(consts["Status.OK"], "0")

    def test_namespace_scoped_enum_members_do_not_collide(self):
        """Review D1: two same-named enums in two different namespaces must produce DISTINCT member
        nodes (NS-qualified) — the graph walker doesn't push a namespace scope, so the member qname
        must recover the enclosing namespace prefix from the AST, else NSB clobbers NSA's value."""
        payload = self._build({"s.ts":
            "namespace NSA { export enum Inner { AAA = 1 } }\n"
            "namespace NSB { export enum Inner { AAA = 2 } }\n"})
        consts = {n["id"].split("::")[-1]: n.get("value")
                  for n in payload["nodes"] if n.get("kind") == "constant"}
        self.assertEqual(consts.get("NSA.Inner.AAA"), "1", f"NSA member missing/clobbered; got {sorted(consts)}")
        self.assertEqual(consts.get("NSB.Inner.AAA"), "2", f"NSB member missing/clobbered; got {sorted(consts)}")

    def test_simple_name_stays_first_dot_split_to_avoid_overbind(self):
        """Guard (adversarial review): `_simple_name` must stay `split('.',1)` (first dot), NOT rsplit.
        Returning the bare leaf for a 2+-level-nested id over-binds the unguarded bare-call/bare-read
        paths (verified: nested-method call over-bind; param-shadow read over-fire; import-read shadow
        dropping 5 correct external:: edges on a real file). Nested member-access CONSTANT reads are a
        separate faithful (exact qualified-path) follow-on — see the guard comment on `_simple_name`."""
        sn = load_graph_indexer()._simple_name
        self.assertEqual(sn("f.swift::Cfg.limit"), "limit")                              # 1-level: leaf
        self.assertEqual(sn("f.swift::Outer.Inner.TOKEN"), "Inner.TOKEN")                # 2-level: NOT bare leaf
        self.assertEqual(sn("f.swift::A.B.C.run"), "B.C.run")                            # deep: first dot only

    def test_member_access_constant_read_resolves(self):
        """Member-access read attribution: a CONSTANT read via a qualified path (`Enum.MEMBER`,
        `Outer.Inner.CONST`) produces a `reads` edge by EXACT qname match — covering TS enum members
        (whose trailing `property_identifier` the leaf-capture never sees) and 2+-level-nested
        constants in every language whose member-access node is recognized. Reader names are >2 chars
        so the short-symbol prune keeps them."""
        # TS enum member (member_expression)
        ts = self._build({"a.ts": "enum Status { ACTIVE = 1 }\nfunction reader() { return Status.ACTIVE; }\n"})
        self._assert_reads_in(ts, ("reader", "Status.ACTIVE"))
        # TS namespace enum member (the JS-TS surface) — qualified NS.E.MEMBER
        nsts = self._build({"b.ts": "namespace NS { export enum E { ALPHA = 1 } }\nfunction reader() { return NS.E.ALPHA; }\n"})
        self._assert_reads_in(nsts, ("reader", "NS.E.ALPHA"))
        # Swift nested static (navigation_expression) — the field exact shape
        sw = self._build({"s.swift":
            "struct AppConstants {\n  struct Network { static let userAgent = \"x\" }\n}\n"
            "class NotificationDispatcher { func dispatch() -> String { return AppConstants.Network.userAgent } }\n"})
        self._assert_reads_in(sw, ("NotificationDispatcher.dispatch", "AppConstants.Network.userAgent"))
        # Java 2-level (field_access)
        jv = self._build({"C.java":
            "class Outer { static class Inner { static final String TOKEN=\"T\"; } String reader(){ return Outer.Inner.TOKEN; } }\n"})
        self._assert_reads_in(jv, ("Outer.reader", "Outer.Inner.TOKEN"))

    def test_member_access_read_is_faithful_no_overbind(self):
        """Faithfulness (adversarial — the cases that sank the `_simple_name` rsplit attempt): the
        member-access path approach is exact-qname + const-gated, so a bare parameter/local that
        shares a leaf with a nested constant, and an explicitly-imported same-leaf symbol, must NOT
        wrong-bind to the nested constant."""
        # (a) a function reading its own PARAMETER `TOKEN` must NOT bind the nested const Outer.Inner.TOKEN
        pj = self._build({"P.java":
            "class Outer { static class Inner { static final String TOKEN=\"T\"; } String handle(String TOKEN){ return TOKEN; } }\n"})
        self.assertEqual([e for e in pj["edges"] if e.get("relation") == "reads"], [],
                         "bare parameter read must not bind a same-leaf nested constant")
        # (b) an explicitly-imported `TOKEN` must NOT be shadowed by a same-leaf nested enum member
        it = self._build({
            "c.ts": "export const TOKEN = 1;\n",
            "i.ts": "import { TOKEN } from './c';\nnamespace App { export enum Cfg { TOKEN } }\nfunction f() { return TOKEN; }\n"})
        wrong = [e for e in it["edges"] if e.get("relation") == "reads"
                 and e.get("target", "").endswith("App.Cfg.TOKEN")]
        self.assertEqual(wrong, [], "imported symbol read must not wrong-bind a same-leaf nested enum member")
        # (c) instance access `config.timeout` must NOT bind the 1-level-nested const Outer.config.timeout
        #     via a `_simple_name` partial key (review F1: member-access reads require FULL-qname match).
        inst = self._build({"A.java":
            "class Outer { static class config { static final int timeout=30; } "
            "static class Other { config config; int reader(){ return config.timeout; } } }\n"})
        self.assertEqual([e for e in inst["edges"] if e.get("relation") == "reads"], [],
                         "instance member access must not bind a 1-level-nested const via a partial key")

    def test_member_access_qualifier_shadow_suppressed(self):
        """Faithfulness F4 (review): when a parameter/local is named like a type with a static const and
        accessed as `Name.MEMBER`, the access is on the LOCAL — no `reads` edge to the type's constant
        (the qualifier-shadow guard + property-leaf skip). A genuine `Type.MEMBER` (Type not shadowed)
        still fires."""
        def _reads(payload):
            return [e for e in payload["edges"] if e.get("relation") == "reads"]
        # param shadows a top-level type
        self.assertEqual(_reads(self._build({"s.swift":
            "struct Config { static let value=\"c\" }\nstruct Holder {}\n"
            "func reader(Config: Holder) -> String { return Config.value }\n"})), [],
            "Swift param shadowing a struct must not bind its static const")
        self.assertEqual(_reads(self._build({"k.kt":
            "object Cfg { const val VALUE=1 }\nclass Holder\n"
            "fun reader(Cfg: Holder): Int { return Cfg.VALUE }\n"})), [],
            "Kotlin param shadowing an object must not bind its const")
        # local var shadows a nested type
        self.assertEqual(_reads(self._build({"N.java":
            "class N { static class Status { static final String ACTIVE=\"a\"; } "
            "static class Other { static final String ACTIVE=\"x\"; } "
            "String reader(){ Other Status = new Other(); return Status.ACTIVE; } }\n"})), [],
            "Java local var shadowing a class must not bind its constant")
        # NOT shadowed → the genuine member read still fires
        legit = [(e["source"].split("::")[-1], e["target"].split("::")[-1]) for e in _reads(self._build({"m.kt":
            "object Cfg { const val VALUE=1 }\nfun reader(): Int { return Cfg.VALUE }\n"}))]
        self.assertIn(("reader", "Cfg.VALUE"), legit, f"genuine Type.MEMBER read must still fire; got {legit}")

    def test_object_array_constant_head_read_fires(self):
        """Regression (final review blocker): the property-leaf skip must NOT drop the HEAD of a member
        access. An OBJECT/ARRAY constant read via `CONST.member` / `CONST.length` (where the full path
        is NOT a registered qname) must still emit a `reads` edge to the constant via the captured head.
        (The bug was an `is` identity check on tree-sitter wrappers that blanket-skipped every leaf.)"""
        for rel, src, reader, const in [
            ("a.ts", "const GRAPH_KIND_COLORS = { external: \"#fff\" };\n"
                     "function graphCommunityColor() { return GRAPH_KIND_COLORS.external; }\n",
             "graphCommunityColor", "GRAPH_KIND_COLORS"),
            ("b.ts", "const FRAMEWORK_FLOW = [1,2,3];\nfunction frameworkFlow() { return FRAMEWORK_FLOW.length; }\n",
             "frameworkFlow", "FRAMEWORK_FLOW"),
            ("C.java", "class K { static final int[] RETRY_SCHEDULE_TABLE={1,2}; "
                       "int computeLen(){ return RETRY_SCHEDULE_TABLE.length; } }\n",
             "K.computeLen", "K.RETRY_SCHEDULE_TABLE"),
        ]:
            with self.subTest(file=rel):
                reads = [(e["source"].split("::")[-1], e["target"].split("::")[-1])
                         for e in self._build({rel: src})["edges"] if e.get("relation") == "reads"]
                self.assertIn((reader, const), reads, f"[{rel}] object/array const head read missing; got {reads}")

    def _assert_reads_in(self, payload, pair):
        reads = [(e["source"].split("::")[-1], e["target"].split("::")[-1])
                 for e in payload["edges"] if e.get("relation") == "reads"]
        self.assertIn(pair, reads, f"expected reads {pair}; got {reads}")

    def test_imported_ambiguous_constant_not_external(self):
        """AC-5 (imported): an unresolved imported read never persists as an external:: edge."""
        payload = self._build({
            "x.py": "LIMIT = 1\n",
            "y.py": "LIMIT = 2\n",
            "z.py": "from x import LIMIT\n\ndef use_limit():\n    return LIMIT\n",
        })
        ext = [e for e in payload["edges"]
               if e.get("relation") == "reads" and e.get("target", "").startswith("external::")]
        self.assertEqual(ext, [], "unresolved external:: reads must be dropped")

    def test_kotlin_object_const_read_edge(self):
        """AC-2 (delivery review B1): a `const val` inside an object/companion/class is read by a
        sibling method → a `reads` edge fires. Regression for the const-intercept double-registering
        the declaration's own name-bearing child, which inflated simple_names[name] to len 2 and made
        the same-scope uniqueness lookup skip it (silently zero reads for ALL nested Kotlin consts)."""
        payload = self._build({
            "d.kt": "object Settings {\n  const val TIMEOUT = 30\n"
                    "  fun retrieve(): Int { return TIMEOUT }\n}\n",
        })
        reads = [(e["source"].split("::")[-1], e["target"].split("::")[-1])
                 for e in payload["edges"] if e.get("relation") == "reads"]
        self.assertIn(("Settings.retrieve", "Settings.TIMEOUT"), reads,
                      f"object-const read edge missing; reads={reads}")

    def test_imported_function_with_const_twin_dropped(self):
        """AC-5 (delivery review B2): when the imported symbol is a project FUNCTION (kind gate empties
        the qualified match) and an UNRELATED module defines a coincidental same-name constant, the
        read is DROPPED — never wrong-bound to the twin via a bare simple-name fallback."""
        payload = self._build({
            "modA.py": "def CONFIG():\n    return 1\n",       # imported symbol is a FUNCTION
            "modB.py": "CONFIG = 'real-const'\n",              # coincidental const twin, unrelated
            "reader.py": "from modA import CONFIG\n\ndef use_it():\n    x = CONFIG\n    return x\n",
        })
        reads = [(e["source"].split("::")[-1], e.get("target", "")) for e in payload["edges"]
                 if e.get("relation") == "reads"]
        self.assertFalse(any(t == "modB.py::CONFIG" for _, t in reads),
                         f"imported function must not bind the coincidental const twin; reads={reads}")
        self.assertFalse(any(t.startswith("external::") for _, t in reads),
                         "unresolved external:: reads must be dropped, not persisted")

    def test_imported_thirdparty_name_with_const_twin_dropped(self):
        """AC-5 (delivery review B2): an import from a NON-project (3rd-party) module that happens to
        share a name with a unique project constant must NOT bind that constant — the reader never
        imported it. unique-or-DROP applies to the QUALIFIED import target, not a bare name."""
        payload = self._build({
            "othermod.py": "SHARED = 42\n",
            "reader2.py": "from nonexistent_3rd_party import SHARED\n\n"
                          "def use_shared():\n    return SHARED\n",
        })
        reads = [(e["source"].split("::")[-1], e.get("target", "")) for e in payload["edges"]
                 if e.get("relation") == "reads"]
        self.assertFalse(any(t == "othermod.py::SHARED" for _, t in reads),
                         f"3rd-party import must not bind a same-name project const; reads={reads}")


class GraphBuilderVersionTests(unittest.TestCase):
    """Wave 1p4ls AC-3: the node/edge shape changed (constant nodes + reads edge) so the builder
    version is bumped, forcing a full re-extract against any older cache."""

    def test_graph_builder_version_is_56(self):
        # 1p4ls bumped 25→26 (constant nodes + reads edge); 1p4q4 bumped 26→27 (TS enum member nodes);
        # 1p4q4 review bumped 27→28 (namespace-prefixed enum members + short-symbol-prune exemption);
        # 1p4up bumped 28→29 (member-access constant reads — new function→constant `reads` edges);
        # 1p5c4 bumped 29→30 (oversized-file guard: files over the tree-sitter cap skip AST extraction);
        # 1p61v bumped 30→31 (TS type-alias→`type`, property_signature→`property`; `function`-keyword /
        # non-identifier name guard — node KIND-set + node-set shape change).
        # 1p66e bumped 31→32 (edge-extraction determinism: order-independent cross-file resolution
        # tie-breaks + input fingerprint — resolved edge-set shape stabilizes across rebuilds).
        # 1p7de bumped 32→33→34 (1p7dg generalizes the v23 confidence promotion to all languages —
        # EXTRACTED→RECEIVER_RESOLVED on an already-unique same-file / exact-cross-file bind, target
        # unchanged; 1p7dh adds the `reads_config` edge + the `instruments` node property). 34 supersedes
        # the in-flight 33 test builds: the `instruments` capture was refined to read `namedOneOf(...)` +
        # structural-wrapper-nested matchers — an extraction-output change that gets its own increment.
        # 1p7dh bumped 34→35 (reads_config extended to Java/Spring FILE config: `.properties`/`.yml`/`.yaml`
        # config-key nodes + Java `@Value`/`getProperty` capture into config_read_candidates — new nodes
        # + populated candidates → new reads_config edges, an extraction-output change).
        # 1p9py (wave 1p9q3) bumped 35→36 (compact+gzip+atomic artifact persistence — on-disk FORMAT
        # change; serialization-only, content unchanged; single bump also covers the wave's sibling
        # artifact-shape changes 1p9q1/1p9q2 per the coordinated-single-bump serialization point).
        # 1p9q9 (wave 1p9qh) bumped 36→37 (structured Java import parsing: wildcard package-prefix
        # import edges participate in disambiguation, no spurious external::static, static-import
        # bare-call resolution — extraction-output change; the SINGLE bump also covers the wave's
        # sibling changes 1p9qa inheritance edges + 1p9qb receiver/annotation/package fixes per the
        # coordinated-single-bump serialization point — later lanes do NOT re-bump).
        # Wave 1p9qi bumped 37→38 (coordinated SINGLE bump for the SQL wave: 1p9qc all-relation SQL
        # keyword stoplist + column-token reduction; 1p9qd clause-aware statement-unit rewrite —
        # SQL emits reads + NEW `writes` relation instead of calls/imports, `sql_kind` property;
        # 1p9qe ERROR-region recovery tier — `sql_recovery` provenance + recovery count properties;
        # 1p9qf embedded-SQL capture fragment keys + LITERAL_DERIVED code→table binds +
        # `external::sql::` externals; 1p9qg NEW `maps_to` entity→table relation + orm_entity
        # fragment keys — new relations + relation migration + new fragment keys → re-extract).
        # Wave 1rrx5 bumped 38→39 (coordinated SINGLE bump for the bounded 1p9qi SQL follow-ups:
        # R1 trigger EXECUTE FUNCTION/PROCEDURE action-name phantom removed; R2 MERGE when_clause
        # subquery reads surfaced; R3 DECLARE <type> phantom removed; R4 bracket-quoted external-id
        # normalized to a clean node id; R5 sniff gate recognizes TRUNCATE/ALTER/DROP → embedded
        # writes captured; R6a routine body-definition drop made unconditional — phantom-edge
        # removals + newly-surfaced contained reads → extraction-output change → re-extract. R7 is
        # a read-only diagnostic (no projection change → no CLUSTER_BUILDER_VERSION bump).
        # Wave 1p9q8 bumped 39→40 (coordinated SINGLE bump for graph-index-accuracy: 1p9q4 Python
        # receiver/construction resolution — new RECEIVER_RESOLVED/CONSTRUCTION_RESOLVED calls binds +
        # union/generic over-bind faithfulness fix; 1p9q5 Rust module-path model + `rust_mod_decls`/
        # `rust_inline_mods` node properties + same-module tier (zero productive binds today, node-shape
        # change); 1p9q6 oversized-file line-scan tier — new `extraction: "line_scan"` module/def nodes +
        # `line_scan_defines`/`line_scan_imports`/`line_scan_skipped` properties; 1p9q7 AST-anchored
        # Python/TS `injects`/`binds` DI edges. New nodes + node properties + new/rebound calls +
        # new DI edges → node/edge/property-set shape change → re-extract. NO CLUSTER_BUILDER_VERSION
        # bump: graph_cluster.py projection is unchanged and the graph-fingerprint/builder-version
        # staleness gate already forces the recluster.
        # Wave 1rvdp bumped 40→41 (1rs45 PL/pgSQL loop-body DML recovery: a
        # natively-parsed routine's loop-scaffolding ERROR body is strip-reparsed
        # so the post-LOOP DML is recovered as reads/writes edges + a new
        # `sql_partial_bodies_recovered` module-node count property; extraction-
        # output + node-property shape change. The sibling 1rqh2 tomllib change
        # touches no graph code. NO CLUSTER_BUILDER_VERSION bump).
        # Wave 1rvjs bumped 41→42 (1rvdq SQL schema-DDL faithfulness: phantom
        # column-type/DEFAULT/GENERATED/CHECK reads suppressed via parse-position
        # discrimination — FK/LIKE/CTAS reads preserved; CREATE TYPE/DOMAIN
        # definition nodes; CREATE OPERATOR + row-locking clauses recognized-benign;
        # pseudo-type + skip/locked/nowait stoplist. Extraction-output + node-property
        # shape change. NO CLUSTER_BUILDER_VERSION bump).
        # Wave 1rvjs bumped 42→43 (1rvky Oracle/T-SQL dialect robustness: SELECT
        # INTO table def+write [top-level gated], Oracle GLOBAL TEMPORARY = real
        # table, GO/DUAL recognized, parenthesized-type FK recovery, MERGE-without-
        # INTO recovery. Extraction-output change. NO CLUSTER_BUILDER_VERSION bump).
        # Wave 1ro44 bumped 43→44 (1p8gy agent memory: new `memory` node kind
        # for docs/agents/memory/ records + typed `memory_targets` edges;
        # memory nodes exempt from the zero-edge doc prune. Node/edge shape
        # change. NO CLUSTER_BUILDER_VERSION bump).
        # Wave 1u8r2: direct legacy-pointer inputs are now excluded.
        # Wave 1wpai bumped 45→46 (structural JSON/YAML key nodes lose `calls`
        # edges; three target-side `reads_config` exclusions).
        # Wave 1wpie bumped 46→47 (JSON module nodes carry `evidence_data` +
        # `classification_reasons` when their own CONTENT identifies them as a
        # machine result — node PROPERTY shape change), then 47→48 (the
        # cross-file calls rewrite stops discarding the receiver head: an
        # explicitly imported head that names no project module is
        # AUTHORITATIVE, so `os.cpu_count()` no longer binds to a project
        # function sharing the bare name. Extraction-output change).
        # Wave 1wpie delivery review bumped 48->49 (module-head segments,
        # importable-extension filter, timestamp value validation).
        # Wave 1x6ti (1x5pc) bumped 49->50: the assembly-time dangling-endpoint
        # filter changes the served edge set, so persisted payloads that carry
        # a fragment's re-emitted edge into a deleted doc or a renamed symbol
        # must re-extract.
        # Wave 1x5tq (1x8e1): unresolved doc targets persist for selective retries.
        # Wave 203pu (201wg) bumped 52->53: an unowned member call keeps its
        # external target and carries `unowned_member_call`.
        self.assertEqual(load_graph_indexer().GRAPH_BUILDER_VERSION, "56")


class OversizedTreeSitterGuardTests(unittest.TestCase):
    """Wave 1p5c4: tree-sitter graph extraction is skipped for files over the parse cap so a
    multi-MB/GB blob cannot spin the indexer."""

    def setUp(self):
        self.mod = load_graph_indexer()

    def test_ts_parse_returns_none_over_cap(self):
        import os
        from unittest.mock import patch
        with patch.dict(os.environ, {"WAVEFOUNDRY_MAX_TS_PARSE_BYTES": "100"}):
            self.assertIsNone(self.mod._ts_parse("python", "x = 1\n" * 100))

    def test_ts_parse_allows_small_when_cap_high(self):
        import os
        from unittest.mock import patch
        # A tiny source under the cap is NOT short-circuited by the guard (returns a tree, or
        # None only if tree-sitter itself is unavailable — never blocked by the size check).
        with patch.dict(os.environ, {"WAVEFOUNDRY_MAX_TS_PARSE_BYTES": "1000000"}):
            # The guard must not be the reason for a None here; assert it does not raise.
            self.mod._ts_parse("python", "x = 1\n")


class EdgeExtractionDeterminismTests(unittest.TestCase):
    """1p66e: identical input → identical resolved edge set + input fingerprint.

    The double/shuffled-input builds lock the end-to-end determinism + fingerprint
    contract; `test_pick_shorter_node_id_is_order_independent` is the non-vacuous
    unit lock on the primary tie-break (order-dependent in the pre-fix inline rule).
    """

    FIXTURE = {
        "src/a.py": "def foo():\n    return 42\n",
        "src/b.py": "from src.a import foo\n\n\ndef caller():\n    return foo()\n",
        "src/c.py": "from src.a import foo\n\n\ndef other():\n    return foo()\n",
        "pkg/d.py": "def helper():\n    return 1\n",
        "pkg/e.py": "from pkg.d import helper\n\n\ndef use():\n    return helper()\n",
    }

    def setUp(self):
        self.mod = load_graph_indexer()

    def _build_in(self, root, files, order):
        (root / "docs").mkdir(parents=True, exist_ok=True)
        (root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")
        rels = order if order is not None else list(files.keys())
        paths = []
        meta = {}
        for rel in rels:
            content = files[rel]
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            paths.append(p)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=root,
            index_dir=root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta.keys()),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _edge_set(self, payload):
        return sorted(
            (e.get("source"), e.get("target"), e.get("relation"), e.get("confidence"))
            for e in payload["edges"]
        )

    def test_double_build_identical_edge_set_and_fingerprint(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            p1 = self._build_in(Path(a), self.FIXTURE, None)
            p2 = self._build_in(Path(b), self.FIXTURE, None)
            self.assertEqual(self._edge_set(p1), self._edge_set(p2))
            self.assertTrue(p1.get("input_fingerprint"))
            self.assertEqual(p1["input_fingerprint"], p2["input_fingerprint"])

    def test_shuffled_input_order_identical_edge_set_and_fingerprint(self):
        order1 = list(self.FIXTURE.keys())
        order2 = list(reversed(order1))
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            p1 = self._build_in(Path(a), self.FIXTURE, order1)
            p2 = self._build_in(Path(b), self.FIXTURE, order2)
            self.assertEqual(self._edge_set(p1), self._edge_set(p2))
            self.assertEqual(p1["input_fingerprint"], p2["input_fingerprint"])

    def test_pick_shorter_node_id_is_order_independent(self):
        pick = self.mod._pick_shorter_node_id
        self.assertEqual(pick(None, "x"), "x")
        # Shortest wins regardless of argument order.
        self.assertEqual(pick("aa", "b"), "b")
        self.assertEqual(pick("b", "aa"), "b")
        # Length tie → lexicographically smaller, commutatively (the pre-fix inline
        # `len(a) < len(b)` rule kept first-seen here → order-dependent).
        self.assertEqual(pick("ab", "aa"), "aa")
        self.assertEqual(pick("aa", "ab"), "aa")
        for x, y in [("f/a::x", "g/b::x"), ("m::Foo.bar", "n::Foo.baz"), ("z", "a")]:
            self.assertEqual(pick(x, y), pick(y, x))

    def test_cross_file_resolution_still_faithful(self):
        # No-regression: the cross-file call still resolves to the project node.
        with tempfile.TemporaryDirectory() as a:
            p = self._build_in(Path(a), self.FIXTURE, None)
            calls = [e for e in p["edges"] if e.get("relation") == "calls"]
            targets = [
                e["target"] for e in calls if e.get("source", "").endswith("::caller")
            ]
            self.assertIn("src/a.py::foo", targets)


class GraphArtifactPersistenceTests(unittest.TestCase):
    """Wave 1p9q3 (1p9py): compact, gzip-compressed, atomic graph artifact persistence.

    Writers emit gzip-compressed compact JSON via same-directory temp + os.replace;
    readers sniff the gzip magic bytes with a transparent legacy plain-JSON fallback,
    and any corrupted/truncated artifact degrades to the caller-supplied default.
    """

    SAMPLE = {
        "schema_version": "1",
        "builder_version": "36",
        "layer": "project",
        "counts": {"files": 1, "nodes": 2, "edges": 1},
        "nodes": [
            {"id": "src/app.py", "kind": "file"},
            {"id": "src/app.py::run", "kind": "function", "label": "run"},
        ],
        "edges": [
            {"source": "src/app.py", "target": "src/app.py::run", "relation": "defines", "confidence": "EXTRACTED"},
        ],
        "input_fingerprint": "abc123",
    }

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.path = self.root / "graph" / "project-graph.json"

    def tearDown(self):
        self.tmp.cleanup()

    # -- write format -------------------------------------------------------

    def test_write_json_emits_gzip_compact_sorted(self):
        import gzip
        self.mod._write_json(self.path, self.SAMPLE)
        raw = self.path.read_bytes()
        self.assertEqual(raw[:2], b"\x1f\x8b", "artifact must start with the gzip magic bytes")
        decoded = gzip.decompress(raw).decode("utf-8")
        # Compact separators: no indentation whitespace, no space after ':'.
        self.assertNotIn("\n", decoded)
        self.assertNotIn(": ", decoded)
        self.assertEqual(json.loads(decoded), self.SAMPLE)
        # sort_keys retained: deterministic byte output for identical payloads.
        self.mod._write_json(self.path, dict(reversed(list(self.SAMPLE.items()))))
        self.assertEqual(self.path.read_bytes(), raw)

    def test_write_json_leaves_no_temp_files(self):
        self.mod._write_json(self.path, self.SAMPLE)
        leftovers = [p for p in self.path.parent.iterdir() if p.name != self.path.name]
        self.assertEqual(leftovers, [])

    # -- dual-format read (AC-2) ---------------------------------------------

    def test_read_json_reads_gzip_artifact(self):
        self.mod._write_json(self.path, self.SAMPLE)
        self.assertEqual(self.mod._read_json(self.path, {}), self.SAMPLE)

    def test_read_json_reads_legacy_plain_artifact(self):
        # Pre-upgrade artifact: pretty-printed plain JSON written in place.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.SAMPLE, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.assertEqual(self.mod._read_json(self.path, {}), self.SAMPLE)

    def test_public_alias_is_the_sniffing_reader(self):
        self.assertIs(self.mod.read_json_artifact, self.mod._read_json)

    # -- logical round-trip equivalence (AC-3) --------------------------------

    def test_legacy_roundtrip_yields_identical_payload(self):
        legacy = self.root / "legacy.json"
        legacy.write_text(json.dumps(self.SAMPLE, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        decoded = self.mod._read_json(legacy, None)
        self.mod._write_json(self.path, decoded)
        rewritten = self.mod._read_json(self.path, None)
        self.assertEqual(rewritten, self.SAMPLE)

    # -- corruption contract (AC-4) -------------------------------------------

    def test_truncated_gzip_returns_default(self):
        self.mod._write_json(self.path, self.SAMPLE)
        raw = self.path.read_bytes()
        self.path.write_bytes(raw[: len(raw) // 2])
        sentinel = {"corrupted": True}
        self.assertIs(self.mod._read_json(self.path, sentinel), sentinel)

    def test_corrupted_gzip_body_returns_default(self):
        self.mod._write_json(self.path, self.SAMPLE)
        raw = bytearray(self.path.read_bytes())
        for i in range(12, min(len(raw), 40)):
            raw[i] ^= 0xFF  # scramble the deflate stream, keep the magic bytes
        self.path.write_bytes(bytes(raw))
        self.assertEqual(self.mod._read_json(self.path, {"d": 1}), {"d": 1})

    def test_corrupted_plain_json_returns_default(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.mod._read_json(self.path, None), None)

    def test_missing_file_returns_default(self):
        self.assertEqual(self.mod._read_json(self.path, 42), 42)

    # -- atomicity (AC-8) ------------------------------------------------------

    def test_failed_write_preserves_existing_artifact_and_cleans_temp(self):
        from unittest.mock import patch
        self.mod._write_json(self.path, self.SAMPLE)
        before = self.path.read_bytes()

        with patch.object(self.mod.gzip, "compress", side_effect=RuntimeError("simulated fault")):
            with self.assertRaises(RuntimeError):
                self.mod._write_json(self.path, {"other": 1})
        self.assertEqual(self.path.read_bytes(), before, "a failed write must not touch the artifact")
        leftovers = [p for p in self.path.parent.iterdir() if p.name != self.path.name]
        self.assertEqual(leftovers, [], "a failed write must clean up its temp file")

    def test_reader_never_observes_partial_file_during_slow_writes(self):
        """A reader polling the artifact while slow writes are in flight must only
        ever see a complete old or complete new payload — never a torn one. The
        write path is slowed by chunking + sleeping inside the temp-file write so
        the window between first byte and os.replace is wide."""
        import threading
        import time as _time
        import os as _os

        payload_a = dict(self.SAMPLE, generation="A")
        payload_b = dict(self.SAMPLE, generation="B" * 2048)  # large enough to chunk
        self.mod._write_json(self.path, payload_a)

        real_fdopen = _os.fdopen

        class _SlowHandle:
            def __init__(self, handle):
                self._handle = handle

            def write(self, data):
                for i in range(0, len(data), 64):
                    self._handle.write(data[i : i + 64])
                    _time.sleep(0.0005)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return self._handle.__exit__(*exc)

        def slow_fdopen(fd, mode="r", *args, **kwargs):
            handle = real_fdopen(fd, mode, *args, **kwargs)
            if "b" in mode and "w" in mode:
                return _SlowHandle(handle)
            return handle

        sentinel = object()
        torn: list[Any] = []
        stop = threading.Event()

        def poll():
            while not stop.is_set():
                got = self.mod._read_json(self.path, sentinel)
                if got is sentinel:
                    torn.append("unreadable")
                    return
                if got.get("generation") not in ("A", "B" * 2048):
                    torn.append(got)
                    return

        reader = threading.Thread(target=poll)
        reader.start()
        try:
            from unittest.mock import patch
            with patch.object(self.mod.os, "fdopen", slow_fdopen):
                for _ in range(5):
                    self.mod._write_json(self.path, payload_b)
                    self.mod._write_json(self.path, payload_a)
        finally:
            stop.set()
            reader.join(timeout=10)
        self.assertEqual(torn, [], "reader observed a torn/partial artifact during writes")

    # -- grep gate (AC-8): no in-place write_text remains on the writer paths --

    def test_no_in_place_write_text_in_artifact_writers(self):
        import inspect
        gi_src = inspect.getsource(self.mod._write_json)
        self.assertNotIn("write_text", gi_src)
        self.assertIn("os.replace", gi_src)
        gc_path = SCRIPTS_ROOT / "graph_cluster.py"
        spec = importlib.util.spec_from_file_location("graph_cluster_for_persistence_gate", gc_path)
        gc_mod = importlib.util.module_from_spec(spec)
        sys.modules["graph_cluster_for_persistence_gate"] = gc_mod
        spec.loader.exec_module(gc_mod)
        gc_src = inspect.getsource(gc_mod._write_json)
        self.assertNotIn("write_text", gc_src)
        self.assertIn("os.replace", gc_src)

    # -- reader-copy parity gate (delivery review): the gzip sniff is mirrored
    # in four modules; a future format change must not drift a reader silently.

    def test_all_sniffing_reader_copies_handle_gzip_magic(self):
        reader_sites = {
            "graph_indexer.py": "def _read_json",
            "graph_cluster.py": "def _read_json",
            "dashboard_lib.py": "def _read_json",
            "gen_codebase_map.py": "def _read_json",
        }
        for filename, marker in reader_sites.items():
            src = source_path(filename).read_text(encoding="utf-8")
            self.assertIn(marker, src, f"{filename}: sniffing reader missing")
            start = src.index(marker)
            body = src[start : start + 2000]
            self.assertTrue(
                "\\x1f" in body or "0x1f" in body or "_GZIP_MAGIC" in body,
                f"{filename}: _read_json no longer sniffs the gzip magic bytes "
                "(format drift across the mirrored reader copies)",
            )

    # -- cluster artifact parity ----------------------------------------------

    def test_cluster_writer_reader_share_the_format(self):
        import gzip
        gc_path = SCRIPTS_ROOT / "graph_cluster.py"
        spec = importlib.util.spec_from_file_location("graph_cluster_for_persistence", gc_path)
        gc_mod = importlib.util.module_from_spec(spec)
        sys.modules["graph_cluster_for_persistence"] = gc_mod
        spec.loader.exec_module(gc_mod)
        path = self.root / "graph" / "project-graph-clusters.json"
        payload = {"cluster_schema_version": "1", "communities": [], "community_count": 0}
        gc_mod._write_json(path, payload)
        self.assertEqual(path.read_bytes()[:2], b"\x1f\x8b")
        self.assertEqual(json.loads(gzip.decompress(path.read_bytes()).decode("utf-8")), payload)
        self.assertEqual(gc_mod._read_json(path, {}), payload)
        # Legacy plain cluster artifact still reads.
        path.write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(gc_mod._read_json(path, {}), payload)


class JavaImportWildcardStaticTests(unittest.TestCase):
    """Wave 1p9qh (1p9q9): structured Java import parsing — wildcard imports
    participate in disambiguation, static imports emit no spurious
    `external::static` edge and resolve bare member calls."""

    def setUp(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict[str, str]) -> dict:
        paths = []
        meta = {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta.keys()),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _run_call_targets(self, payload: dict, member: str = "") -> list[str]:
        return [
            e["target"] for e in payload["edges"]
            if e.get("relation") == "calls"
            and "App.run" in str(e.get("source", ""))
            and (not member or member in str(e.get("target", "")))
        ]

    _TWIN_FOO = "package com.foo;\npublic class Helper {\n    public void process() {}\n}\n"
    _TWIN_BAR = "package com.bar;\npublic class Helper {\n    public void process() {}\n}\n"

    # -- AC-1: wildcard participation in import-edge disambiguation ---------

    def test_wildcard_import_disambiguates_ambiguous_receiver(self):
        """`import com.foo.*;` prefers the com.foo twin of an ambiguous
        simple-name receiver, exactly like an explicit import would."""
        payload = self._build({
            "com/foo/Helper.java": self._TWIN_FOO,
            "com/bar/Helper.java": self._TWIN_BAR,
            "com/app/App.java": (
                "package com.app;\nimport com.foo.*;\npublic class App {\n"
                "    void run() {\n        Helper h = new Helper();\n        h.process();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload, "process")
        self.assertIn("com/foo/Helper.java::Helper.process", targets,
                      f"wildcard import must disambiguate to com.foo; got {targets}")
        self.assertNotIn("com/bar/Helper.java::Helper.process", targets,
                         "must NOT resolve to the non-imported com.bar twin")

    def test_two_wildcard_imports_both_matching_stay_external(self):
        """Unique-survivor refusal: two wildcard imports both matching the
        ambiguous receiver's twins → never guess, stay external."""
        payload = self._build({
            "com/foo/Helper.java": self._TWIN_FOO,
            "com/bar/Helper.java": self._TWIN_BAR,
            "com/app/App.java": (
                "package com.app;\nimport com.foo.*;\nimport com.bar.*;\npublic class App {\n"
                "    void run() {\n        Helper h = new Helper();\n        h.process();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload, "process")
        self.assertNotIn("com/foo/Helper.java::Helper.process", targets)
        self.assertNotIn("com/bar/Helper.java::Helper.process", targets)
        self.assertIn("external::Helper.process", targets,
                      f"two matching wildcards must refuse (stay external); got {targets}")

    def test_explicit_import_keeps_precedence_over_wildcard(self):
        """Risk guard: an explicit import shadows a wildcard import — the
        explicit com.bar twin wins even though com.foo.* also matches."""
        payload = self._build({
            "com/foo/Helper.java": self._TWIN_FOO,
            "com/bar/Helper.java": self._TWIN_BAR,
            "com/app/App.java": (
                "package com.app;\nimport com.bar.Helper;\nimport com.foo.*;\npublic class App {\n"
                "    void run() {\n        Helper h = new Helper();\n        h.process();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload, "process")
        self.assertIn("com/bar/Helper.java::Helper.process", targets,
                      f"explicit import must keep precedence over wildcard; got {targets}")
        self.assertNotIn("com/foo/Helper.java::Helper.process", targets)

    def test_own_package_twin_shadows_wildcard_import(self):
        """Java shadowing faithfulness: a same-package (same-directory) twin
        shadows an on-demand (wildcard) import — the wildcard pass counts the
        own-package twin as a match (→ ambiguous, refuse) and the same-dir
        fallback then binds the own-package twin, never the wildcard one."""
        payload = self._build({
            "com/foo/Helper.java": self._TWIN_FOO,
            "com/app/Helper.java": "package com.app;\npublic class Helper {\n    public void process() {}\n}\n",
            "com/app/App.java": (
                "package com.app;\nimport com.foo.*;\npublic class App {\n"
                "    void run() {\n        Helper h = new Helper();\n        h.process();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload, "process")
        self.assertIn("com/app/Helper.java::Helper.process", targets,
                      f"same-package twin must shadow the wildcard import; got {targets}")
        self.assertNotIn("com/foo/Helper.java::Helper.process", targets)

    def test_wildcard_import_edge_is_package_prefix_not_truncated(self):
        """The defect shape: `import com.foo.*;` used to emit the truncated
        `external::com.foo.` (trailing dot) candidate. Now it is the explicit
        package-prefix form `external::com.foo.*`."""
        payload = self._build({
            "com/app/App.java": "package com.app;\nimport com.foo.*;\npublic class App { void run() {} }\n",
        })
        import_targets = sorted(
            e["target"] for e in payload["edges"] if e.get("relation") == "imports"
        )
        self.assertEqual(import_targets, ["external::com.foo.*"])

    # -- AC-2: no spurious external::static, asserted over the whole payload -

    def test_static_import_produces_no_external_static_anywhere(self):
        payload = self._build({
            "com/foo/Bar.java": "package com.foo;\npublic class Bar {\n    public static int baz() { return 1; }\n}\n",
            "com/app/App.java": (
                "package com.app;\nimport static com.foo.Bar.baz;\nimport static com.foo.Bar.*;\n"
                "public class App {\n    int run() {\n        return baz();\n    }\n}\n"
            ),
        })
        offenders = [
            (e.get("source"), e.get("target"), e.get("relation"))
            for e in payload["edges"]
            if e.get("source") == "external::static" or e.get("target") == "external::static"
        ]
        self.assertEqual(offenders, [],
                         f"static imports must never emit external::static edges; got {offenders}")
        self.assertNotIn("external::static", {n.get("id") for n in payload["nodes"]},
                         "static imports must never materialize an external::static node")

    # -- AC-3: static-import member resolution --------------------------------

    def test_static_member_bare_call_binds_project_symbol(self):
        """`import static com.foo.Bar.baz;` + bare `baz()` binds the project
        `Bar.baz` at receiver-resolved confidence."""
        payload = self._build({
            "com/foo/Bar.java": "package com.foo;\npublic class Bar {\n    public static int baz() { return 1; }\n}\n",
            "com/app/App.java": (
                "package com.app;\nimport static com.foo.Bar.baz;\npublic class App {\n"
                "    int run() {\n        return baz();\n    }\n}\n"
            ),
        })
        edges = [
            (e["target"], e.get("confidence")) for e in payload["edges"]
            if e.get("relation") == "calls" and "App.run" in str(e.get("source", ""))
        ]
        self.assertIn(("com/foo/Bar.java::Bar.baz", "RECEIVER_RESOLVED"), edges,
                      f"static-imported bare call must bind project Bar.baz; got {edges}")

    def test_static_member_bare_call_external_stays_qualified(self):
        """When the statically-imported class is not a project symbol the bare
        call lands as QUALIFIED `external::Bar.baz` — never bare, never the
        enclosing-class misattribution `external::App.baz`."""
        payload = self._build({
            "com/app/App.java": (
                "package com.app;\nimport static com.foo.Bar.baz;\npublic class App {\n"
                "    int run() {\n        return baz();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload)
        self.assertIn("external::Bar.baz", targets,
                      f"external static member must stay qualified; got {targets}")
        self.assertNotIn("external::baz", targets, "never a bare external member")
        self.assertNotIn("external::App.baz", targets,
                         "static import must beat the enclosing-class misattribution")

    def test_static_wildcard_resolves_unresolved_bare_call(self):
        """`import static com.foo.Bar.*;` resolves an otherwise-unresolved bare
        call through the wildcard container class."""
        payload = self._build({
            "com/foo/Bar.java": "package com.foo;\npublic class Bar {\n    public static int frob() { return 1; }\n}\n",
            "com/app/App.java": (
                "package com.app;\nimport static com.foo.Bar.*;\npublic class App {\n"
                "    int run() {\n        return frob();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload)
        self.assertIn("com/foo/Bar.java::Bar.frob", targets,
                      f"static wildcard must resolve the bare call; got {targets}")

    def test_two_static_wildcards_refuse(self):
        """Unique-survivor: two static wildcard imports never guess — the bare
        call keeps its existing enclosing-class attribution."""
        payload = self._build({
            "com/foo/Bar.java": "package com.foo;\npublic class Bar {\n    public static int frob() { return 1; }\n}\n",
            "com/qux/Zed.java": "package com.qux;\npublic class Zed {\n    public static int frob() { return 2; }\n}\n",
            "com/app/App.java": (
                "package com.app;\nimport static com.foo.Bar.*;\nimport static com.qux.Zed.*;\n"
                "public class App {\n    int run() {\n        return frob();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload)
        self.assertNotIn("com/foo/Bar.java::Bar.frob", targets)
        self.assertNotIn("com/qux/Zed.java::Zed.frob", targets)
        self.assertIn("external::App.frob", targets,
                      f"two static wildcards must refuse (keep enclosing attribution); got {targets}")

    def test_same_file_definition_takes_precedence_over_static_import(self):
        """Same-file scope-first order is unchanged: a `baz` defined by the
        enclosing class wins over the static import."""
        payload = self._build({
            "com/foo/Bar.java": "package com.foo;\npublic class Bar {\n    public static int baz() { return 1; }\n}\n",
            "com/app/App.java": (
                "package com.app;\nimport static com.foo.Bar.baz;\npublic class App {\n"
                "    int baz() { return 2; }\n    int run() {\n        return baz();\n    }\n}\n"
            ),
        })
        targets = self._run_call_targets(payload)
        self.assertIn("com/app/App.java::App.baz", targets,
                      f"same-file definition must win over the static import; got {targets}")
        self.assertNotIn("com/foo/Bar.java::Bar.baz", targets)

    # -- Adversarial fix F2: own-package shadow guard keys on the DECLARED
    # -- package, never the directory (wave 1p9qh review finding).

    def test_own_package_shadow_keys_on_declared_package_not_directory(self):
        """A9 reproducer: the source declares `com.app` but lives OUTSIDE the
        package-mirroring directory; the own-package twin also lives in a
        non-mirroring directory. Java shadowing: the own-package twin shadows
        the wildcard import — the wildcard twin must never bind, and the
        declared-package tier binds the own-package twin."""
        payload = self._build({
            "src/App.java": (
                "package com.app;\nimport com.foo.*;\npublic class App {\n"
                "    void run(Helper h) {\n        h.process();\n    }\n}\n"
            ),
            "com/foo/Helper.java": self._TWIN_FOO,
            "app2/Helper.java": "package com.app;\npublic class Helper {\n    public void process() {}\n}\n",
        })
        targets = self._run_call_targets(payload, "process")
        self.assertNotIn("com/foo/Helper.java::Helper.process", targets,
                         f"wildcard twin must be shadowed by the declared-package twin; got {targets}")
        self.assertIn("app2/Helper.java::Helper.process", targets,
                      f"declared-package tier must bind the own-package twin; got {targets}")

    def test_wildcard_shadow_guard_on_extends_target_uses_declared_package(self):
        """F2-AMP reproducer: the same keying defect on an `extends` target
        amplified into wrong inherited call binds in untouched files. The
        supertype must resolve to the own-package (declared) twin, and the
        inherited-method bind must follow it — never the wildcard twin."""
        payload = self._build({
            "src/Child.java": (
                "package com.app;\nimport com.lib.*;\n"
                "public class Child extends Base {\n    public void other() {}\n}\n"
            ),
            "com/lib/Base.java": "package com.lib;\npublic class Base {\n    public void persist() {}\n}\n",
            "app2/Base.java": "package com.app;\npublic class Base {\n    public void persist() {}\n}\n",
            "src2/Caller.java": (
                "package com.app;\npublic class Caller {\n"
                "    public void run(Child c) {\n        c.persist();\n    }\n}\n"
            ),
        })
        extends = [
            (e["source"], e["target"]) for e in payload["edges"]
            if e.get("relation") == "extends" and str(e.get("source", "")).startswith("src/Child.java")
        ]
        self.assertEqual([t for _s, t in extends], ["app2/Base.java"],
                         f"extends must bind the declared-package twin, never the wildcard twin; got {extends}")
        calls = [
            (e["target"], e.get("via_supertype")) for e in payload["edges"]
            if e.get("relation") == "calls" and "Caller.run" in str(e.get("source", ""))
        ]
        self.assertIn(("app2/Base.java::Base.persist", ["app2/Base.java"]), calls,
                      f"inherited bind must flow through the Java-true parent; got {calls}")
        self.assertNotIn("com/lib/Base.java::Base.persist", [t for t, _v in calls],
                         "the wildcard twin's member must never be inherited-bound")


class JavaStaticImportInheritedShadowTests(unittest.TestCase):
    """Wave 1p9qh adversarial fix (F1): JLS 6.4.1 — members in class scope
    INCLUDING INHERITED ones shadow single-static and static-on-demand
    imports. A bare call that a static-import fact would bind, in a class
    with a supertype clause, is deferred via the reserved
    ``external::staticorinherited#…`` marker and arbitrated in the finalize
    pass: inherited definer wins; multiple definers refuse; no definer lets
    the static claim stand. The marker is unmintable from source and never
    appears in an output payload."""

    _BASE_HELPER = "package com.app;\npublic class Base {\n    public void helper() {}\n}\n"
    _BASE_PLAIN = "package com.app;\npublic class Base {\n    public void other() {}\n}\n"
    _MATHS_HELPER = "package com.util;\npublic class Maths {\n    public static void helper() {}\n}\n"

    def setUp(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict[str, str]) -> dict:
        paths = []
        meta = {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta.keys()),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _child_calls(self, payload: dict) -> list[tuple[str, list | None]]:
        return [
            (e["target"], e.get("via_supertype")) for e in payload["edges"]
            if e.get("relation") == "calls" and "Child.run" in str(e.get("source", ""))
        ]

    def _child(self, imports: str) -> str:
        return (
            f"package com.app;\n{imports}\n"
            "public class Child extends Base {\n    public void run() {\n        helper();\n    }\n}\n"
        )

    def test_inherited_definer_wins_over_explicit_static_import(self):
        """A8b reproducer: class member scope (inherited Base.helper) shadows
        the single-static-import of Maths.helper (JLS 6.4.1)."""
        payload = self._build({
            "com/app/Base.java": self._BASE_HELPER,
            "com/util/Maths.java": self._MATHS_HELPER,
            "com/app/Child.java": self._child("import static com.util.Maths.helper;"),
        })
        calls = self._child_calls(payload)
        self.assertIn(("com/app/Base.java::Base.helper", ["com/app/Base.java"]), calls,
                      f"inherited definer must win with via_supertype provenance; got {calls}")
        self.assertNotIn("com/util/Maths.java::Maths.helper", [t for t, _v in calls],
                         "the explicit static import must stay shadowed")

    def test_inherited_definer_wins_over_static_wildcard_import(self):
        """A8 reproducer: static-import-on-demand is likewise shadowed."""
        payload = self._build({
            "com/app/Base.java": self._BASE_HELPER,
            "com/util/Maths.java": self._MATHS_HELPER,
            "com/app/Child.java": self._child("import static com.util.Maths.*;"),
        })
        calls = self._child_calls(payload)
        self.assertIn(("com/app/Base.java::Base.helper", ["com/app/Base.java"]), calls,
                      f"inherited definer must win over the static wildcard; got {calls}")
        self.assertNotIn("com/util/Maths.java::Maths.helper", [t for t, _v in calls])

    def test_junit_idiom_static_wildcard_never_steals_inherited_bind(self):
        """A8-EXT direction 1: a plain `import static org.junit.Assert.*;`
        (no project twin for the container class) must not steal a call that
        an inherited member defines."""
        payload = self._build({
            "com/app/Base.java": self._BASE_HELPER,
            "com/app/Child.java": self._child("import static org.junit.Assert.*;"),
        })
        calls = self._child_calls(payload)
        self.assertIn(("com/app/Base.java::Base.helper", ["com/app/Base.java"]), calls,
                      f"inherited bind must survive the JUnit-idiom wildcard; got {calls}")
        self.assertNotIn("external::Assert.helper", [t for t, _v in calls])

    def test_static_claim_stands_when_walk_finds_no_definer_external(self):
        """A8-EXT direction 2: the supertype walk finds NO definer — the
        static claim stands, qualified external as today."""
        payload = self._build({
            "com/app/Base.java": self._BASE_PLAIN,
            "com/app/Child.java": self._child("import static org.junit.Assert.*;"),
        })
        targets = [t for t, _v in self._child_calls(payload)]
        self.assertIn("external::Assert.helper", targets,
                      f"no-definer walk must let the static claim stand (qualified); got {targets}")
        self.assertNotIn("external::helper", targets, "never a bare external member")
        self.assertNotIn("external::Child.helper", targets,
                         "the claim stands — not the enclosing-class refusal")

    def test_static_claim_stands_when_walk_finds_no_definer_project(self):
        """No-definer walk with a PROJECT container class: the deferred claim
        binds the project `Maths.helper` exactly as the direct static bind
        would have."""
        payload = self._build({
            "com/app/Base.java": self._BASE_PLAIN,
            "com/util/Maths.java": self._MATHS_HELPER,
            "com/app/Child.java": self._child("import static com.util.Maths.helper;"),
        })
        edges = [
            (e["target"], e.get("confidence")) for e in payload["edges"]
            if e.get("relation") == "calls" and "Child.run" in str(e.get("source", ""))
        ]
        self.assertIn(("com/util/Maths.java::Maths.helper", "RECEIVER_RESOLVED"), edges,
                      f"standing claim must bind the project symbol at receiver confidence; got {edges}")

    def test_no_supertype_clause_keeps_direct_static_bind(self):
        """A class with NO supertype clause has no inherited members to
        arbitrate — the extraction-time static bind is unchanged and no
        marker is ever emitted."""
        payload = self._build({
            "com/util/Maths.java": self._MATHS_HELPER,
            "com/app/App.java": (
                "package com.app;\nimport static com.util.Maths.helper;\n"
                "public class App {\n    public void run() {\n        helper();\n    }\n}\n"
            ),
        })
        targets = [
            e["target"] for e in payload["edges"]
            if e.get("relation") == "calls" and "App.run" in str(e.get("source", ""))
        ]
        self.assertIn("com/util/Maths.java::Maths.helper", targets,
                      f"no-supertype class keeps the direct static bind; got {targets}")
        self._assert_no_marker_anywhere(payload)

    def test_multi_definer_with_static_import_refuses(self):
        """Walk refuses on MULTIPLE definers — and because inherited members
        exist, the static import stays shadowed (JLS 6.4.1): the arbitration
        must never 'fall back' to the static claim on ambiguity. Refusal is
        the enclosing-class external form."""
        payload = self._build({
            "com/app/Base.java": self._BASE_HELPER,
            "com/app/IAudit.java": (
                "package com.app;\npublic interface IAudit {\n    default void helper() {}\n}\n"
            ),
            "com/util/Maths.java": self._MATHS_HELPER,
            "com/app/Child.java": (
                "package com.app;\nimport static com.util.Maths.helper;\n"
                "public class Child extends Base implements IAudit {\n"
                "    public void run() {\n        helper();\n    }\n}\n"
            ),
        })
        targets = [t for t, _v in self._child_calls(payload)]
        self.assertIn("external::Child.helper", targets,
                      f"multi-definer + static import must refuse; got {targets}")
        for wrong in (
            "com/util/Maths.java::Maths.helper",
            "com/app/Base.java::Base.helper",
            "com/app/IAudit.java::IAudit.helper",
        ):
            self.assertNotIn(wrong, targets,
                             f"never bind {wrong} on a multi-definer refusal")
        # Wave 1p9q8 (delivery-council fix round): the refusal re-emits the
        # marker's original RECEIVER_RESOLVED confidence on a dotted external
        # target — the pipeline-end honesty pass must relabel it EXTRACTED
        # (an ambiguous multi-definer refusal is not a resolved bind).
        refusal_confs = [
            e.get("confidence") for e in payload["edges"]
            if e.get("relation") == "calls" and e.get("target") == "external::Child.helper"
        ]
        self.assertEqual(
            refusal_confs, ["EXTRACTED"],
            f"multi-definer staticorinherited refusal must be honestly EXTRACTED; got {refusal_confs}")

    def _assert_no_marker_anywhere(self, payload: dict) -> None:
        prefix = self.mod._STATIC_OR_INHERITED_PREFIX
        offenders = [
            (e.get("source"), e.get("target")) for e in payload["edges"]
            if prefix in str(e.get("target", "")) or prefix in str(e.get("source", ""))
        ]
        self.assertEqual(offenders, [], f"marker leaked into payload edges: {offenders}")
        node_offenders = [n.get("id") for n in payload["nodes"] if prefix in str(n.get("id", ""))]
        self.assertEqual(node_offenders, [], f"marker leaked into payload nodes: {node_offenders}")

    def test_marker_never_appears_in_output_payload(self):
        """Every marker is arbitrated by the finalize pass — bind, refusal,
        or standing claim — so no output payload ever contains it."""
        payload = self._build({
            "com/app/Base.java": self._BASE_HELPER,
            "com/util/Maths.java": self._MATHS_HELPER,
            "com/app/Child.java": self._child("import static com.util.Maths.*;"),
        })
        self._assert_no_marker_anywhere(payload)

    def test_marker_prefix_unmintable_from_source_identifiers(self):
        """Reserved-marker invariant (red-team): no source construct in any
        language can mint the `staticorinherited#` marker — the `#` separator
        cannot appear in an identifier, and every other emitter builds calls
        targets from identifier/AST text. A Java class literally named
        `staticorinherited` yields the DOT form `external::staticorinherited.…`,
        which does not match the `#`-terminated prefix and flows through the
        normal resolution machinery untouched."""
        payload = self._build({
            # Ambiguous twins keep the dot-form target external through
            # phase 1 AND the finalize walk (non-unique receiver class).
            "com/a/staticorinherited.java": (
                "package com.a;\npublic class staticorinherited {\n    public void save() {}\n}\n"
            ),
            "com/b/staticorinherited.java": (
                "package com.b;\npublic class staticorinherited {\n    public void save() {}\n}\n"
            ),
            "com/app/Caller.java": (
                "package com.app;\npublic class Caller {\n"
                "    public void run(staticorinherited x) {\n        x.save();\n    }\n}\n"
            ),
            # C# shares the finalize pass; its emitter is identifier-derived too.
            "App/staticorinherited.cs": (
                "namespace App {\n    public class staticorinherited {\n        public void Save() {}\n    }\n}\n"
            ),
        })
        caller_targets = [
            e["target"] for e in payload["edges"]
            if e.get("relation") == "calls" and "Caller.run" in str(e.get("source", ""))
        ]
        self.assertIn("external::staticorinherited.save", caller_targets,
                      f"the dot-form pseudo-collision must pass through as a normal external; got {caller_targets}")
        self._assert_no_marker_anywhere(payload)


class NonJavaImportCandidateRegressionTests(unittest.TestCase):
    """Wave 1p9qh (1p9q9) AC-4: the Java fix is a Java-scoped structured path —
    non-Java import candidate extraction through the SHARED regex fallback is
    pinned byte-identical to the pre-change behavior (baseline captured on the
    pre-change tree, 2026-07-04). If any pinned list changes, the shared
    `_ts_relation_candidates` path drifted for a non-Java language."""

    # (node_type, candidates) per import-classified node, in walk order.
    _BASELINE = {
        "kotlin": [
            ("import", ["com.foo.Bar"]),
            ("import", []),
            ("import", ["com.foo."]),  # Kotlin wildcard truncation: out of scope here, pinned as-is
            ("import", []),
            ("import", ["com.foo.Bar", "W"]),
            ("import", []),
        ],
        "csharp": [
            ("using_directive", ["System.Text"]),
            ("using", []),
            ("using_directive", ["static", "System.Math"]),  # C# `using static`: out of scope, pinned as-is
            ("using", []),
            ("using_directive", ["W"]),
            ("using", []),
        ],
        "go": [
            ("package_clause", ["app"]),
            ("import_declaration", ["fmt"]),
            ("import", []),
            ("import_spec", ["fmt"]),
            ("import_declaration", ["strings", "alias", "net/http"]),
            ("import", []),
            ("import_spec_list", ["strings", "alias", "net/http"]),
            ("import_spec", ["strings"]),
            ("import_spec", ["net/http", "alias"]),
        ],
        "typescript": [
            ("import_statement", ["y"]),
            ("import", []),
            ("import_clause", ["x"]),
            ("named_imports", ["x"]),
            ("import_specifier", ["x"]),
            ("import_statement", ["pkg"]),
            ("import", []),
            ("import_clause", ["ns"]),
            ("namespace_import", ["ns"]),
        ],
    }
    _FIXTURES = {
        "kotlin": "import com.foo.Bar\nimport com.foo.*\nimport com.foo.Bar as W\nclass App\n",
        "csharp": "using System.Text;\nusing static System.Math;\nusing W = System.Wide;\nclass App {}\n",
        "go": 'package app\nimport "fmt"\nimport (\n  "strings"\n  alias "net/http"\n)\n',
        "typescript": "import { x } from './y';\nimport * as ns from 'pkg';\n",
    }
    _GRAMMAR_MODULES = {
        "kotlin": "tree_sitter_kotlin",
        "csharp": "tree_sitter_c_sharp",
        "go": "tree_sitter_go",
        "typescript": "tree_sitter_typescript",
    }

    def setUp(self):
        self.mod = load_graph_indexer()

    def _import_candidates(self, lang: str) -> list[tuple[str, list[str]]]:
        source_text = self._FIXTURES[lang]
        profile = self.mod._TS_LANGUAGE_PROFILES.get(lang)
        self.assertIsNotNone(profile, f"no language profile for {lang}")
        tree = self.mod._ts_parse(lang, source_text)
        self.assertIsNotNone(tree, f"tree-sitter parse unavailable for {lang}")
        source_bytes = source_text.encode("utf-8")
        mode = profile.mode
        out: list[tuple[str, list[str]]] = []

        def walk(node):
            if self.mod._ts_is_import_node(node.type, mode):
                out.append((node.type, self.mod._ts_relation_candidates(node, source_bytes, "import", mode)))
            for child in node.children:
                walk(child)

        walk(tree.root_node)
        return out

    def _assert_language_pinned(self, lang: str):
        import importlib
        try:
            importlib.import_module(self._GRAMMAR_MODULES[lang])
        except ImportError:
            self.skipTest(f"{self._GRAMMAR_MODULES[lang]} not available in test env")
        self.assertEqual(
            self._import_candidates(lang), self._BASELINE[lang],
            f"{lang}: shared import-candidate extraction drifted from the pre-1p9q9 baseline",
        )

    def test_kotlin_import_candidates_unchanged(self):
        self._assert_language_pinned("kotlin")

    def test_csharp_import_candidates_unchanged(self):
        self._assert_language_pinned("csharp")

    def test_go_import_candidates_unchanged(self):
        self._assert_language_pinned("go")

    def test_typescript_import_candidates_unchanged(self):
        self._assert_language_pinned("typescript")


class JavaCSharpInheritanceTests(unittest.TestCase):
    """Wave 1p9qh (1p9qa): `extends`/`implements` inheritance edges for Java
    and C#, inherited-method + `super.`/`base.` resolution, and the
    single-definer refusal discipline."""

    def setUp(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _require_csharp(self):
        try:
            import tree_sitter_c_sharp  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_c_sharp not available in test env")

    def _build(self, files: dict[str, str]) -> dict:
        paths = []
        meta = {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=paths,
            current_file_meta=meta,
            changed=set(meta.keys()),
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _rel_edges(self, payload: dict, *relations: str) -> list[tuple[str, str, str, str]]:
        return sorted(
            (e["source"], e["target"], e["relation"], e.get("confidence", ""))
            for e in payload["edges"]
            if e.get("relation") in relations
        )

    def _calls_to(self, payload: dict, needle: str) -> list[dict]:
        return [
            e for e in payload["edges"]
            if e.get("relation") == "calls" and needle in str(e.get("target", ""))
        ]

    # ---- AC-1: Java declaration forms -------------------------------------

    def test_java_class_extends_project_class_and_implements_external(self):
        payload = self._build({
            "com/app/AbstractRepo.java": "package com.app;\npublic abstract class AbstractRepo {\n    public void persist() {}\n}\n",
            "com/app/UserRepo.java": "package com.app;\npublic class UserRepo extends AbstractRepo implements Runnable {\n    public void run() {}\n}\n",
        })
        edges = self._rel_edges(payload, "extends", "implements")
        self.assertIn(
            ("com/app/UserRepo.java", "com/app/AbstractRepo.java", "extends", "RECEIVER_RESOLVED"),
            edges, f"project-resolved superclass must bind; got {edges}")
        self.assertIn(
            ("com/app/UserRepo.java", "external::Runnable", "implements", "EXTRACTED"),
            edges, f"unresolvable interface must stay external, never dropped; got {edges}")

    def test_java_generic_supertype_strips_to_raw_name(self):
        payload = self._build({
            "com/app/Base.java": "package com.app;\npublic class Base<T> {\n    public void persist() {}\n}\n",
            "com/app/Child.java": "package com.app;\npublic class Child extends Base<String> {\n    public void other() {}\n}\n",
        })
        edges = self._rel_edges(payload, "extends")
        self.assertEqual(
            [("com/app/Child.java", "com/app/Base.java", "extends", "RECEIVER_RESOLVED")],
            edges, f"`extends Base<String>` must strip to `Base` and bind; got {edges}")

    def test_java_interface_extends_interfaces(self):
        payload = self._build({
            "com/app/Alpha.java": "package com.app;\npublic interface Alpha {\n    void alpha();\n}\n",
            "com/app/Sub.java": "package com.app;\npublic interface Sub extends Alpha, Comparable {\n    void subMethod();\n}\n",
        })
        edges = self._rel_edges(payload, "extends")
        self.assertIn(("com/app/Sub.java", "com/app/Alpha.java", "extends", "RECEIVER_RESOLVED"), edges)
        self.assertIn(("com/app/Sub.java", "external::Comparable", "extends", "EXTRACTED"), edges)
        self.assertEqual(self._rel_edges(payload, "implements"), [],
                         "interface extends-clause must emit extends, never implements")

    def test_java_enum_and_record_implement_interfaces(self):
        payload = self._build({
            "com/app/Marker.java": "package com.app;\npublic interface Marker {\n    void mark();\n}\n",
            "com/app/Color.java": "package com.app;\npublic enum Color implements Marker {\n    RED;\n    public void mark() {}\n}\n",
            "com/app/Point.java": "package com.app;\npublic record Point(int x) implements Marker {\n    public void mark() {}\n}\n",
        })
        edges = self._rel_edges(payload, "implements")
        self.assertIn(("com/app/Color.java", "com/app/Marker.java", "implements", "RECEIVER_RESOLVED"), edges)
        self.assertIn(("com/app/Point.java", "com/app/Marker.java", "implements", "RECEIVER_RESOLVED"), edges)

    def test_java_ambiguous_supertype_stays_external(self):
        payload = self._build({
            "com/foo/Base.java": "package com.foo;\npublic class Base {\n    public void persist() {}\n}\n",
            "com/bar/Base.java": "package com.bar;\npublic class Base {\n    public void persist() {}\n}\n",
            "com/app/Child.java": "package com.app;\npublic class Child extends Base {\n    public void other() {}\n}\n",
        })
        edges = self._rel_edges(payload, "extends")
        self.assertEqual(
            [("com/app/Child.java", "external::Base", "extends", "EXTRACTED")],
            edges, f"two twin candidates must refuse (stay external); got {edges}")

    def test_java_import_disambiguates_supertype(self):
        payload = self._build({
            "com/foo/Base.java": "package com.foo;\npublic class Base {\n    public void persist() {}\n}\n",
            "com/bar/Base.java": "package com.bar;\npublic class Base {\n    public void persist() {}\n}\n",
            "com/app/Child.java": "package com.app;\nimport com.foo.Base;\npublic class Child extends Base {\n    public void other() {}\n}\n",
        })
        edges = self._rel_edges(payload, "extends")
        self.assertEqual(
            [("com/app/Child.java", "com/foo/Base.java", "extends", "RECEIVER_RESOLVED")],
            edges, f"explicit import must disambiguate the supertype twin; got {edges}")

    def test_java_scoped_supertype_emits_qualified_external(self):
        payload = self._build({
            "com/app/Child.java": "package com.app;\npublic class Child extends com.ext.Base {\n    public void other() {}\n}\n",
        })
        edges = self._rel_edges(payload, "extends")
        self.assertEqual(
            [("com/app/Child.java", "external::com.ext.Base", "extends", "EXTRACTED")],
            edges, f"scoped supertype must stay qualified as declared; got {edges}")

    def test_java_supertype_never_binds_non_class_twin(self):
        """Kind gate: a unique same-named FUNCTION can never become a supertype."""
        payload = self._build({
            "util.py": "def Base():\n    return 1\n",
            "com/app/Child.java": "package com.app;\npublic class Child extends Base {\n    public void other() {}\n}\n",
        })
        edges = self._rel_edges(payload, "extends")
        self.assertEqual(
            [("com/app/Child.java", "external::Base", "extends", "EXTRACTED")],
            edges, f"a function twin must be refused as a supertype; got {edges}")

    # ---- AC-2: C# base_list ------------------------------------------------

    def test_csharp_base_list_kind_based_relations(self):
        self._require_csharp()
        payload = self._build({
            "cs/BaseWorker.cs": "namespace App {\n  public class BaseWorker {\n    public void Persist() {}\n  }\n}\n",
            "cs/IWorker.cs": "namespace App {\n  public interface IWorker { void Work(); }\n}\n",
            "cs/RealWorker.cs": "namespace App {\n  public class RealWorker : BaseWorker, IWorker {\n    public void Work() {}\n  }\n}\n",
        })
        edges = self._rel_edges(payload, "extends", "implements")
        self.assertIn(("cs/RealWorker.cs::App.RealWorker", "cs/BaseWorker.cs::App.BaseWorker", "extends", "RECEIVER_RESOLVED"), edges)
        self.assertIn(("cs/RealWorker.cs::App.RealWorker", "cs/IWorker.cs::App.IWorker", "implements", "RECEIVER_RESOLVED"), edges)

    def test_csharp_first_base_project_interface_flips_to_implements(self):
        """The positional first-base-is-extends convention yields to the TRUE
        kind when the base resolves to a project interface."""
        self._require_csharp()
        payload = self._build({
            "cs/IWorker.cs": "namespace App {\n  public interface IWorker { void Work(); }\n}\n",
            "cs/RealWorker.cs": "namespace App {\n  public class RealWorker : IWorker {\n    public void Work() {}\n  }\n}\n",
        })
        edges = self._rel_edges(payload, "extends", "implements")
        self.assertEqual(
            [("cs/RealWorker.cs::App.RealWorker", "cs/IWorker.cs::App.IWorker", "implements", "RECEIVER_RESOLVED")],
            edges, f"project-resolved interface in first position must be implements; got {edges}")

    def test_csharp_unresolved_bases_first_extends_rest_implements(self):
        """C# convention case: at most one base class, listed first — so for
        UNRESOLVED bases the first is labeled extends and the rest implements."""
        self._require_csharp()
        payload = self._build({
            "cs/Worker.cs": "namespace App {\n  public class Worker : ExternalBase, IExternalThing {\n    public void Work() {}\n  }\n}\n",
        })
        edges = self._rel_edges(payload, "extends", "implements")
        self.assertEqual([
            ("cs/Worker.cs::App.Worker", "external::ExternalBase", "extends", "EXTRACTED"),
            ("cs/Worker.cs::App.Worker", "external::IExternalThing", "implements", "EXTRACTED"),
        ], edges, f"unresolved bases: first=extends, rest=implements; got {edges}")

    def test_csharp_interface_and_struct_declarers(self):
        self._require_csharp()
        payload = self._build({
            "cs/Decls.cs": (
                "namespace App {\n"
                "  public interface ISub : IExternalA, IExternalB { void SubWork(); }\n"
                "  public struct SVec : IExternalMarker {\n    public void VecWork() {}\n  }\n"
                "}\n"
            ),
        })
        edges = self._rel_edges(payload, "extends", "implements")
        self.assertIn(("cs/Decls.cs::App.ISub", "external::IExternalA", "extends", "EXTRACTED"), edges)
        self.assertIn(("cs/Decls.cs::App.ISub", "external::IExternalB", "extends", "EXTRACTED"), edges)
        self.assertIn(("cs/Decls.cs::App.SVec", "external::IExternalMarker", "implements", "EXTRACTED"), edges)

    def test_csharp_qualified_base_and_enum_underlying_type(self):
        self._require_csharp()
        payload = self._build({
            "cs/Decls.cs": (
                "namespace App {\n"
                "  public class Worker : Legacy.Models.BaseThing {\n    public void Work() {}\n  }\n"
                "  public enum Level : byte { Low }\n"
                "}\n"
            ),
        })
        edges = self._rel_edges(payload, "extends", "implements")
        self.assertEqual(
            [("cs/Decls.cs::App.Worker", "external::Legacy.Models.BaseThing", "extends", "EXTRACTED")],
            edges,
            f"qualified base stays dotted; enum underlying type is never inheritance; got {edges}")

    # ---- AC-3: inherited-method + super/base resolution --------------------

    def test_java_inherited_method_binds_single_definer_with_provenance(self):
        payload = self._build({
            "com/app/AbstractRepo.java": "package com.app;\npublic abstract class AbstractRepo {\n    public void persist() {}\n}\n",
            "com/app/UserRepo.java": "package com.app;\npublic class UserRepo extends AbstractRepo {\n    public void other() {}\n}\n",
            "com/app/Service.java": "package com.app;\npublic class Service {\n    void process() {\n        UserRepo repo = new UserRepo();\n        repo.persist();\n    }\n}\n",
        })
        binds = self._calls_to(payload, "AbstractRepo.java::AbstractRepo.persist")
        binds = [e for e in binds if "Service.process" in e["source"]]
        self.assertEqual(len(binds), 1, f"inherited method must bind to the single definer; got {self._calls_to(payload, 'persist')}")
        edge = binds[0]
        self.assertEqual(edge.get("confidence"), "RECEIVER_RESOLVED")
        self.assertEqual(
            edge.get("via_supertype"), ["com/app/AbstractRepo.java"],
            "every inherited bind must carry the supertype-hop provenance (council finding)")

    def test_java_inherited_method_multi_definer_refuses(self):
        payload = self._build({
            "com/app/BaseA.java": "package com.app;\npublic class BaseA {\n    public void persist() {}\n}\n",
            "com/app/FaceB.java": "package com.app;\npublic interface FaceB {\n    default void persist() {}\n}\n",
            "com/app/Child.java": "package com.app;\npublic class Child extends BaseA implements FaceB {\n    public void other() {}\n}\n",
            "com/app/Service.java": "package com.app;\npublic class Service {\n    void process() {\n        Child c = new Child();\n        c.persist();\n    }\n}\n",
        })
        targets = [e["target"] for e in self._calls_to(payload, "persist") if "Service.process" in e["source"]]
        self.assertEqual(
            targets, ["external::Child.persist"],
            f"two definers in the walk must refuse (never guess an override winner); got {targets}")

    def test_java_super_call_binds_via_single_extends_target(self):
        payload = self._build({
            "com/app/AbstractRepo.java": "package com.app;\npublic abstract class AbstractRepo {\n    public void persist() {}\n}\n",
            "com/app/UserRepo.java": "package com.app;\npublic class UserRepo extends AbstractRepo {\n    public void persist() { super.persist(); }\n}\n",
        })
        binds = [
            e for e in self._calls_to(payload, "AbstractRepo.java::AbstractRepo.persist")
            if "UserRepo.persist" in e["source"]
        ]
        self.assertEqual(len(binds), 1, f"super.persist() must bind the extends target's method; got {self._calls_to(payload, 'persist')}")
        self.assertEqual(binds[0].get("via_supertype"), ["com/app/AbstractRepo.java"])
        self.assertEqual(binds[0].get("confidence"), "RECEIVER_RESOLVED")

    def test_java_super_call_without_project_parent_stays_external_marker(self):
        payload = self._build({
            "com/app/UserRepo.java": "package com.app;\npublic class UserRepo extends ExternalBase {\n    public void persist() { super.persist(); }\n}\n",
        })
        edges = [e for e in self._calls_to(payload, "persist") if "UserRepo.persist" in e["source"]]
        targets = [e["target"] for e in edges]
        self.assertEqual(
            targets, ["external::super.UserRepo.persist"],
            f"an unbound super call must keep the explicit super marker (refusal, not a guess); got {targets}")
        # Wave 1p9q8 (delivery-council fix round): the marker is emitted at
        # extraction with RECEIVER_RESOLVED, but a super call to a library
        # superclass never binds a project node — the pipeline-end honesty
        # pass (`_downgrade_unresolved_typed_calls`) must relabel it EXTRACTED,
        # never leave the pre-existing RECEIVER_RESOLVED over-claim standing.
        self.assertEqual(
            edges[0].get("confidence"), "EXTRACTED",
            f"unresolved super marker must be honestly EXTRACTED, not RECEIVER_RESOLVED; got {edges[0]}")

    def test_csharp_base_call_binds_via_extends_target(self):
        self._require_csharp()
        payload = self._build({
            "cs/BaseWorker.cs": "namespace App {\n  public class BaseWorker {\n    public void Persist() {}\n  }\n}\n",
            "cs/RealWorker.cs": "namespace App {\n  public class RealWorker : BaseWorker {\n    public void Work() { base.Persist(); }\n  }\n}\n",
        })
        binds = [
            e for e in self._calls_to(payload, "BaseWorker.cs::App.BaseWorker.Persist")
            if "RealWorker.Work" in e["source"]
        ]
        self.assertEqual(len(binds), 1, f"base.Persist() must bind; got {self._calls_to(payload, 'Persist')}")
        self.assertEqual(binds[0].get("via_supertype"), ["cs/BaseWorker.cs::App.BaseWorker"])

    def test_inherited_walk_depth_cap(self):
        """The bounded walk binds at exactly the cap and refuses beyond it."""
        depth_cap = self.mod._INHERITANCE_WALK_MAX_DEPTH
        deep = depth_cap + 1

        def chain_files(levels: int) -> dict[str, str]:
            files = {
                f"com/app/C{levels + 1}.java": (
                    f"package com.app;\npublic class C{levels + 1} {{\n    public void persist() {{}}\n}}\n"
                ),
                "com/app/Service.java": (
                    "package com.app;\npublic class Service {\n"
                    "    void process() {\n        C1 c = new C1();\n        c.persist();\n    }\n}\n"
                ),
            }
            for i in range(1, levels + 1):
                files[f"com/app/C{i}.java"] = (
                    f"package com.app;\npublic class C{i} extends C{i + 1} {{\n    public void other{i}() {{}}\n}}\n"
                )
            return files

        # chain_files(levels) puts the definer at `levels` supertype hops from
        # the receiver C1 (C1 extends C2 ... C{levels} extends C{levels+1},
        # persist defined on C{levels+1}).
        payload = self._build(chain_files(depth_cap))  # definer at exactly the cap
        bound = [e for e in self._calls_to(payload, "persist") if "Service.process" in e["source"]]
        self.assertEqual(len(bound), 1)
        self.assertTrue(bound[0]["target"].startswith(f"com/app/C{depth_cap + 1}.java"),
                        f"definer at the cap must bind; got {bound[0]['target']}")
        self.assertEqual(len(bound[0].get("via_supertype") or []), depth_cap)

        self.setUp()  # fresh temp repo for the over-cap variant
        payload = self._build(chain_files(deep))  # definer one past the cap
        targets = [e["target"] for e in self._calls_to(payload, "persist") if "Service.process" in e["source"]]
        self.assertEqual(targets, ["external::C1.persist"],
                         f"definer beyond the depth cap must refuse; got {targets}")

    def test_inherited_walk_never_through_external_supertype(self):
        """A project class whose only supertype is external:: gets NO walk —
        even when some unrelated project class defines a same-named method."""
        payload = self._build({
            "com/app/Child.java": "package com.app;\npublic class Child extends ExternalBase {\n    public void other() {}\n}\n",
            "com/app/Unrelated.java": "package com.app;\npublic class Unrelated {\n    public void persist() {}\n}\n",
            "com/app/Service.java": "package com.app;\npublic class Service {\n    void process() {\n        Child c = new Child();\n        c.persist();\n    }\n}\n",
        })
        targets = [e["target"] for e in self._calls_to(payload, "persist") if "Service.process" in e["source"]]
        self.assertEqual(
            targets, ["external::Child.persist"],
            f"the walk must never pass through an external supertype; got {targets}")

    # ---- AC-5: payload consistency + consumer ingestion ---------------------

    def test_payload_counts_consistent_with_inheritance_edges(self):
        payload = self._build({
            "com/app/AbstractRepo.java": "package com.app;\npublic abstract class AbstractRepo {\n    public void persist() {}\n}\n",
            "com/app/UserRepo.java": "package com.app;\npublic class UserRepo extends AbstractRepo implements Runnable {\n    public void run() { super.persist(); }\n}\n",
        })
        self.assertEqual(payload["counts"]["nodes"], len(payload["nodes"]))
        self.assertEqual(payload["counts"]["edges"], len(payload["edges"]))
        relations = {e["relation"] for e in payload["edges"]}
        self.assertIn("extends", relations)
        self.assertIn("implements", relations)


class JavaFieldReceiverResolutionTests(unittest.TestCase):
    """Wave 1p9qh (1p9qb): single-segment `field_access` receivers.

    `this.repo.save()` (and `Enclosing.STATIC_FIELD.m()`) resolve the field
    through a field-declaration-ONLY lookup — identical target + confidence to
    the bare form. Deeper chains and non-`this` objects keep refusing, and a
    local/parameter shadow never diverts `this.<field>` (Java semantics:
    `this.f` always denotes the field).
    """

    _SVC_BODY = (
        "package com.app;\n"
        "public class OrderService {\n"
        "    private OrderRepo repo;\n"
        "    private static OrderRepo SHARED;\n"
        "    public void run() {\n"
        "        %s\n"
        "    }\n"
        "}\n"
    )
    _REPO = "package com.app;\npublic class OrderRepo {\n    public void save() {}\n}\n"

    def setUp(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict[str, str]) -> dict:
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _save_edges(self, payload: dict) -> list[dict]:
        return [
            e for e in payload["edges"]
            if e.get("relation") == "calls"
            and "OrderService.run" in str(e.get("source", ""))
            and "save" in str(e.get("target", ""))
        ]

    def _resolve_receiver(self, java_source: str, invocation_text: str):
        """Direct `_resolve_java_receiver_type` probe for the invocation whose
        source text starts with ``invocation_text``."""
        tree = self.mod._ts_parse("java", java_source)
        sb = java_source.encode("utf-8")
        found = []

        def walk(n):
            if getattr(n, "type", "") == "method_invocation":
                text = sb[n.start_byte:n.end_byte].decode("utf-8", errors="replace")
                if text.startswith(invocation_text):
                    found.append(n)
            for c in (getattr(n, "children", []) or []):
                walk(c)

        walk(tree.root_node)
        self.assertTrue(found, f"no method_invocation starting with {invocation_text!r}")
        return self.mod._resolve_java_receiver_type(found[0], sb)

    # -- AC-1: this.<field> binds identically to the bare form ---------------

    def test_this_field_receiver_binds_identically_to_bare_form(self):
        this_form = self._build({
            "com/app/OrderRepo.java": self._REPO,
            "com/app/OrderService.java": self._SVC_BODY % "this.repo.save();",
        })
        this_edges = self._save_edges(this_form)
        self.assertEqual(
            [e["target"] for e in this_edges],
            ["com/app/OrderRepo.java::OrderRepo.save"],
            f"this.repo.save() must bind the field's declared type; got "
            f"{[(e.get('source'), e.get('target')) for e in this_edges]}",
        )
        self.setUp()  # fresh temp repo for the bare-form twin fixture
        bare_form = self._build({
            "com/app/OrderRepo.java": self._REPO,
            "com/app/OrderService.java": self._SVC_BODY % "repo.save();",
        })
        bare_edges = self._save_edges(bare_form)
        self.assertEqual(
            [e["target"] for e in bare_edges],
            ["com/app/OrderRepo.java::OrderRepo.save"],
        )
        # Identical confidence — the field's declared type carries the same
        # explicit-declaration guarantee as the bare scope walk.
        self.assertEqual(
            [e["confidence"] for e in this_edges],
            [e["confidence"] for e in bare_edges],
            "this.<field> must carry the same confidence as the bare form",
        )

    def test_static_field_via_enclosing_class_name_binds(self):
        payload = self._build({
            "com/app/OrderRepo.java": self._REPO,
            "com/app/OrderService.java": self._SVC_BODY % "OrderService.SHARED.save();",
        })
        targets = [e["target"] for e in self._save_edges(payload)]
        self.assertEqual(
            targets, ["com/app/OrderRepo.java::OrderRepo.save"],
            f"Enclosing.STATIC_FIELD.m() must bind the field's declared type; got {targets}",
        )

    def test_deeper_chain_still_refuses(self):
        src = self._SVC_BODY % "this.repo.inner.save();"
        self.assertIsNone(
            self._resolve_receiver(src, "this.repo.inner.save"),
            "a two-segment field path must stay uncertain (documented give-up)",
        )

    def test_non_this_object_field_path_still_refuses(self):
        src = self._SVC_BODY % "other.repo.save();"
        self.assertIsNone(
            self._resolve_receiver(src, "other.repo.save"),
            "a non-this/non-enclosing-class field path must stay uncertain",
        )

    # -- Adversarial: shadowing (the Risks-table case) ------------------------

    def test_local_shadow_never_diverts_this_field(self):
        """A local `String repo` shadows the field for the BARE form only:
        `this.repo` explicitly bypasses the shadow (Java semantics), so the
        two forms resolve to DIFFERENT types here — and should."""
        src = self._SVC_BODY % 'String repo = "shadow";\n        this.repo.save();\n        repo.save();'
        self.assertEqual(
            self._resolve_receiver(src, "this.repo.save"), "OrderRepo",
            "this.repo must consult FIELD declarations only, bypassing the local shadow",
        )
        self.assertEqual(
            self._resolve_receiver(src, "repo.save"), "String",
            "the bare form must still see the local shadow (scope-walk order unchanged)",
        )

    def test_parameter_shadow_never_diverts_this_field(self):
        src = (
            "package com.app;\n"
            "public class OrderService {\n"
            "    private OrderRepo repo;\n"
            "    public void run(String repo) {\n"
            "        this.repo.save();\n"
            "    }\n"
            "}\n"
        )
        self.assertEqual(
            self._resolve_receiver(src, "this.repo.save"), "OrderRepo",
            "a parameter shadow must not divert this.<field>",
        )

    def test_undeclared_this_field_refuses(self):
        """`this.ghost` with no such field declaration (e.g. inherited field)
        stays uncertain — never guessed."""
        src = self._SVC_BODY % "this.ghost.save();"
        self.assertIsNone(self._resolve_receiver(src, "this.ghost.save"))


class JavaAnnotationTypeKindTests(unittest.TestCase):
    """Wave 1p9qh (1p9qb): `@interface` classifies as kind "class" (it is a
    TYPE declaration), reviving the previously-dead basename-merge path; no
    other language's kind classification moves."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _build(self, files: dict[str, str]) -> dict:
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def test_annotation_type_declaration_classifies_as_class(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        payload = self._build({
            "com/app/Anno.java": "package com.app;\npublic @interface Cacheable { String value(); }\n",
        })
        anno = [n for n in payload["nodes"] if n["id"] == "com/app/Anno.java::Cacheable"]
        self.assertTrue(anno, f"annotation type node missing; got {[n['id'] for n in payload['nodes']]}")
        self.assertEqual(anno[0]["kind"], "class",
                         "@interface must classify as a type (kind 'class'), not 'function'")

    def test_annotation_basename_match_merges_via_revived_path(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")
        payload = self._build({
            "Cacheable.java": "package com.app;\npublic @interface Cacheable { String value(); }\n",
        })
        node_ids = {n["id"] for n in payload["nodes"]}
        self.assertIn("Cacheable.java", node_ids)
        self.assertNotIn("Cacheable.java::Cacheable", node_ids,
                         "basename-matching @interface must merge into the file node")
        merged = next(n for n in payload["nodes"] if n["id"] == "Cacheable.java")
        self.assertEqual(merged["label"], "Cacheable")
        self.assertEqual(merged["kind"], "class")
        self.assertTrue(merged.get("collapsed_pair"))

    def test_kind_classification_regression_pins_other_languages(self):
        """The annotation fix is an EXACT node-type match; every neighboring
        classification is pinned so no other language's kind moves."""
        kind = self.mod._ts_kind_for_definition
        # Java: the annotation fix itself + its method-shaped body members.
        self.assertEqual(kind("annotation_type_declaration", None, "code"), "class")
        self.assertEqual(kind("annotation_type_element_declaration", None, "code"), "function",
                         "@interface members (`String value();`) are method-shaped and stay 'function'")
        # Java/C#/Kotlin type declarations (normalize to 'class', unchanged).
        self.assertEqual(kind("class_declaration", None, "code"), "class")
        self.assertEqual(kind("interface_declaration", None, "code"), "class")
        self.assertEqual(kind("enum_declaration", None, "code"), "class")
        self.assertEqual(kind("record_declaration", None, "code"), "class")
        self.assertEqual(kind("method_declaration", None, "code"), "function")
        self.assertEqual(kind("package_declaration", None, "code"), "module")
        # Rust / Go / TS / JS pins.
        self.assertEqual(kind("struct_item", None, "code"), "class")
        self.assertEqual(kind("trait_item", None, "code"), "class")
        self.assertEqual(kind("function_declaration", None, "code"), "function")
        self.assertEqual(kind("type_alias_declaration", None, "code"), "type")
        self.assertEqual(kind("property_signature", None, "code"), "property")
        self.assertEqual(kind("lexical_declaration", None, "code"), "variable")
        # Non-code modes untouched.
        self.assertEqual(kind("create_table_statement", None, "sql"), "class")
        self.assertEqual(kind("workflow_block", None, "config"), "function")
        self.assertEqual(kind("element_node", None, "markup"), "class")


class JavaPackageDeclarationKeyingTests(unittest.TestCase):
    """Wave 1p9qh (1p9qb): the Java/Kotlin same-package disambiguation tier
    keys on the parsed `package` declaration (directory fallback for
    declaration-less files); Go keeps directory keying. Both flip directions
    are deliberate correctness changes."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _require_java(self):
        try:
            import tree_sitter_java  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_java not available in test env")

    def _build(self, files: dict[str, str]) -> dict:
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _go_targets(self, payload: dict) -> list[str]:
        return [
            e["target"] for e in payload["edges"]
            if e.get("relation") == "calls"
            and "Foo.run" in str(e.get("source", ""))
            and "go" in str(e.get("target", ""))
        ]

    # -- AC-3 flip 1: same declared package across directories now binds -----

    def test_split_directory_same_declared_package_disambiguates(self):
        self._require_java()
        payload = self._build({
            "a/Foo.java": "package com.x;\npublic class Foo { Bar b; void run() { b.go(); } }\n",
            "b/Bar.java": "package com.x;\npublic class Bar { public void go() {} }\n",
            "c/Bar.java": "package com.y;\npublic class Bar { public void go() {} }\n",
        })
        targets = self._go_targets(payload)
        self.assertEqual(
            targets, ["b/Bar.java::Bar.go"],
            f"the same-DECLARED-package twin must bind even across directories; got {targets}",
        )

    # -- AC-3 flip 2: same directory, different declared packages now refuse --

    def test_same_directory_different_declared_packages_refuse(self):
        self._require_java()
        payload = self._build({
            "d/Foo.java": "package com.a;\npublic class Foo { Bar b; void run() { b.go(); } }\n",
            "d/Bar.java": "package com.b;\npublic class Bar { public void go() {} }\n",
            "e/Bar.java": "package com.c;\npublic class Bar { public void go() {} }\n",
        })
        targets = self._go_targets(payload)
        self.assertEqual(
            targets, ["external::Bar.go"],
            f"a co-located but DIFFERENT-package twin must refuse; got {targets}",
        )

    # -- Declaration-less fallback preserves pre-1p9qb behavior ---------------

    def test_declaration_less_files_fall_back_to_directory_keying(self):
        self._require_java()
        payload = self._build({
            "d/Foo.java": "public class Foo { Bar b; void run() { b.go(); } }\n",
            "d/Bar.java": "public class Bar { public void go() {} }\n",
            "e/Bar.java": "public class Bar { public void go() {} }\n",
        })
        targets = self._go_targets(payload)
        self.assertEqual(
            targets, ["d/Bar.java::Bar.go"],
            f"package-less files keep directory locality (default package); got {targets}",
        )

    # -- Kotlin parity: the rekeyed tier is Java/KOTLIN (red-team F3) ----------

    def test_kotlin_split_directory_same_declared_package_disambiguates(self):
        """`_KOTLIN_PKG_DECL_RE` shipped with zero `.kt` unit fixtures; this
        mirrors the Java AC-3 positive flip in Kotlin syntax so the Kotlin half
        of the package-keyed tier is pinned in the suite, not only empirically
        (adversarial C6 probe)."""
        try:
            import tree_sitter_kotlin  # noqa: F401
        except ImportError:
            self.skipTest("tree_sitter_kotlin not available in test env")
        payload = self._build({
            "a/Foo.kt": "package com.x\nclass Foo {\n    val b: Bar = Bar()\n    fun run() { b.go() }\n}\n",
            "b/Bar.kt": "package com.x\nclass Bar {\n    fun go() {}\n}\n",
            "c/Bar.kt": "package com.y\nclass Bar {\n    fun go() {}\n}\n",
        })
        targets = self._go_targets(payload)
        self.assertEqual(
            targets, ["b/Bar.kt::Bar.go"],
            f"the same-DECLARED-package Kotlin twin must bind even across directories; got {targets}",
        )

    # -- Unit-level adversarial pins on the pure resolver ---------------------

    def _resolve(self, src: str, bare: str, *, simple: dict, pkg_map: dict):
        resolved, _ = self.mod._resolve_external_call_target(
            src, bare, "EXTRACTED",
            simple_name_index=simple,
            qualified_index={},
            imports_by_file={},
            cs_file_ns={},
            wildcard_imports_by_file=None,
            java_pkg_by_file=pkg_map,
            node_map={nid: {"kind": "function"} for ids in simple.values() for nid in ids},
        )
        return resolved

    def test_unit_go_keying_ignores_declared_package_map(self):
        """Go stays on directory keying even when a (nonsensical) package map
        entry exists for its files — a Go package IS its directory."""
        simple = {"helper": ["p/a.go::helper", "q/a.go::helper"]}
        resolved = self._resolve(
            "p/main.go::main", "helper",
            simple=simple,
            pkg_map={"p/a.go": "junkpkg", "q/a.go": "junkpkg", "p/main.go": "junkpkg"},
        )
        self.assertEqual(resolved, "p/a.go::helper",
                         "Go same-dir keying must be unaffected by the Java package map")

    def test_unit_declared_and_undeclared_keys_never_cross_match(self):
        """A declared package can never equal a directory-fallback key (the
        pkg:/dir: prefixes keep the key spaces disjoint): a caller declaring
        `package d` does NOT match a declaration-less candidate in directory
        `d/`."""
        simple = {"go": ["d/Bar.java::Bar.go", "e/Bar.java::Bar.go"]}
        resolved = self._resolve(
            "d/Foo.java::Foo.run", "go",
            simple=simple,
            pkg_map={"d/Foo.java": "d"},  # candidates have NO declaration
        )
        self.assertIsNone(resolved,
                          "declared-package key must never match a directory-fallback key")


class SuperMarkerCallsInvariantTests(unittest.TestCase):
    """Wave 1p9qh red-team F4: the `external::super.` prefix is NOT globally
    unmintable — Rust `use super::…` imports mint `external::super.*` ids too.
    The actual marker-safety contract: the finalize inheritance pass filters to
    `calls`-relation edges, and every language's CALLS extraction independently
    refuses `super` receivers, so in a mixed-language payload the ONLY
    `external::super.`-prefixed `calls` targets are the Java/C# markers
    (Rust's `super.*` ids ride the `imports` relation, which is allowed)."""

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_java_csharp_markers_appear_on_calls_edges(self):
        import importlib.util
        for grammar in ("tree_sitter_java", "tree_sitter_c_sharp",
                        "tree_sitter_kotlin", "tree_sitter_rust"):
            if importlib.util.find_spec(grammar) is None:
                self.skipTest(f"{grammar} not available in test env")
        files = {
            # Rust: `use super::…` mints external::super.* ids — imports relation, allowed.
            "rustmod/b.rs": "use super::util::Reader;\npub fn caller() {}\n",
            # Java: external supertype keeps the marker unresolved so it persists in the payload.
            "j/Child.java": "public class Child extends LibraryBase {\n    void run() { super.persist(); }\n}\n",
            # C#: same marker via `base.` with an external base.
            "cs/Child2.cs": "public class Child2 : LibBase {\n    public void Run() { base.Validate(); }\n}\n",
            # Kotlin: the call path refuses `super` receivers — no marker, no super.-target.
            "k/KChild.kt": "package k\nclass KChild {\n    fun run() { super.toString() }\n}\n",
        }
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": content}
        payload = self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )
        super_calls = sorted({
            str(e.get("target")) for e in payload["edges"]
            if e.get("relation") == "calls"
            and str(e.get("target", "")).startswith("external::super.")
        })
        self.assertEqual(
            super_calls,
            ["external::super.Child.persist", "external::super.Child2.Validate"],
            f"only the Java/C# reserved markers may ride `calls`; got {super_calls}",
        )
        super_imports = [
            str(e.get("target")) for e in payload["edges"]
            if e.get("relation") == "imports"
            and str(e.get("target", "")).startswith("external::super.")
        ]
        self.assertTrue(
            super_imports,
            "the Rust `use super::…` import must mint an external::super.* id "
            "(the collision the reserved-word argument denied — it rides `imports`)",
        )


class _EmbeddedSqlTestBase(unittest.TestCase):
    """Shared harness for wave 1p9qi / 1p9qf embedded-SQL capture + bind tests."""

    SCHEMA = (
        "CREATE TABLE users (id INT PRIMARY KEY, name TEXT);\n"
        "CREATE TABLE audit_log (id INT, age INT);\n"
        "CREATE TABLE analytics.events (id INT);\n"
    )

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _require(self, *langs: str):
        for lang in langs:
            if getattr(self.mod, "_ts_get_parser", lambda *_: None)(lang) is None:
                self.skipTest(f"tree-sitter {lang} grammar unavailable")

    def _build(self, files: dict[str, str]):
        paths, meta = [], {}
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            meta[rel.replace("\\", "/")] = {"hash": f"h-{rel}"}
        return self.mod.update_graph_index(
            root=self.root, index_dir=self.root / ".wavefoundry" / "index",
            layer="project", files=paths, current_file_meta=meta,
            changed=set(meta.keys()), removed=set(),
            walker_version="1", chunker_version="1", verbose=False,
        )

    def _literal_sql_edges(self, payload) -> list[tuple[str, str, str]]:
        """Exact (source, target, relation) set of reads/writes @ LITERAL_DERIVED."""
        return sorted(
            (str(e["source"]), str(e["target"]), str(e["relation"]))
            for e in payload.get("edges", [])
            if e.get("confidence") == "LITERAL_DERIVED"
            and e.get("relation") in ("reads", "writes")
        )

    def _sql_stats(self, payload) -> dict:
        return (payload.get("merge_stats") or {}).get("sql_capture") or {}


class EmbeddedSqlJavaCaptureTests(_EmbeddedSqlTestBase):
    """AC-1: Java sinks — MyBatis annotations, native @Query, JDBC prepare*,
    JdbcTemplate methods — capture and bind method → table at LITERAL_DERIVED."""

    def test_mybatis_select_annotation_binds_exact_edge_set(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/UserMapper.java": (
                "public interface UserMapper {\n"
                "  @Select(\"SELECT * FROM users WHERE id = #{id}\")\n"
                "  Object findUser(int id);\n"
                "  @Delete(\"DELETE FROM audit_log WHERE age > #{age}\")\n"
                "  int prune(int age);\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/UserMapper.java::UserMapper.findUser", "db/schema.sql::users", "reads"),
            ("src/UserMapper.java::UserMapper.prune", "db/schema.sql::audit_log", "writes"),
        ])

    def test_native_query_binds_and_jpql_captures_nothing(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/EventRepo.java": (
                "public interface EventRepo {\n"
                "  @Query(value = \"SELECT * FROM analytics.events\", nativeQuery = true)\n"
                "  java.util.List<Object> events();\n"
                "  @Query(\"SELECT u FROM User u\")\n"
                "  java.util.List<Object> jpql();\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/EventRepo.java::EventRepo.events", "db/schema.sql::analytics.events", "reads"),
        ])

    def test_prepare_statement_and_jdbc_template_bind(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn, JdbcTemplate jdbc) {\n"
                "    conn.prepareStatement(\"SELECT * FROM users WHERE id = ?\");\n"
                "    jdbc.update(\"DELETE FROM audit_log WHERE age > ?\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/Dao.java::Dao.run", "db/schema.sql::audit_log", "writes"),
            ("src/Dao.java::Dao.run", "db/schema.sql::users", "reads"),
        ])

    def test_adjacent_literal_concatenation_binds(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"SELECT * \" + \"FROM users \" + \"WHERE id = ?\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/Dao.java::Dao.run", "db/schema.sql::users", "reads"),
        ])

    def test_generic_template_method_requires_positive_receiver_origin(self):
        # `update`/`query` are generic names: no capture without a receiver
        # that RESOLVES to JdbcTemplate/NamedParameterJdbcTemplate.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(Object jdbc) {\n"
                "    jdbc.update(\"DELETE FROM audit_log WHERE age > ?\");\n"
                "    getTemplate().update(\"DELETE FROM audit_log WHERE age > ?\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])


class EmbeddedSqlCSharpCaptureTests(_EmbeddedSqlTestBase):
    """AC-2: C# sinks — SqlCommand/CommandText, Dapper, EF raw — capture and bind."""

    def test_sqlcommand_commandtext_dapper_and_ef_bind_exact_edge_set(self):
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Repo.cs": (
                "public class Repo {\n"
                "  public void Run(IDbConnection conn, AppDbContext db) {\n"
                "    var cmd = new SqlCommand(\"SELECT * FROM users\");\n"
                "    cmd.CommandText = \"UPDATE users SET name = 'x'\";\n"
                "    var rows = conn.Query<object>(\"SELECT * FROM audit_log\");\n"
                "    db.Db.ExecuteSqlRaw(\"DELETE FROM analytics.events\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("cs/Repo.cs::Repo.Run", "db/schema.sql::analytics.events", "writes"),
            ("cs/Repo.cs::Repo.Run", "db/schema.sql::audit_log", "reads"),
            ("cs/Repo.cs::Repo.Run", "db/schema.sql::users", "reads"),
            ("cs/Repo.cs::Repo.Run", "db/schema.sql::users", "writes"),
        ])

    def test_interpolated_string_at_sink_is_dynamic_refusal(self):
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Repo.cs": (
                "public class Repo {\n"
                "  public void Run(AppDbContext db, string t) {\n"
                "    db.Db.ExecuteSqlRaw($\"DELETE FROM {t}\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])
        self.assertEqual(self._sql_stats(payload).get("dynamic_refused"), 1)


class EmbeddedSqlMyBatisXmlTests(_EmbeddedSqlTestBase):
    """AC-3: MyBatis mapper XML statements bind with the mapper
    namespace/interface as source."""

    def test_mapper_statement_binds_with_interface_source(self):
        self._require("java", "xml", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "com/example/OrderMapper.java": (
                "public interface OrderMapper {\n"
                "  java.util.List<Object> findAll();\n"
                "}\n"
            ),
            "mappers/OrderMapper.xml": (
                "<?xml version=\"1.0\"?>\n"
                "<mapper namespace=\"com.example.OrderMapper\">\n"
                "  <select id=\"findAll\">SELECT * FROM users</select>\n"
                "</mapper>\n"
            ),
        })
        edges = self._literal_sql_edges(payload)
        self.assertEqual(len(edges), 1, edges)
        source, target, relation = edges[0]
        # The unique project interface (basename-collapsed to the file node)
        # is the bind source — namespace → interface resolution.
        self.assertEqual(source, "com/example/OrderMapper.java")
        self.assertEqual(target, "db/schema.sql::users")
        self.assertEqual(relation, "reads")

    def test_dynamic_statement_tags_and_substitution_refused_and_counted(self):
        self._require("xml", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "mappers/OrderMapper.xml": (
                "<?xml version=\"1.0\"?>\n"
                "<mapper namespace=\"com.example.OrderMapper\">\n"
                "  <select id=\"dyn1\">SELECT * FROM users <where><if test=\"x\">id = #{x}</if></where></select>\n"
                "  <update id=\"dyn2\">UPDATE users SET n = ${col}</update>\n"
                "</mapper>\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])
        self.assertEqual(self._sql_stats(payload).get("dynamic_refused"), 2)

    def test_non_mapper_xml_captures_nothing(self):
        self._require("xml", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "conf/beans.xml": (
                "<beans>\n"
                "  <select id=\"notMyBatis\">SELECT * FROM users</select>\n"
                "</beans>\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])


class EmbeddedSqlFaithfulnessTests(_EmbeddedSqlTestBase):
    """AC-4: adversarial negatives — impostor sinks, non-SQL strings, strings
    outside sinks, dynamic refusal, ambiguity drop, namespaced externals."""

    def test_java_impostor_prepare_statement_refuses(self):
        # A PROJECT type defining prepareStatement is never a JDBC sink.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Impostor.java": (
                "class QueryRunner {\n"
                "  Object prepareStatement(String s) { return null; }\n"
                "}\n"
                "class Caller {\n"
                "  void go() {\n"
                "    QueryRunner qr = new QueryRunner();\n"
                "    qr.prepareStatement(\"SELECT * FROM users\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])

    def test_csharp_impostor_dapper_receiver_refuses(self):
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Impostor.cs": (
                "public class MyRepo {\n"
                "  public object Query(string s) { return null; }\n"
                "}\n"
                "public class Caller {\n"
                "  public void Go() {\n"
                "    MyRepo r = new MyRepo();\n"
                "    r.Query(\"SELECT * FROM users\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])

    def test_sql_looking_strings_outside_sinks_never_capture(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/NotASink.java": (
                "public class NotASink {\n"
                "  static final String Q = \"SELECT * FROM users\";\n"
                "  void go(Object log) {\n"
                "    log.info(\"SELECT * FROM users\");\n"
                "    helper(\"DELETE FROM audit_log\");\n"
                "  }\n"
                "  void helper(String s) {}\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])

    def test_non_sql_string_at_sink_drops_silently(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"users-all-cache-key\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])
        # Silent drop: not SQL, so not a dynamic refusal either.
        self.assertEqual(self._sql_stats(payload).get("dynamic_refused", 0), 0)

    def test_dynamic_sql_refused_and_counted(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn, String tbl) {\n"
                "    conn.prepareStatement(sqlFor(tbl));\n"
                "    conn.prepareStatement(\"SELECT * FROM \" + tbl);\n"
                "  }\n"
                "  String sqlFor(String t) { return t; }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])
        self.assertEqual(self._sql_stats(payload).get("dynamic_refused"), 2)

    def test_ambiguous_table_name_drops_edge(self):
        # Two same-named tables (dev + prod DDL) → the reference binds NEITHER
        # and does NOT go external — unique-match-or-drop.
        self._require("java", "sql")
        payload = self._build({
            "db/dev.sql": "CREATE TABLE users (id INT);\n",
            "db/prod.sql": "CREATE TABLE users (id INT);\n",
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"SELECT * FROM users\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [])
        self.assertEqual(self._sql_stats(payload).get("ambiguous_dropped"), 1)

    def test_schema_qualified_match_beats_bare_leaf(self):
        # `analytics.events` matches the schema-qualified node exactly even
        # when a bare `events` table also exists.
        self._require("java", "sql")
        payload = self._build({
            "db/a.sql": "CREATE TABLE analytics.events (id INT);\n",
            "db/b.sql": "CREATE TABLE events (id INT);\n",
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"SELECT * FROM analytics.events\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/Dao.java::Dao.run", "db/a.sql::analytics.events", "reads"),
        ])

    def test_backtick_quoted_ddl_binds_bare_reference(self):
        # Census finding (Apache Fineract): MySQL dump DDL declares
        # `` `m_loan` `` (backticks preserved by the names-as-written unit
        # contract) while embedded Java SQL references bare `m_loan` — the
        # bind match normalizes identifier quotes on both sides.
        self._require("java", "sql")
        payload = self._build({
            "db/dump.sql": (
                "CREATE TABLE `m_loan` (\n"
                "  `id` BIGINT NOT NULL AUTO_INCREMENT,\n"
                "  PRIMARY KEY (`id`)\n"
                ") ENGINE=InnoDB;\n"
            ),
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"SELECT * FROM m_loan WHERE id = ?\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/Dao.java::Dao.run", "db/dump.sql::`m_loan`", "reads"),
        ])

    def test_unmatched_table_mints_namespaced_external_only(self):
        self._require("java", "sql")
        payload = self._build({
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"SELECT * FROM missing_tbl\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/Dao.java::Dao.run", "external::sql::missing_tbl", "reads"),
        ])
        bare_external = [
            e for e in payload["edges"]
            if str(e.get("target")) == "external::missing_tbl"
        ]
        self.assertEqual(bare_external, [], "unmatched tables must use the sql:: namespace")


class ExternalSqlNamespaceInvariantTests(_EmbeddedSqlTestBase):
    """Wave 1p9qi (1p9qf) freshness finding: `external::sql::` is not globally
    unmintable, so the safety contract is RELATION-SCOPED (mirrors the
    `super.`/`staticorinherited#` reserved-marker treatment): only the finalize
    bind passes mint `external::sql::` targets, only on reads/writes/maps_to
    (1p9qg extends the contract to the ORM mapping pass) at LITERAL_DERIVED,
    and only into the OUTPUT edge map — never into fragments.
    A Rust `use sql::…` import mints the DOTTED `external::sql.…` form on
    `imports` (disjoint by form AND relation)."""

    def test_rust_use_sql_does_not_collide_with_namespace(self):
        self._require("java", "rust", "sql")
        payload = self._build({
            "rustmod/lib.rs": "use sql::users;\npub fn caller() {}\n",
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"SELECT * FROM users\");\n"
                "  }\n"
                "}\n"
            ),
        })
        rust_imports = [
            str(e.get("target")) for e in payload["edges"]
            if str(e.get("source", "")).startswith("rustmod/") and e.get("relation") == "imports"
        ]
        self.assertIn("external::sql.users", rust_imports,
                      "Rust `use sql::users` must mint the DOTTED import form")
        # The relation-scoped invariant: every `external::sql::`-prefixed
        # target in the payload rides reads/writes/maps_to at LITERAL_DERIVED
        # — nothing else may carry the namespace.
        for e in payload["edges"]:
            if str(e.get("target", "")).startswith("external::sql::"):
                self.assertIn(e.get("relation"), ("reads", "writes", "maps_to"), e)
                self.assertEqual(e.get("confidence"), "LITERAL_DERIVED", e)
        # And the bind pass never binds THROUGH a source-minted lookalike:
        # `users` has no sql_kind node here, so the capture goes external
        # under the namespace instead of touching the Rust import target.
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/Dao.java::Dao.run", "external::sql::users", "reads"),
        ])

    def test_bind_edges_are_finalize_only_never_in_fragments(self):
        self._require("java", "sql")
        self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Dao.java": (
                "public class Dao {\n"
                "  void run(java.sql.Connection conn) {\n"
                "    conn.prepareStatement(\"SELECT * FROM users\");\n"
                "    conn.prepareStatement(\"SELECT * FROM missing_tbl\");\n"
                "  }\n"
                "}\n"
            ),
        })
        state, store = open_graph_state(
            self.mod, self.root / ".wavefoundry" / "index")
        try:
            merge_state = store.read_merge_state() or {}
            files = merge_state.get("files") or {}
            self.assertIn("src/Dao.java", files)
            entry = files["src/Dao.java"]
            # The capture candidates ride the fragment…
            cands = entry.get("sql_capture_candidates") or []
            self.assertEqual(len(cands), 2, cands)
            # …but the minted edges do NOT: no fragment edge (any file) may
            # carry an external::sql:: target or a LITERAL_DERIVED reads/writes.
            for rel, fentry in files.items():
                for edge in fentry.get("edges", []) or []:
                    self.assertFalse(
                        str(edge.get("target", "")).startswith("external::sql::"),
                        f"fragment edge in {rel} carries a bind-pass target: {edge}",
                    )
                    if edge.get("relation") in ("reads", "writes", "maps_to"):
                        self.assertNotEqual(edge.get("confidence"), "LITERAL_DERIVED", edge)
        finally:
            state.close()


class EmbeddedSqlConsumerParityTests(_EmbeddedSqlTestBase):
    """AC-5: bound edges carry LITERAL_DERIVED and are down-weighted in
    impact/path exactly like the existing literal-derived edge family."""

    def _load_graph_query(self):
        path = SCRIPTS_ROOT / "graph_query.py"
        spec = importlib.util.spec_from_file_location("graph_query_parity_test", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["graph_query_parity_test"] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_literal_derived_weight_and_path_cost_parity(self):
        gq = self._load_graph_query()
        sql_edge = {"source": "a.java::A.m", "target": "db/s.sql::users",
                    "relation": "reads", "confidence": "LITERAL_DERIVED"}
        sql_write = {"source": "a.java::A.m", "target": "db/s.sql::users",
                     "relation": "writes", "confidence": "LITERAL_DERIVED"}
        config_edge = {"source": "a.java::A.m", "target": "app.yml::k",
                       "relation": "reads_config", "confidence": "LITERAL_DERIVED"}
        # Blast-radius weight: identical to the existing literal family
        # (down-weighted, never full).
        self.assertEqual(
            gq._edge_confidence_weight(sql_edge),
            gq._edge_confidence_weight(config_edge),
        )
        self.assertEqual(gq._edge_confidence_weight(sql_edge), gq._EXTRACTED_EDGE_WEIGHT)
        self.assertEqual(gq._edge_confidence_weight(sql_write), gq._EXTRACTED_EDGE_WEIGHT)
        # Path cost: structural tier — a literal-derived table hop must never
        # out-compete a call chain.
        self.assertEqual(gq._path_edge_cost(sql_edge), gq._PATH_COST_STRUCTURAL)
        self.assertEqual(gq._path_edge_cost(sql_write), gq._PATH_COST_STRUCTURAL)


class AnnotationArgumentSeamTests(_EmbeddedSqlTestBase):
    """The shared annotation/attribute-argument seam (built by 1p9qf,
    extended by 1p9qg): structured {name, args, pairs} records with AST-node
    values on both languages."""

    def _first_node_of_type(self, root, node_type: str):
        stack = [root]
        while stack:
            node = stack.pop(0)
            if str(getattr(node, "type", "") or "") == node_type:
                return node
            stack.extend(getattr(node, "named_children", []) or [])
        return None

    def test_java_annotation_records_shape(self):
        self._require("java")
        source = (
            "public interface R {\n"
            "  @Query(value = \"SELECT 1\", nativeQuery = true)\n"
            "  @Deprecated\n"
            "  Object q();\n"
            "}\n"
        )
        tree = self.mod._ts_parse("java", source)
        method = self._first_node_of_type(tree.root_node, "method_declaration")
        records = self.mod._ts_java_annotation_records(method, source.encode("utf-8"))
        by_name = {r["name"]: r for r in records}
        self.assertIn("Query", by_name)
        self.assertIn("Deprecated", by_name)
        query = by_name["Query"]
        self.assertEqual(sorted(query["pairs"]), ["nativeQuery", "value"])
        sb = source.encode("utf-8")
        self.assertEqual(
            self.mod._java_literal_string_expr(query["pairs"]["value"], sb), "SELECT 1")
        self.assertEqual(
            self.mod._ts_node_text(query["pairs"]["nativeQuery"], sb).strip(), "true")
        self.assertEqual(by_name["Deprecated"]["args"], [])
        self.assertEqual(by_name["Deprecated"]["pairs"], {})

    def test_csharp_attribute_records_shape(self):
        self._require("csharp")
        source = (
            "[Table(\"users\")]\n"
            "public class E {\n"
            "  [Column(Order = 2, Name = \"col\")]\n"
            "  public void M() {}\n"
            "}\n"
        )
        tree = self.mod._ts_parse("csharp", source)
        sb = source.encode("utf-8")
        cls = self._first_node_of_type(tree.root_node, "class_declaration")
        cls_records = self.mod._ts_csharp_attribute_records(cls, sb)
        self.assertEqual(len(cls_records), 1)
        self.assertEqual(cls_records[0]["name"], "Table")
        self.assertEqual(
            self.mod._csharp_literal_string_expr(cls_records[0]["args"][0], sb), "users")
        method = self._first_node_of_type(tree.root_node, "method_declaration")
        m_records = self.mod._ts_csharp_attribute_records(method, sb)
        self.assertEqual(len(m_records), 1)
        column = m_records[0]
        self.assertEqual(column["name"], "Column")
        self.assertEqual(sorted(column["pairs"]), ["Name", "Order"])
        self.assertEqual(
            self.mod._csharp_literal_string_expr(column["pairs"]["Name"], sb), "col")


class _OrmEntityMappingTestBase(_EmbeddedSqlTestBase):
    """Shared harness for wave 1p9qi / 1p9qg ORM entity→table mapping tests."""

    def _maps_to_edges(self, payload) -> list[tuple[str, str, str]]:
        """Exact (source, target, confidence) set of `maps_to` edges."""
        return sorted(
            (str(e["source"]), str(e["target"]), str(e.get("confidence")))
            for e in payload.get("edges", [])
            if e.get("relation") == "maps_to"
        )

    def _orm_stats(self, payload) -> dict:
        return (payload.get("merge_stats") or {}).get("entity_mapping") or {}


class OrmEntityMappingJavaTests(_OrmEntityMappingTestBase):
    """AC-1: JPA — `@Entity` + `@Table(name = "…")` (and schema-qualified /
    `@Entity(name = "…")` forms) bind class → table on `maps_to` at
    LITERAL_DERIVED; a bare `@Entity` binds NOTHING and increments the
    convention counter (declared names only — standing wave decision)."""

    def test_table_name_binds_collapsed_and_nested_exact_edge_set(self):
        # The file-dominant entity (User.java defining class User) collapses
        # into the module node — the mapping must ride the collapsed id; a
        # nested (non-dominant) entity keeps its class node id.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/User.java": (
                "@Entity\n"
                "@Table(name = \"users\")\n"
                "public class User { private long id; }\n"
            ),
            "src/Models.java": (
                "public class Models {}\n"
                "@Entity\n"
                "@Table(name = \"events\", schema = \"analytics\")\n"
                "class EventRecord { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("src/Models.java::EventRecord", "db/schema.sql::analytics.events", "LITERAL_DERIVED"),
            ("src/User.java", "db/schema.sql::users", "LITERAL_DERIVED"),
        ])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("bound"), 2, stats)
        self.assertEqual(stats.get("convention_refused"), 0, stats)
        self.assertEqual(stats.get("dynamic_refused"), 0, stats)

    def test_entity_name_element_binds_without_table_annotation(self):
        # @Entity(name = "…") is the JPA-spec EXPLICIT entity name (the table
        # name defaults to it verbatim) — a declared string, not a derived
        # convention, so it binds when @Table declares no name.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/AuditEntry.java": (
                "@Entity(name = \"audit_log\")\n"
                "public class AuditEntry { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("src/AuditEntry.java", "db/schema.sql::audit_log", "LITERAL_DERIVED"),
        ])

    def test_bare_entity_refuses_convention_temptation(self):
        # Class `User` + existing table `users`: the snake_case/pluralize
        # guess the standing decision forbids. NO edge; counted refusal.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/User.java": "@Entity\npublic class User { }\n",
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("convention_refused"), 1, stats)
        self.assertEqual(stats.get("bound"), 0, stats)

    def test_constant_reference_table_name_refuses_dynamic(self):
        # Only string literals bind: @Table(name = TABLE_NAME) refuses as a
        # counted dynamic case — never resolved, never guessed (AC-3).
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/User.java": (
                "@Entity\n"
                "@Table(name = User.TABLE_NAME)\n"
                "public class User { static final String TABLE_NAME = \"users\"; }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("dynamic_refused"), 1, stats)
        self.assertEqual(stats.get("bound"), 0, stats)

    def test_table_without_entity_never_fires(self):
        # A bare @Table without @Entity is some other framework's annotation
        # — the @Entity presence is the Java origin gate. No edge, no counter.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/NotAnEntity.java": (
                "@Table(name = \"users\")\n"
                "public class NotAnEntity { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        self.assertEqual(self._orm_stats(payload), {})

    def test_jpql_query_untouched_alongside_mapping(self):
        # The mapping layer must not disturb the 1p9qf JPQL exclusion: a JPQL
        # @Query on the entity's repository captures nothing while the
        # entity's declared mapping still binds.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/User.java": (
                "@Entity\n"
                "@Table(name = \"users\")\n"
                "public class User { }\n"
            ),
            "src/UserRepo.java": (
                "public interface UserRepo {\n"
                "  @Query(\"SELECT u FROM User u WHERE u.id = :id\")\n"
                "  Object byId(long id);\n"
                "}\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("src/User.java", "db/schema.sql::users", "LITERAL_DERIVED"),
        ])
        jpql_edges = [
            e for e in payload["edges"]
            if str(e.get("source", "")).startswith("src/UserRepo.java")
            and e.get("relation") in ("reads", "writes", "maps_to")
        ]
        self.assertEqual(jpql_edges, [], "JPQL must stay unbound (1p9qg is table-level only)")


class OrmEntityMappingCSharpTests(_OrmEntityMappingTestBase):
    """AC-2: EF — `[Table("…")]` (with optional Schema) and origin-checked
    fluent `ToTable("…")` bind analogously; an impostor `ToTable` on a
    non-EF receiver refuses."""

    def test_table_attribute_binds_exact_edge_set(self):
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Person.cs": (
                "[Table(\"users\")]\n"
                "public class Person { public long Id { get; set; } }\n"
            ),
            "cs/Models.cs": (
                "public class Models { }\n"
                "[Table(\"events\", Schema = \"analytics\")]\n"
                "public class EventRecord { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("cs/Models.cs::EventRecord", "db/schema.sql::analytics.events", "LITERAL_DERIVED"),
            ("cs/Person.cs", "db/schema.sql::users", "LITERAL_DERIVED"),
        ])

    def test_totable_entity_chain_and_builder_param_bind(self):
        # Both EF fluent shapes: the `.Entity<T>()` receiver chain and the
        # `IEntityTypeConfiguration<T>.Configure(EntityTypeBuilder<T>)` param
        # form — the entity type resolves to the unique project class.
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Widget.cs": "public class Widget { }\n",
            "cs/Gadget.cs": "public class Gadget { }\n",
            "cs/Config.cs": (
                "public class AppDbContext {\n"
                "  protected void OnModelCreating(ModelBuilder modelBuilder) {\n"
                "    modelBuilder.Entity<Widget>().ToTable(\"audit_log\");\n"
                "  }\n"
                "}\n"
                "public class GadgetConfig {\n"
                "  public void Configure(EntityTypeBuilder<Gadget> builder) {\n"
                "    builder.ToTable(\"events\", \"analytics\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("cs/Gadget.cs", "db/schema.sql::analytics.events", "LITERAL_DERIVED"),
            ("cs/Widget.cs", "db/schema.sql::audit_log", "LITERAL_DERIVED"),
        ])

    def test_impostor_totable_on_non_ef_receiver_refuses(self):
        # Neither an `.Entity<T>()` chain nor an EntityTypeBuilder<T>
        # parameter: the origin is not established, so the sink never fires
        # (no edge, no counter — it is not a sink at all).
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Report.cs": "public class Report { public void ToTable(string n) { } }\n",
            "cs/Impostor.cs": (
                "public class Impostor {\n"
                "  public void Run(Report report) { report.ToTable(\"users\"); }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        self.assertEqual(self._orm_stats(payload), {})

    def test_totable_variable_name_is_dynamic_refusal(self):
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Gadget.cs": "public class Gadget { }\n",
            "cs/Config.cs": (
                "public class GadgetConfig {\n"
                "  public void Configure(EntityTypeBuilder<Gadget> builder, string name) {\n"
                "    builder.ToTable(name);\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("dynamic_refused"), 1, stats)

    def test_nameof_table_attribute_is_dynamic_refusal(self):
        # nameof(User) is compile-time-constant to the compiler but a
        # COMPUTED name to this capture: only string literals bind (AC-3).
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/Person.cs": (
                "[Table(nameof(Person))]\n"
                "public class Person { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("dynamic_refused"), 1, stats)


class OrmEntityMappingRefusalTests(_OrmEntityMappingTestBase):
    """AC-3: unique-match-or-drop — ambiguous table names drop; unmatched
    names mint namespaced `external::sql::` targets only; ambiguous entity
    types (ToTable) drop."""

    def test_ambiguous_table_match_drops(self):
        # Two `users` tables (dev + prod DDL): binding either would be a
        # guess. The edge drops and the drop is counted.
        self._require("java", "sql")
        payload = self._build({
            "db/dev.sql": "CREATE TABLE users (id INT);\n",
            "db/prod.sql": "CREATE TABLE users (id INT, created_at TEXT);\n",
            "src/User.java": (
                "@Entity\n"
                "@Table(name = \"users\")\n"
                "public class User { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("ambiguous_dropped"), 1, stats)
        self.assertEqual(stats.get("bound"), 0, stats)

    def test_schema_qualified_declaration_beats_bare_twin(self):
        # A schema-qualified declaration resolves to the exact qualified
        # object even when a bare same-leaf twin exists.
        self._require("java", "sql")
        payload = self._build({
            "db/a.sql": "CREATE TABLE analytics.events (id INT);\n",
            "db/b.sql": "CREATE TABLE events (id INT);\n",
            "src/EventRecord.java": (
                "@Entity\n"
                "@Table(name = \"events\", schema = \"analytics\")\n"
                "public class EventRecord { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("src/EventRecord.java", "db/a.sql::analytics.events", "LITERAL_DERIVED"),
        ])

    def test_unmatched_name_mints_namespaced_external_only(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/Ghost.java": (
                "@Entity\n"
                "@Table(name = \"missing_tbl\")\n"
                "public class Ghost { }\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("src/Ghost.java", "external::sql::missing_tbl", "LITERAL_DERIVED"),
        ])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("external"), 1, stats)
        bare_external = [
            e for e in payload["edges"]
            if str(e.get("target")) == "external::missing_tbl"
        ]
        self.assertEqual(bare_external, [], "unmatched mappings must use the sql:: namespace")

    def test_ambiguous_entity_type_drops_totable_candidate(self):
        # Two project classes named Widget: resolving `.Entity<Widget>()`
        # to either would be a guess — the candidate drops, counted.
        self._require("csharp", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "cs/a/Widget.cs": "public class Widget { }\n",
            "cs/b/Widget.cs": "public class Widget { }\n",
            "cs/Config.cs": (
                "public class AppDbContext {\n"
                "  protected void OnModelCreating(ModelBuilder modelBuilder) {\n"
                "    modelBuilder.Entity<Widget>().ToTable(\"users\");\n"
                "  }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [])
        stats = self._orm_stats(payload)
        self.assertEqual(stats.get("entity_unresolved"), 1, stats)


class OrmEntityMappingImpactTests(_OrmEntityMappingTestBase):
    """AC-4: `code_impact` on a table reaches its mapped entities (hop 1 via
    `maps_to` — the data-layer default-traversal exception) and their
    existing callers (hop 2 via `calls`); explicit `relations` opts out; the
    edge weights/costs match the literal-derived family exactly."""

    def _load_graph_query(self):
        path = SCRIPTS_ROOT / "graph_query.py"
        spec = importlib.util.spec_from_file_location("graph_query_orm_impact_test", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["graph_query_orm_impact_test"] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_impact_on_table_reaches_entity_and_its_callers(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY);\n",
            "src/Entities.java": (
                "public class Entities {}\n"
                "@Entity\n"
                "@Table(name = \"users\")\n"
                "class User { }\n"
            ),
            "src/UserService.java": (
                "public class UserService {\n"
                "  void save() { User u = new User(); }\n"
                "}\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("src/Entities.java::User", "db/schema.sql::users", "LITERAL_DERIVED"),
        ])
        gq = self._load_graph_query()
        idx = gq.GraphQueryIndex(payload)
        impact = idx.graph_impact("users")
        self.assertTrue(impact["resolved"])
        affected_ids = {str(a.get("node_id") if isinstance(a, dict) else a) for a in impact["affected"]}
        self.assertIn("src/Entities.java::User", affected_ids,
                      "the mapped entity must join the table's blast radius")
        self.assertIn("src/UserService.java::UserService.save", affected_ids,
                      "the entity's existing callers must join transitively")
        # Explicit relations opt OUT of the data-layer exception.
        impact_calls = idx.graph_impact("users", relations=("calls",))
        calls_ids = {str(a.get("node_id") if isinstance(a, dict) else a) for a in impact_calls["affected"]}
        self.assertEqual(
            calls_ids & {"src/Entities.java::User", "src/UserService.java::UserService.save"},
            set(),
        )

    def test_maps_to_weight_cost_and_consumer_registration_parity(self):
        gq = self._load_graph_query()
        map_edge = {"source": "a.java::User", "target": "db/s.sql::users",
                    "relation": "maps_to", "confidence": "LITERAL_DERIVED"}
        config_edge = {"source": "a.java::A.m", "target": "app.yml::k",
                       "relation": "reads_config", "confidence": "LITERAL_DERIVED"}
        # Blast-radius weight: down-weighted exactly like the literal family.
        self.assertEqual(
            gq._edge_confidence_weight(map_edge),
            gq._edge_confidence_weight(config_edge),
        )
        self.assertEqual(gq._edge_confidence_weight(map_edge), gq._EXTRACTED_EDGE_WEIGHT)
        # Path cost: structural tier — a mapping hop never out-competes calls.
        self.assertEqual(gq._path_edge_cost(map_edge), gq._PATH_COST_STRUCTURAL)
        # The data-layer relation set carries the mapping relation (the
        # impact exception + report fan counting both key off it).
        self.assertIn("maps_to", gq._SQL_DATA_LAYER_RELATIONS)

    def test_report_fan_in_counts_mapping_edges(self):
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY);\n",
            "src/User.java": (
                "@Entity\n"
                "@Table(name = \"users\")\n"
                "public class User { }\n"
            ),
        })
        gq = self._load_graph_query()
        idx = gq.GraphQueryIndex(payload)
        report = idx.report()
        fan_in = {row["node_id"]: row for row in report["fan_in"]}
        self.assertIn("db/schema.sql::users", fan_in,
                      "entity mappings count toward the table's fan_in")
        self.assertEqual(fan_in["db/schema.sql::users"]["sql_kind"], "table")


class OrmEntityMappingSeamAndFragmentTests(_OrmEntityMappingTestBase):
    """AC-5 support: the mapping rides the SHARED annotation/attribute seam
    (both 1p9qf sink captures and 1p9qg mappings green on one build) and its
    edges are finalize-only (never in fragments — the `external::sql::`
    invariant contract extended to `maps_to`)."""

    def test_shared_seam_serves_both_changes_on_one_build(self):
        # One build where the SAME annotation machinery feeds 1p9qf (native
        # @Query SQL capture) and 1p9qg (@Table mapping) — both bind.
        self._require("java", "sql")
        payload = self._build({
            "db/schema.sql": self.SCHEMA,
            "src/User.java": (
                "@Entity\n"
                "@Table(name = \"users\")\n"
                "public class User { }\n"
            ),
            "src/UserRepo.java": (
                "public interface UserRepo {\n"
                "  @Query(value = \"SELECT * FROM audit_log\", nativeQuery = true)\n"
                "  java.util.List<Object> audits();\n"
                "}\n"
            ),
        })
        self.assertEqual(self._maps_to_edges(payload), [
            ("src/User.java", "db/schema.sql::users", "LITERAL_DERIVED"),
        ])
        self.assertEqual(self._literal_sql_edges(payload), [
            ("src/UserRepo.java::UserRepo.audits", "db/schema.sql::audit_log", "reads"),
        ])

    def test_mapping_edges_are_finalize_only_never_in_fragments(self):
        self._require("java", "sql")
        self._build({
            "db/schema.sql": self.SCHEMA,
            "src/User.java": (
                "@Entity\n"
                "@Table(name = \"users\")\n"
                "public class User { }\n"
            ),
            "src/Ghost.java": (
                "@Entity\n"
                "@Table(name = \"missing_tbl\")\n"
                "public class Ghost { }\n"
            ),
        })
        state, store = open_graph_state(
            self.mod, self.root / ".wavefoundry" / "index")
        try:
            merge_state = store.read_merge_state() or {}
            files = merge_state.get("files") or {}
            self.assertIn("src/User.java", files)
            # The mapping candidates ride the fragment…
            cands = files["src/User.java"].get("orm_entity_candidates") or []
            self.assertEqual(len(cands), 1, cands)
            # …but the minted edges do NOT: no fragment edge (any file) may
            # carry a maps_to relation or an external::sql:: target.
            for rel, fentry in files.items():
                for edge in fentry.get("edges", []) or []:
                    self.assertNotEqual(edge.get("relation"), "maps_to",
                                        f"fragment edge in {rel} carries a bind-pass relation: {edge}")
                    self.assertFalse(
                        str(edge.get("target", "")).startswith("external::sql::"),
                        f"fragment edge in {rel} carries a bind-pass target: {edge}",
                    )
        finally:
            state.close()


class MemoryGraphExtractionTests(unittest.TestCase):
    """Wave 1ro44 / 1p8gy AC-4 + AC-11: typed `memory` nodes with
    `memory_targets` edges ride the per-file delta path; unresolvable-target
    records survive the zero-edge doc prune; wave/change refs never become
    edges (those docs are scan-excluded)."""

    RECORD = (
        "# Fragile tools module\n\n"
        "Owner: Engineering\nStatus: active\nLast verified: 2026-07-13\n\n"
        "Memory ID: `mem-fragile-tools`\nKind: `fragile_file`\nConfidence: 0.8\n"
        "Created: 2026-07-13\nUpdated: 2026-07-13\n\n"
        "## Summary\n\nEdits to tools.py regress silently.\n\n"
        "## Evidence\n\n- `1abcd-bug tool-regression` — the regression wave\n\n"
        "## Targets\n\n- `src/tools.py`\n- `symbol:process`\n"
    )

    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        _make_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _update(self, rel_meta: dict[str, str], changed: set[str]):
        files = [self.root / rel for rel in rel_meta]
        return self.mod.update_graph_index(
            root=self.root,
            index_dir=self.root / ".wavefoundry" / "index",
            layer="project",
            files=files,
            current_file_meta={rel: {"hash": h} for rel, h in rel_meta.items()},
            changed=changed,
            removed=set(),
            walker_version="1",
            chunker_version="1",
            verbose=False,
        )

    def _write(self, rel: str, text: str):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    @staticmethod
    def _payload_parts(payload):
        nodes = {n["id"]: n for n in payload["nodes"]}
        edges = [(e["source"], e["target"], e["relation"]) for e in payload["edges"]]
        return nodes, edges

    def test_memory_node_and_typed_target_edges(self):
        self._write("src/tools.py", "def process():\n    return 1\n")
        self._write("docs/agents/memory/mem-fragile-tools.md", self.RECORD)
        payload = self._update(
            {"src/tools.py": "h1", "docs/agents/memory/mem-fragile-tools.md": "h2"},
            {"src/tools.py", "docs/agents/memory/mem-fragile-tools.md"},
        )
        nodes, edges = self._payload_parts(payload)
        record_id = "docs/agents/memory/mem-fragile-tools.md"
        self.assertIn(record_id, nodes)
        self.assertEqual(nodes[record_id]["kind"], "memory")
        # File target: validated against the current path set.
        self.assertIn((record_id, "src/tools.py", "memory_targets"), edges)
        # Symbol target: resolved through the doc matcher terms.
        symbol_targets = [t for s, t, r in edges
                          if s == record_id and r == "memory_targets" and "::" in t]
        self.assertTrue(symbol_targets, "symbol: target must resolve to a symbol node")

    def test_zero_edge_memory_record_survives_the_doc_prune(self):
        record = self.RECORD.replace(
            "## Targets\n\n- `src/tools.py`\n- `symbol:process`\n",
            "## Targets\n\n- `src/deleted-long-ago.py`\n",
        )
        self._write("docs/agents/memory/mem-fragile-tools.md", record)
        self._write("docs/plain.md", "No references here either.\n")
        payload = self._update(
            {"docs/agents/memory/mem-fragile-tools.md": "h1", "docs/plain.md": "h2"},
            {"docs/agents/memory/mem-fragile-tools.md", "docs/plain.md"},
        )
        nodes, _edges = self._payload_parts(payload)
        self.assertIn("docs/agents/memory/mem-fragile-tools.md", nodes,
                      "unresolvable-target memory must stay queryable")
        self.assertNotIn("docs/plain.md", nodes,
                         "plain zero-edge docs are still pruned")

    def test_memory_readme_stays_a_plain_doc(self):
        self._write("docs/agents/memory/README.md", "# Schema\n\nSee `src/tools.py`.\n")
        self._write("src/tools.py", "def process():\n    return 1\n")
        payload = self._update(
            {"docs/agents/memory/README.md": "h1", "src/tools.py": "h2"},
            {"docs/agents/memory/README.md", "src/tools.py"},
        )
        nodes, _ = self._payload_parts(payload)
        self.assertEqual(nodes["docs/agents/memory/README.md"]["kind"], "doc")

    def test_archive_body_is_excluded_even_when_explicitly_passed(self):
        archived = self.RECORD.replace(
            "Status: active",
            "Status: archived",
        ).replace(
            "Updated: 2026-07-13",
            "Updated: 2026-07-13\nArchived: 2026-07-13\n"
            "Archive reason: Replaced tactical guidance.\n"
            "Archive path: `docs/agents/memory/archive/mem-fragile-tools.md`",
        )
        self._write(
            "docs/agents/memory/archive/mem-fragile-tools.md", archived
        )
        self._write("docs/agents/memory-archive.md", "# Memory archive\n\n## fragile\n")
        payload = self._update(
            {
                "docs/agents/memory/archive/mem-fragile-tools.md": "h1",
                "docs/agents/memory-archive.md": "h2",
            },
            {
                "docs/agents/memory/archive/mem-fragile-tools.md",
                "docs/agents/memory-archive.md",
            },
        )
        nodes, _edges = self._payload_parts(payload)
        self.assertNotIn(
            "docs/agents/memory/archive/mem-fragile-tools.md", nodes
        )
        self.assertIn(
            "docs/agents/memory-archive.md", nodes
        )

    def test_legacy_pointer_is_excluded_even_when_explicitly_passed(self):
        pointer_path = "docs/agents/memory/pointers/mem-fragile-tools.md"
        self._write(pointer_path, self.RECORD)
        payload = self._update({pointer_path: "h1"}, {pointer_path})
        nodes, _edges = self._payload_parts(payload)
        self.assertNotIn(pointer_path, nodes)

    def test_memory_write_rides_the_incremental_delta_path(self):
        # Initial build: code only. Then ADD a record and update with ONLY the
        # record changed — the code file must not re-extract (delta path), and
        # the memory edges must appear in the merged payload (AC-11).
        self._write("src/tools.py", "def process():\n    return 1\n")
        self._update({"src/tools.py": "h1"}, {"src/tools.py"})
        self._write("docs/agents/memory/mem-fragile-tools.md", self.RECORD)
        payload = self._update(
            {"src/tools.py": "h1", "docs/agents/memory/mem-fragile-tools.md": "h2"},
            {"docs/agents/memory/mem-fragile-tools.md"},  # ONLY the record
        )
        stats = payload.get("merge_stats") or {}
        self.assertEqual(stats.get("mode"), "incremental",
                         f"memory writes must ride the delta path, not a full rebuild: {stats}")
        self.assertEqual(stats.get("files_changed"), 1,
                         f"only the record may extract: {stats}")
        nodes, edges = self._payload_parts(payload)
        record_id = "docs/agents/memory/mem-fragile-tools.md"
        self.assertEqual(nodes[record_id]["kind"], "memory")
        self.assertIn((record_id, "src/tools.py", "memory_targets"), edges)

    def test_wave_refs_never_become_edges(self):
        # The configured waves root is scan-excluded; a wave-id evidence ref
        # must not mint a node or edge even when the wave doc exists on disk.
        import vocabulary_profile
        from record_layout_support import waves_rel

        wave_doc = waves_rel("1abcd w", vocabulary_profile.RECORD_FILENAME)
        self._write(wave_doc, "# Wave record\n")
        self._write("src/tools.py", "def process():\n    return 1\n")
        record = self.RECORD.replace(
            "- `1abcd-bug tool-regression` — the regression wave",
            f"- `{wave_doc}` — the wave record",
        )
        self._write("docs/agents/memory/mem-fragile-tools.md", record)
        payload = self._update(
            {"src/tools.py": "h1", "docs/agents/memory/mem-fragile-tools.md": "h2"},
            {"src/tools.py", "docs/agents/memory/mem-fragile-tools.md"},
        )
        nodes, edges = self._payload_parts(payload)
        self.assertNotIn(wave_doc, nodes)
        self.assertFalse([e for e in edges if e[1].startswith(waves_rel() + "/")],
                         "wave docs must never be edge targets")

    def test_query_cache_serves_memory_node_after_a_write(self):
        # AC-11 second clause: the in-process query cache must reflect a
        # memory write (stat-validated payload reload, no manual invalidation
        # needed on the build path).
        import importlib.util as _ilu
        spec = _ilu.spec_from_file_location(
            "graph_query", Path(__file__).resolve().parents[1] / "graph_query.py")
        gq = _ilu.module_from_spec(spec)
        spec.loader.exec_module(gq)
        self._write("src/tools.py", "def process():\n    return 1\n")
        self._update({"src/tools.py": "h1"}, {"src/tools.py"})
        warm = gq.get_query_index(self.root)  # warm the cache pre-write
        self.assertIsNone(warm._node_by_id.get("docs/agents/memory/mem-fragile-tools.md"))
        self._write("docs/agents/memory/mem-fragile-tools.md", self.RECORD)
        self._update(
            {"src/tools.py": "h1", "docs/agents/memory/mem-fragile-tools.md": "h2"},
            {"docs/agents/memory/mem-fragile-tools.md"},
        )
        refreshed = gq.get_query_index(self.root)
        node = refreshed._node_by_id.get("docs/agents/memory/mem-fragile-tools.md")
        self.assertIsNotNone(node, "the cache must reload after the memory write")
        self.assertEqual(node.get("kind"), "memory")


# 2073s: one real invocation family for every ordinary code-mode registry entry.
CALL_PROVENANCE_SOURCES = {
    "python": ("demo.py", "def collect(): pass\ndef execute():\n    collect(); collect()\n", "collect()"),
    "javascript": ("demo.js", "function collect() {}\nfunction execute() { collect(); collect(); }\n", "collect()"),
    "typescript": ("demo.ts", "function collect(): void {}\nfunction execute(): void { collect(); collect(); }\n", "collect()"),
    "go": ("demo.go", "package demo\nfunc collect() {}\nfunc execute() { collect(); collect() }\n", "collect()"),
    "rust": ("demo.rs", "fn collect() {}\nfn execute() { collect(); collect(); }\n", "collect()"),
    "java": ("Demo.java", "class Demo { static void collect() {}\nstatic void execute() { collect(); collect(); } }\n", "collect()"),
    "c": ("demo.c", "void collect() {}\nvoid execute() { collect(); collect(); }\n", "collect()"),
    "cpp": ("demo.cpp", "void collect() {}\nvoid execute() { collect(); collect(); }\n", "collect()"),
    "csharp": ("Demo.cs", "class Demo { static void collect() {}\nstatic void execute() { collect(); collect(); } }\n", "collect()"),
    "bash": ("demo.sh", "collect() { :; }\nexecute() { collect; collect; }\n", "collect"),
    "kotlin": ("demo.kt", "fun collect() {}\nfun execute() { collect(); collect() }\n", "collect()"),
    "swift": ("demo.swift", "func collect() {}\nfunc execute() { collect(); collect() }\n", "collect()"),
    "objc": ("Widget.m", "@implementation Widget\n- (void)collect {}\n- (void)execute { [self collect]; [self collect]; }\n@end\n", "[self collect]"),
    "scala": ("Demo.scala", "object Demo { def collect(): Unit = {}\ndef execute(): Unit = { collect(); collect() } }\n", "collect()"),
    "ruby": ("demo.rb", "def collect()\nend\ndef execute()\n  collect(); collect()\nend\n", "collect()"),
    "php": ("demo.php", "<?php\nfunction collect() {}\nfunction execute() { collect(); collect(); }\n", "collect()"),
}


def expected_invocation_sites(path, source, expression, *, after="execute"):
    """Independent literal-expression oracle, including UTF-8/multiline offsets."""
    result = []
    cursor = source.index(after) + len(after)
    while (start := source.find(expression, cursor)) >= 0:
        end = start + len(expression)
        # A bare expression must not be a suffix inside another receiver call.
        if expression[0].isalpha() and start and (source[start - 1].isalnum() or source[start - 1] in "._"):
            cursor = end
            continue
        line = source.count("\n", 0, start) + 1
        end_line = source.count("\n", 0, end) + 1
        line_start = source.rfind("\n", 0, start) + 1
        end_line_start = source.rfind("\n", 0, end) + 1
        result.append({"source_file": path,
                       "start_byte": len(source[:start].encode()), "end_byte": len(source[:end].encode()),
                       "line": line, "column": len(source[line_start:start].encode()) + 1,
                       "end_line": end_line, "end_column": len(source[end_line_start:end].encode()) + 1})
        cursor = end
    return result


class _CallProvenanceFixture:
    def setUp(self):
        self.mod = load_graph_indexer()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _extract(self, path, source):
        target = self.root / path
        target.write_text(source, encoding="utf-8")
        session = self.mod.GraphIndexSession(
            root=self.root, index_dir=self.root / ".wavefoundry/index", layer="project",
            files=[target], current_file_meta={}, walker_version="1", chunker_version="1", state={})
        self.addCleanup(session.close_store)
        session.record_file(path, source)
        return session.finalize()

class CallProvenanceExtractionTests(_CallProvenanceFixture, unittest.TestCase):
    def test_every_code_mode_preserves_repeated_exact_invocations(self):
        code_modes = {k for k, v in self.mod._TS_LANGUAGE_PROFILES.items() if v.mode == "code" and v.call_node_types}
        self.assertEqual(set(CALL_PROVENANCE_SOURCES), code_modes | {"python"})
        for language, (path, source, expression) in CALL_PROVENANCE_SOURCES.items():
            with self.subTest(language=language):
                if language != "python":
                    self.assertIsNotNone(self.mod._ts_get_parser(language), f"qualification needs {language} parser")
                graph = self._extract(path, source)
                calls = [e for e in graph["edges"] if e["relation"] == "calls"
                         and e["source"].endswith("execute") and e["target"].endswith("collect")]
                self.assertEqual(len(calls), 1, calls)
                expected = expected_invocation_sites(path, source, expression)
                self.assertEqual(len(expected), 2)
                self.assertEqual(calls[0].get("call_sites"), expected)

    def test_python_unicode_multiline_and_same_line_byte_coordinates(self):
        path = "unicode.py"
        source = 'def collect(value=None): pass\ndef execute():\n    text = "é🦀"; collect(text); collect(\n        text\n    )\n'
        graph = self._extract(path, source)
        calls = [e for e in graph["edges"] if e["relation"] == "calls"]
        self.assertEqual(len(calls), 1)
        expected = (expected_invocation_sites(path, source, "collect(text)")
                    + expected_invocation_sites(path, source, "collect(\n        text\n    )"))
        self.assertEqual(calls[0]["call_sites"], expected)

    def test_builder_bump_invalidates_unchanged_old_records(self):
        index_dir = self.root / ".wavefoundry/index"
        state, store = open_graph_state(self.mod, index_dir)
        self.addCleanup(state.close)
        versions = store._expected_versions() | {"builder_version": "54"}
        for key, value in versions.items():
            state._conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
                                (store.meta_key(key), value))
        state._conn.execute("INSERT INTO graph_file_state(path, layer, source_hash, record, extracted_at) VALUES (?,?,?,?,?)",
                            ("old.py", "project", "old-hash", b"old-record", 0))
        self.assertFalse(store.ensure_current())
        self.assertTrue(store.reset_pending)
        self.assertEqual(store.paths_with_hashes(), {})
        self.assertEqual(state._conn.execute("SELECT source_hash FROM graph_file_state").fetchone()[0], "old-hash")


class PythonPhysicalLineProvenanceTests(_CallProvenanceFixture, unittest.TestCase):
    def test_unicode_string_separators_and_crlf_are_not_ast_line_boundaries(self):
        for separator in ("\u2028", "\u2029", "\x85", "\v", "\f"):
            for newline in ("\n", "\r\n", "\r"):
                with self.subTest(separator=repr(separator), newline=repr(newline)):
                    source = newline.join(["def collect(): pass", "def execute():",
                                           "    label = 'é" + separator + "x'", "    collect()", ""])
                    graph = self._extract("physical.py", source)
                    edge, = [e for e in graph["edges"] if e["relation"] == "calls"]
                    site, = edge["call_sites"]
                    expected = source.encode().rindex(b"collect()")
                    self.assertEqual((site["start_byte"], site["end_byte"]), (expected, expected + 9))
                    self.assertEqual((site["line"], site["column"]), (4, 5))


CALL_PROVENANCE_SYNTAX = {
    "javascript": ("construct.js", "class Vessel {}\nfunction execute() { const text = 'é🦀'; new Vessel(); }\n", ("new Vessel()",)),
    "typescript": ("construct.ts", "class Vessel {}\nfunction execute() { new Vessel(); }\n", ("new Vessel()",)),
    "go": ("construct.go", "package demo\ntype Vessel struct {}\nfunc execute() { _ = Vessel{} }\n", ("Vessel{}",)),
    "rust": ("construct.rs", "struct Vessel {}\nfn collect() {}\nfn execute() { let v = Vessel {}; collect!(); collect(); }\n", ("Vessel {}", "collect!()", "collect()")),
    "java": ("Construct.java", "class Vessel {}\nclass Construct { static void execute() { new Vessel(); } }\n", ("new Vessel()",)),
    "csharp": ("Construct.cs", "class Vessel {}\nclass Construct { static void execute() { new Vessel(); } }\n", ("new Vessel()",)),
    "php": ("construct.php", "<?php\nclass Vessel { function collect() {} static function finish() {} }\nfunction execute() { $v = new Vessel(); $v->collect(); Vessel::finish(); }\n", ("new Vessel()", "$v->collect()", "Vessel::finish()")),
    "javascript_multiline": ("multiline.js", "function collect(value) {}\nfunction execute(other) { const text = 'é🦀'; (other()).collect(); collect(\n text\n); collect(text); }\n", ("(other()).collect()", "collect(\n text\n)", "collect(text)")),
    "python_receivers": ("receivers.py", "class Known:\n    def collect(self): pass\ndef collect(value=None): pass\ndef execute(other, known: Known):\n    other.collect(); known.collect(); collect()\n", ("known.collect()", "collect()")),
}


class CallProvenanceSyntaxTests(_CallProvenanceFixture, unittest.TestCase):
    def test_existing_construction_macro_and_member_families_keep_sites(self):
        for language, (path, source, expressions) in CALL_PROVENANCE_SYNTAX.items():
            with self.subTest(language=language):
                graph = self._extract(path, source)
                calls = [e for e in graph["edges"] if e["relation"] == "calls" and e["source"].endswith("execute")]
                self.assertTrue(calls)
                sites = [s for edge in calls for s in edge.get("call_sites", [])]
                for expression in expressions:
                    expected = expected_invocation_sites(path, source, expression)
                    self.assertTrue(expected, expression)
                    for site in expected:
                        self.assertIn(site, sites, (expression, calls))


class NonCallableRegistryProvenanceTests(_CallProvenanceFixture, unittest.TestCase):
    def test_configuration_markup_and_sql_do_not_manufacture_ordinary_calls(self):
        formats = {
            "html": ("demo.html", '<span>collect()</span>'),
            "xml": ("demo.xml", '<root>collect()</root>'),
            "sql": ("demo.sql", "SELECT 'collect()';"),
            "yaml": ("demo.yaml", 'value: "collect()"'),
            "toml": ("demo.toml", 'value = "collect()"'),
            "json": ("demo.json", '{"value":"collect()"}'),
            "css": ("demo.css", 'span { content: "collect()"; }'),
            "scss": ("demo.scss", 'span { content: "collect()"; }'),
            "make": ("Makefile", 'VALUE := collect()\n'),
            "hcl": ("demo.tf", 'value = "collect()"'),
            "powershell": ("demo.ps1", '$value = "collect()"'),
        }
        non_code = {k for k, v in self.mod._TS_LANGUAGE_PROFILES.items() if v.mode != "code"}
        self.assertEqual(set(formats), non_code)
        for language, (path, source) in formats.items():
            with self.subTest(language=language):
                graph = self._extract(path, source)
                self.assertFalse([e for e in graph["edges"] if e["relation"] == "calls"])


class GraphBuildProgressLoggingTests(unittest.TestCase):
    """Wave 212ym: verbose graph builds log extraction progress on every path
    and name each finalize phase, so the build log's last line (which
    index_build_status reports as progress) shows what is running."""

    CODE_FILES = 5
    DOC_FILES = 2
    FINALIZE_PHASES = [
        "merge state load",
        "merge state acquire",
        "delta bookkeeping",
        "doc rescans",
        "merge entries",
        "node map",
        "DI resolution",
        "resolution context",
        "symbol delta",
        "fragment resolution",
        "edge assembly",
        "publication prepare",
    ]
    FINALIZE_LINE = re.compile(r"^build_index: graph finalize \(\w+ layer\): [A-Za-z ]+( \(\d+ [a-z ]+\))?$")

    def setUp(self):
        self.mod = load_graph_indexer()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _make_repo(self.root)
        self.files: list[Path] = []
        self.meta: dict = {}
        for i in range(self.CODE_FILES):
            self._write(f"src/m{i}.py", f"def fn_{i}(x):\n    return x + {i}\n\n\ndef g_{i}():\n    return fn_{i}(1)\n")
        for i in range(self.DOC_FILES):
            self._write(f"docs/d{i}.md", f"# Doc {i}\n\nSee `fn_{i}` in src/m{i}.py.\n")

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.files.append(path)
        self.meta[rel] = {"hash": f"hash-{rel}"}

    def _build(self, *, verbose: bool = True, changed=None, workers: int = 2, backend: str = "threads",
               interval: int = 2) -> list[str]:
        buf = io.StringIO()
        with patch.object(self.mod, "_GRAPH_PROGRESS_INTERVAL", interval), \
             patch.object(self.mod, "_PARALLEL_EXTRACTION_THRESHOLD", 2), \
             patch.object(self.mod, "_PARALLEL_EXTRACTION_WORKERS_OVERRIDE", workers), \
             patch.object(self.mod, "_PARALLEL_EXTRACTION_BACKEND", backend), \
             redirect_stdout(buf):
            self.payload = self.mod.update_graph_index(
                root=self.root,
                index_dir=self.root / ".wavefoundry" / "index",
                layer="project",
                files=self.files,
                current_file_meta=self.meta,
                changed=set(self.meta) if changed is None else changed,
                removed=set(),
                walker_version="1",
                chunker_version="1",
                verbose=verbose,
            )
        return buf.getvalue().splitlines()

    @staticmethod
    def _progress(lines: list[str], unit: str) -> list[str]:
        prefix = "build_index: graph extraction progress (project layer): "
        return [line[len(prefix):] for line in lines if line.startswith(prefix) and line.endswith(unit)]

    def _assert_code_progress(self, lines: list[str]) -> None:
        total = self.CODE_FILES
        self.assertEqual(self._progress(lines, "code files"),
                         [f"2/{total} code files", f"4/{total} code files", f"{total}/{total} code files"])
        self.assertFalse([line for line in lines if "graph extraction progress" in line and "parallel-debug" in line])
        self.assertFalse([line for line in lines if "tasks returned" in line])

    def test_thread_backend_logs_plain_code_progress(self):
        self._assert_code_progress(self._build(workers=2))

    def test_serial_path_logs_plain_code_progress(self):
        lines = self._build(workers=1)
        self.assertFalse([line for line in lines if "graph extraction parallel" in line])
        self._assert_code_progress(lines)

    def test_serial_fallback_after_thread_pool_failure_logs_progress(self):
        import concurrent.futures as futures
        real = futures.ThreadPoolExecutor
        raised = []

        def _pool(*args, **kwargs):
            if kwargs.get("thread_name_prefix") == "wavefoundry-extract":
                raised.append(True)
                raise RuntimeError("forced extraction pool failure")
            return real(*args, **kwargs)

        with patch("concurrent.futures.ThreadPoolExecutor", _pool):
            lines = self._build(workers=2)
        self.assertEqual(raised, [True])
        self.assertTrue([line for line in lines if "parallel extraction (threads) failed" in line])
        self._assert_code_progress(lines)

    def test_process_backend_without_mp_context_logs_progress(self):
        with patch.object(self.mod.subprocess_util, "windowless_mp_context", return_value=None):
            lines = self._build(workers=2, backend="processes")
        self.assertTrue([line for line in lines if "mp_ctx acquired (None)" in line])
        self._assert_code_progress(lines)

    def test_serial_fallback_after_process_pool_failure_logs_progress(self):
        raised = []

        def _pool(*args, **kwargs):
            raised.append(True)
            raise RuntimeError("forced process pool failure")

        with patch("concurrent.futures.ProcessPoolExecutor", _pool):
            lines = self._build(workers=2, backend="processes")
        self.assertEqual(raised, [True])
        self.assertTrue([line for line in lines if "parallel extraction failed" in line])
        self._assert_code_progress(lines)

    def test_merge_state_load_line_precedes_the_store_reads(self):
        store_cls = self.mod.GraphStateStore
        real = store_cls.paths_with_hashes

        def _marked(store):
            print("STORE READ: paths_with_hashes", flush=True)
            return real(store)

        with patch.object(store_cls, "paths_with_hashes", _marked):
            lines = self._build()
        load = lines.index("build_index: graph finalize (project layer): merge state load")
        extraction_end = max(i for i, line in enumerate(lines) if "graph extraction progress" in line)
        marker = "STORE READ: paths_with_hashes"
        # finalize's own read comes after the load line, with none between it
        # and the end of extraction (earlier reads belong to session setup).
        self.assertLess(extraction_end, load)
        self.assertNotIn(marker, lines[extraction_end:load])
        self.assertIn(marker, lines[load:])

    def test_doc_loop_logs_progress(self):
        self.assertEqual(self._progress(self._build(), "doc files")[-1],
                         f"{self.DOC_FILES}/{self.DOC_FILES} doc files")

    def test_finalize_names_every_phase_in_order(self):
        lines = self._build()
        phase_lines = [line for line in lines if line.startswith("build_index: graph finalize (")]
        for line in phase_lines:
            self.assertRegex(line, self.FINALIZE_LINE)
        phases = [line.split("): ", 1)[1].split(" (", 1)[0] for line in phase_lines]
        self.assertEqual(phases, self.FINALIZE_PHASES)
        counted = {line.split("): ", 1)[1] for line in phase_lines if line.endswith(")")}
        self.assertIn(f"doc rescans ({self.DOC_FILES} changed docs)", counted)
        for phase, unit in (("merge entries", "files"), ("node map", "files"),
                            ("resolution context", "nodes"), ("fragment resolution", "files")):
            self.assertTrue([c for c in counted if re.fullmatch(rf"{phase} \(\d+ {unit}\)", c)], phase)
        wrote = next(i for i, line in enumerate(lines) if "graph extraction wrote" in line)
        self.assertLess(lines.index(phase_lines[-1]), wrote)
        resolution = [line for line in lines if line.startswith("build_index: graph finalize progress (project layer): ")]
        self.assertTrue(resolution)
        self.assertTrue(resolution[-1].endswith(" files"))
        done, total = resolution[-1].rsplit(": ", 1)[1].split(" ", 1)[0].split("/")
        self.assertEqual(done, total)

    def test_zero_change_build_logs_only_the_merge_state_load(self):
        self._build(verbose=False)
        lines = self._build(changed=set())
        self.assertEqual((self.payload.get("merge_stats") or {}).get("mode"), "zero-change")
        phases = [line for line in lines if line.startswith("build_index: graph finalize")]
        self.assertEqual(phases, ["build_index: graph finalize (project layer): merge state load"])

    def test_doc_rescans_log_progress(self):
        lines = self._build(interval=1)
        prefix = "build_index: graph finalize progress (project layer): "
        docs = [line[len(prefix):] for line in lines if line.startswith(prefix) and line.endswith(" docs")]
        self.assertEqual(docs, [f"{done}/{self.DOC_FILES} docs" for done in range(1, self.DOC_FILES + 1)])

    def test_non_verbose_build_prints_no_progress_or_phase_lines(self):
        for workers in (1, 2):
            with self.subTest(workers=workers):
                lines = self._build(verbose=False, workers=workers)
                self.assertFalse([line for line in lines
                                  if "graph extraction progress" in line or "graph finalize" in line])


class DocTermMatcherTests(unittest.TestCase):
    """Wave 2134o (change 212o7): the doc term matcher returns exactly the
    spans of the combined regex it replaced, which stays here as the oracle."""

    def setUp(self):
        self.mod = load_graph_indexer()

    @staticmethod
    def _regex_spans(terms, text):
        ordered = sorted(terms, key=len, reverse=True)
        pattern = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in ordered) + r")\b", re.IGNORECASE)
        return [(m.start(), m.end()) for m in pattern.finditer(text)]

    def _assert_same(self, terms, text):
        terms = {t.lower() for t in terms}
        self.assertEqual(list(self.mod._DocTermMatcher(terms).spans(text)), self._regex_spans(terms, text),
                         f"terms={sorted(terms)!r} text={text!r}")

    def test_named_cases_match_the_regex(self):
        cases = [
            ({"a.b", "a.b.c"}, "x a.b.c y a.b z"),                 # longest at a position wins
            ({"ab.cd", "b.cd.ef"}, "ab.cd.ef"),                     # shorter earlier blocks longer later
            ({"x.a", "ix.a.b"}, "ıx.a.b"),                          # dotless i consumes without a target key
            ({"s.key", "file.s"}, "ſ.key FILE.S"),                  # long s and mixed case
            ({"k.value"}, "K.value"),                           # Kelvin sign
            ({"i.name"}, "İ.name"),                                 # dotted capital I
            ({"/reports", "docs/"}, "see docs/reports and /reports"),  # non-word edges
            ({"::", "a::b"}, "x::y a::b ::"),                       # no word characters at all
            ({"café.menu"}, "CAFÉ.MENU café.menux"),  # non-ASCII word characters
            ({"a.b"}, "(a.b), [a.b]; a.b."),                        # adjacent punctuation
            ({"a/b", "x.y", "a.b.c"}, "a/b then x.y then a.b.c"),   # fallback-style term before lookups
            ({"σ.x"}, "Σ.X ς.x"),                                   # final sigma
        ]
        for terms, text in cases:
            with self.subTest(text=text):
                self._assert_same(terms, text)

    def test_random_inputs_match_the_regex(self):
        import random
        rng = random.Random(212)
        alphabet = list("abcsik.:/-_ ") + ["İ", "ı", "ſ", "K", "ß", "é", "É", "1", "\n", "Σ", "ς", "σ"]
        for _ in range(3000):
            terms = {"".join(rng.choice(alphabet) for _ in range(rng.randint(1, 6))) for _ in range(rng.randint(1, 12))}
            terms = {t for t in terms if t.lower()}
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 80)))
            self._assert_same(terms, text)

    def test_long_terms_sharing_prefixes_match_the_regex(self):
        # Terms longer than the matcher's prefix filter (16 characters), built
        # from shared stems so many candidates pass the filter and fail late.
        import random
        rng = random.Random(2134)
        alphabet = list("abs.:/_ ") + ["İ", "ı", "ſ", "\u212a", "é", "Σ", "ς"]
        stems = ["".join(rng.choice("abs._") for _ in range(rng.randint(10, 18))) for _ in range(6)]
        for _ in range(1500):
            terms = set()
            for _ in range(rng.randint(1, 10)):
                tail = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 22)))
                terms.add((rng.choice(stems) + tail).lower())
            pieces = [rng.choice(sorted(terms)) if rng.random() < 0.4 else "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 12)))
                      for _ in range(rng.randint(1, 8))]
            text = "".join(piece + rng.choice(["", " ", ".", "x"]) for piece in pieces)
            if rng.random() < 0.5:
                text = text.upper()
            self._assert_same(terms, text)

    def test_cost_grows_linearly_with_text(self):
        import time
        matcher = self.mod._DocTermMatcher(["a." * 95 + "zz", "b.c.d"])

        def best(text):
            times = []
            for _ in range(3):
                started = time.perf_counter()
                list(matcher.spans(text))
                times.append(time.perf_counter() - started)
            return min(times)

        small, large = best("a." * 1250), best("a." * 20000)
        # Sixteen times the text: linear is about 16x, a quadratic scan about
        # 256x, so the bound tolerates heavy machine load.
        self.assertLess(large / max(small, 1e-6), 64.0)

    def test_one_long_term_does_not_slow_every_position(self):
        # Security repair: a single very long repository term must not
        # multiply the cost at every boundary (the window walk did: about
        # 700x on this input).
        import time
        text = "a." * 5000
        short = self.mod._DocTermMatcher(["b.c.d", "x.y.zz"])
        with_long = self.mod._DocTermMatcher(["b.c.d", "x.y.zz", "q." * 5000 + "zz"])

        def best(matcher):
            times = []
            for _ in range(3):
                started = time.perf_counter()
                list(matcher.spans(text))
                times.append(time.perf_counter() - started)
            return min(times)

        self.assertLess(best(with_long) / max(best(short), 1e-6), 20.0)

    def test_empty_inputs(self):
        self.assertEqual(list(self.mod._DocTermMatcher([]).spans("a.b")), [])
        self.assertEqual(list(self.mod._DocTermMatcher(["a.b"]).spans("")), [])
