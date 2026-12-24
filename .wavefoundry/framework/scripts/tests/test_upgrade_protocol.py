#!/usr/bin/env python3
from __future__ import annotations

import json
import errno
import os
import contextlib
import io
import shutil
import shlex
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from framework_files import framework_source_files  # wf_server-aware source locations (wave 1yzd0)
import index_paths  # noqa: E402 — one definition of the shared database name

import build_pack
import dashboard_lib
import lifecycle_lock
import review_evidence
import upgrade_bridge_bootstrap
import upgrade_bundle
import upgrade_extensions
import upgrade_protocol


class UpgradeProtocolTests(unittest.TestCase):
    def _feature(self, root: Path, *, render_fixture=False, interrupt_after_swap=False) -> Path:
        fw = root / ".wavefoundry/framework"
        (fw / "scripts").mkdir(parents=True)
        for source in framework_source_files(include_aliases=True):
            target = fw / "scripts" / source.relative_to(SCRIPTS)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        # The flat-script helper omits packages other than wf_server. Status
        # consumers also need this lightweight package in the feature fixture.
        shutil.copytree(SCRIPTS / "wave_lint_lib", fw / "scripts" / "wave_lint_lib",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        if interrupt_after_swap:
            with (fw / "scripts/upgrade_extensions.py").open("a", encoding="utf-8") as stream:
                stream.write("""
def post_preflight(ctx):
    (ctx.root / "local-change").write_text("preserve", encoding="utf-8")
    raise SystemExit(2)
""")
        if render_fixture:
            for directory in ("seeds", "install", "docs"):
                shutil.copytree(SCRIPTS.parent / directory, fw / directory)
            # Exercise the actual incoming and installed runners, renderer,
            # pruning and cleanup without provisioning a venv or building an index.
            with (fw / "scripts/upgrade_extensions.py").open("a", encoding="utf-8") as stream:
                stream.write("""
def post_extract(ctx):
    pass

def pre_surface_rendering(ctx):
    if (ctx.root / 'before').exists():
        raise SystemExit(2)

def post_surface_rendering(ctx):
    if (ctx.root / 'after').exists():
        raise SystemExit(2)

def pre_docs_gate(ctx):
    sys.modules[type(ctx).__module__].phase_docs_gate = lambda root: None

def pre_index_update(ctx):
    sys.modules[type(ctx).__module__].phase_index_update = lambda root: True

def post_index_update(ctx):
    pass
""")
        (fw / "VERSION").write_text("1.15.0+test\n", encoding="utf-8")
        return build_pack.build_zip(
            root,
            "1.15.0",
            "test",
            framework_dir=fw,
            write_version=False,
            update_manifest=False,
            inject_install_templates=False,
        )

    def test_embedded_envelope_rejects_unsafe_duplicate_and_actual_overflow(self):
        import embedded_model_bundle as envelope
        import hashlib
        import stat
        import warnings
        member = envelope.PREFIX + "wavefoundry-models-3.zip"
        descriptor = {"schema_version": 1, "model_set_version": "3", "member": member,
                      "size_bytes": 1, "sha256": hashlib.sha256(b"x").hexdigest()}
        for invalid in ("duplicate", "link", "extra", "descriptor-limit"):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / "archive.zip"
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    with zipfile.ZipFile(path, "w") as archive:
                        archive.writestr(envelope.DESCRIPTOR, json.dumps(descriptor))
                        info = zipfile.ZipInfo(member)
                        if invalid == "link":
                            info.external_attr = (stat.S_IFLNK | 0o777) << 16
                        archive.writestr(info, b"x")
                        if invalid == "duplicate":
                            archive.writestr(member, b"x")
                        if invalid == "extra":
                            archive.writestr(envelope.PREFIX + "unrelated", b"x")
                with zipfile.ZipFile(path) as archive:
                    if invalid == "descriptor-limit":
                        with patch.object(envelope, "MAX_DESCRIPTOR_BYTES", 1):
                            # Explicit argument exercises configured limit (defaults bind at definition).
                            with self.assertRaises(ValueError):
                                envelope.read_small(archive, archive.getinfo(envelope.DESCRIPTOR), 1)
                    else:
                        with self.assertRaises(ValueError):
                            envelope.inspect(archive, "3")
        for name in ("/abs", "../up", "C:x", "a\\b", "folder/"):
            self.assertFalse(envelope.regular_member(zipfile.ZipInfo(name)))
        class LyingArchive:
            def open(self, info):
                return io.BytesIO(b"12345")
        info = zipfile.ZipInfo("models.bin"); info.file_size = 4
        with self.assertRaisesRegex(ValueError, "exceeded"):
            envelope.copy_member(LyingArchive(), info, io.BytesIO(), limit=4)

    def test_model_envelope_reads_older_combined_packs_and_rejects_mixed_layouts(self):
        import embedded_model_bundle as envelope
        import hashlib
        raw = io.BytesIO()
        member = "payload/models/wavefoundry-models-3.zip"
        descriptor = {"schema_version": 1, "model_set_version": "3", "member": member,
                      "size_bytes": 1, "sha256": hashlib.sha256(b"x").hexdigest()}
        with zipfile.ZipFile(raw, "w") as archive:
            archive.writestr("payload/models.json", json.dumps(descriptor))
            archive.writestr(member, b"x")
            self.assertEqual(envelope.inspect(archive, "3"), descriptor)
            archive.writestr(envelope.DESCRIPTOR, json.dumps(descriptor))
            with self.assertRaisesRegex(ValueError, "competing layouts"):
                envelope.inspect(archive, "3")

    def test_combined_envelope_retention_refuses_links_and_preserves_replacements(self):
        import embedded_model_bundle as envelope
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.zip"
            source.write_bytes(b"selected bytes")
            proof = envelope.retain(root, source)
            self.assertFalse(envelope.cleanup(root, proof, preserve=dict(proof)))
            self.assertTrue(Path(proof["path"]).exists())
            with patch.object(os, "unlink", side_effect=PermissionError("refused")):
                self.assertFalse(envelope.cleanup(root, proof))
            self.assertTrue(Path(proof["path"]).exists())
            source.unlink()
            retained = Path(proof["path"])
            self.assertEqual(retained.read_bytes(), b"selected bytes")
            retained.write_bytes(b"changed bytes")
            self.assertFalse(envelope.cleanup(root, proof))
            self.assertTrue(retained.exists())
            linked = root / "linked.zip"
            linked.symlink_to(retained)
            with self.assertRaises(OSError):
                envelope.retain(root, linked)
            other = envelope.retain(root, retained)
            self.assertTrue(envelope.cleanup(root, other))
            self.assertTrue(retained.exists())

    def test_combined_selection_across_directories_keeps_lean_equal_build(self):
        import upgrade_wavefoundry as upgrade
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            other = root / "other"
            other.mkdir()
            lean = root / "wavefoundry-9.0.0.aaaa.zip"
            combined = other / "wavefoundry-9.0.0.aaaa.with-models.zip"
            lean.touch(); combined.touch()
            os.utime(lean, (1, 1)); os.utime(combined, (100, 100))
            with patch.multiple(upgrade, _HOME_DIR=other, _HOME_WAVEFOUNDRY_DIR=other,
                                _DIST_DIR=other, _DOWNLOADS_DIR=other):
                self.assertEqual(upgrade._find_latest_release_zip(root), lean)
                newer = other / "wavefoundry-9.0.0.bbbb.with-models.zip"
                newer.touch(); os.utime(newer, (10, 10))
                self.assertEqual(upgrade._find_latest_release_zip(root), newer)
                (other / "wavefoundry-models-999.zip").touch()
                self.assertEqual(upgrade._find_latest_release_zip(root), newer)
                lean.unlink()
                self.assertEqual(upgrade._find_latest_release_zip(root), combined)

    def test_protocol_two_incoming_runner_uses_retained_outer_and_releases_locks(self):
        import embedded_model_bundle as envelope
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "source"; source.mkdir()
            feature = self._feature(source)
            artifacts = build_pack.build_protocol_bridge_artifacts(feature, version="1.15.0", build_prefix="test")
            bundle = build_pack.build_upgrade_bundle(feature, artifacts, version="1.15.0", build_prefix="test")
            target = base / "target"
            framework = target / ".wavefoundry/framework"
            framework.mkdir(parents=True)
            (framework / "VERSION").write_text("1.31.0+pwp1")
            (framework / "UPGRADE-PROTOCOL.json").write_text(json.dumps({"upgrade_protocol_version": 2}))
            bridge, stage, proof = upgrade_bundle._incoming_runner(bundle, target)
            try:
                selected = Path(bridge["next_argv"][bridge["next_argv"].index("--pack") + 1])
                self.assertEqual(selected.read_bytes(), bundle.read_bytes())
                self.assertEqual(proof["sha256"], upgrade_bridge_bootstrap._sha256(bundle))
                self.assertTrue((stage / ".wavefoundry/framework/scripts/upgrade_wavefoundry.py").is_file())
                # Parent must have released the same ownership domain before spawn.
                with upgrade_bridge_bootstrap._StrictLock(target / upgrade_bridge_bootstrap.PUBLICATION_LOCK, 0, style="flock"):
                    pass
                self.assertEqual((framework / "VERSION").read_text(), "1.31.0+pwp1")
                bundle.unlink()
                self.assertTrue(selected.is_file())
            finally:
                shutil.rmtree(stage)
                envelope.cleanup(target, proof)

    def test_public_protocol_two_wrapper_transfers_and_cleans_owned_source(self):
        import embedded_model_bundle as envelope
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "source"; source.mkdir()
            feature = self._feature(source)
            artifacts = build_pack.build_protocol_bridge_artifacts(feature, version="1.15.0", build_prefix="test")
            bundle = build_pack.build_upgrade_bundle(feature, artifacts, version="1.15.0", build_prefix="test")
            for outcome in ("complete", "same-proof", "new-proof", "invalid-proof", "replaced", "failed", "spawn-failed"):
                with self.subTest(outcome=outcome):
                    target = base / outcome
                    framework = target / ".wavefoundry/framework"
                    framework.mkdir(parents=True)
                    (framework / "VERSION").write_text("1.31.0+pwp1")
                    (framework / "UPGRADE-PROTOCOL.json").write_text(json.dumps({"upgrade_protocol_version": 2}))
                    sentinel = target / "operator.zip"; sentinel.write_bytes(b"operator-owned")
                    seen = {}
                    def child(argv, **kwargs):
                        selected = Path(argv[argv.index("--pack") + 1])
                        expected = argv[argv.index("--expected-pack-sha256") + 1]
                        proof = envelope.source_handoff(target, selected, expected, kwargs["env"][envelope.SOURCE_PROOF_ENV])
                        seen.update(proof=proof, runner=Path(argv[2]))
                        self.assertEqual(selected.read_bytes(), bundle.read_bytes())
                        if outcome == "spawn-failed":
                            raise OSError("cannot spawn")
                        if outcome in ("same-proof", "new-proof", "invalid-proof"):
                            adopted = proof
                            if outcome != "same-proof":
                                adopted = envelope.retain(target, bundle)
                                seen["adopted"] = adopted
                            if outcome == "invalid-proof":
                                adopted = dict(adopted, sha256="0" * 64)
                            (target / ".wavefoundry/upgrade-in-progress.json").write_text(json.dumps({"embedded_source_proof": adopted}))
                        if outcome == "replaced":
                            selected.unlink(); selected.write_bytes(b"replacement")
                        return subprocess.CompletedProcess(argv, 1 if outcome == "failed" else 0, "", "")
                    with patch.object(upgrade_bundle.subprocess_util, "isolated_run", side_effect=child):
                        code, result = upgrade_bundle.run(bundle, target, hosts_stopped=True)
                    owned = Path(seen["proof"]["path"])
                    self.assertEqual(sentinel.read_bytes(), b"operator-owned")
                    self.assertFalse(seen["runner"].exists())
                    self.assertEqual(owned.exists(), outcome not in ("complete", "new-proof"))
                    if outcome in ("failed", "spawn-failed"):
                        self.assertNotEqual(code, 0)
                        self.assertIn(str(owned), json.dumps(result["recovery"]))
                    if outcome == "replaced":
                        self.assertEqual(owned.read_bytes(), b"replacement")
                    if "adopted" in seen:
                        self.assertTrue(Path(seen["adopted"]["path"]).is_file())
                    if outcome == "same-proof":
                        # Canonical cleanup consumes precisely the transferred proof.
                        self.assertTrue(envelope.cleanup(target, seen["proof"]))
                        self.assertFalse(owned.exists())

    def test_actual_incoming_main_publishes_lean_wrapper_source_ownership(self):
        import embedded_model_bundle as envelope
        import upgrade_wavefoundry as upgrade
        import upgrade_lib
        import review_policy_upgrade
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "source"; source.mkdir()
            feature = self._feature(source)
            target = base / "target"
            framework = target / ".wavefoundry/framework"; framework.mkdir(parents=True)
            (framework / "VERSION").write_text("1.14.0+old")
            proof = envelope.retain(target, feature)
            selected = Path(proof["path"])
            def stop_after_checkpoint(*args):
                state = upgrade_lib.read_upgrade_lock(target)
                self.assertEqual(state["embedded_source_proof"], proof)
                self.assertEqual(state["zip_path"], str(selected))
                self.assertFalse(state.get("model_bundle_path"))
                raise SystemExit(3)
            with patch.dict(os.environ, {envelope.SOURCE_PROOF_ENV: json.dumps(proof)}), \
                 patch.object(upgrade, "phase_preflight", return_value=("1.14.0", "1.15.0", selected)), \
                 patch.object(upgrade, "_matching_model_bundle", return_value=None), \
                 patch.object(upgrade, "_load_extension_module", return_value=None), \
                 patch.object(upgrade, "_run_hook"), \
                 patch.object(review_policy_upgrade, "plan_review_policy_upgrade", return_value=None), \
                 patch.object(upgrade, "_extract_feature_members", side_effect=stop_after_checkpoint), \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    upgrade.main(["--root", str(target), "--yes", "--pack", str(selected),
                                  "--expected-pack-sha256", proof["sha256"]])
            self.assertEqual(raised.exception.code, 3)
            self.assertEqual(upgrade_lib.read_upgrade_lock(target)["embedded_source_proof"], proof)
            self.assertTrue(selected.is_file())
            self.assertEqual([path.resolve() for path in (target / ".wavefoundry/upgrade-assets").glob("embedded-*.zip")], [selected])

    def test_wrapper_source_handoff_requires_explicit_owned_identity(self):
        import embedded_model_bundle as envelope
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "operator.zip"; source.write_bytes(b"pack")
            proof = envelope.retain(root, source)
            raw = json.dumps(proof)
            self.assertEqual(envelope.source_handoff(root, proof["path"], proof["sha256"], raw), proof)
            for selected, digest, value in ((source, proof["sha256"], raw),
                                             (None, proof["sha256"], raw),
                                             (proof["path"], None, raw),
                                             (proof["path"], "0" * 64, raw),
                                             (proof["path"], proof["sha256"], "[" * 20000)):
                with self.subTest(selected=selected, digest=digest), self.assertRaises(ValueError):
                    envelope.source_handoff(root, selected, digest, value)
            Path(proof["path"]).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                envelope.source_handoff(root, proof["path"], proof["sha256"], raw)
            self.assertEqual(source.read_bytes(), b"pack")

    def test_feature_metadata_and_exact_protocol_mappings(self):
        with tempfile.TemporaryDirectory() as tmp:
            feature = self._feature(Path(tmp))
            metadata = upgrade_protocol.read_pack_protocol(feature)
            self.assertEqual(metadata["artifact_type"], "feature")
            self.assertEqual(upgrade_protocol.runner_compatibility(1, metadata), "legacy_optional_extension")
            self.assertEqual(upgrade_protocol.runner_compatibility(2, metadata), "compatible")
            for bad in (0, 3, "2"):
                with self.subTest(bad=bad), self.assertRaises(upgrade_protocol.UpgradeProtocolError):
                    upgrade_protocol.runner_compatibility(bad, metadata)

    def test_missing_malformed_and_decreasing_metadata_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "missing.zip"
            with zipfile.ZipFile(missing, "w") as archive:
                archive.writestr("x", "x")
            with self.assertRaisesRegex(upgrade_protocol.UpgradeProtocolError, "unavailable"):
                upgrade_protocol.read_pack_protocol(missing)
            malformed = root / "malformed.zip"
            with zipfile.ZipFile(malformed, "w") as archive:
                archive.writestr(upgrade_protocol.PROTOCOL_METADATA_ARCNAME, "{")
            with self.assertRaisesRegex(upgrade_protocol.UpgradeProtocolError, "malformed"):
                upgrade_protocol.read_pack_protocol(malformed)
            value = upgrade_protocol.build_protocol_metadata(
                release_version="1.15.0+x", build_id="x", artifact_type="feature"
            )
            for minimum in (1, 3):
                with self.subTest(minimum=minimum):
                    value["minimum_runner_protocol"] = minimum
                    with self.assertRaisesRegex(upgrade_protocol.UpgradeProtocolError, "unsupported or decreasing"):
                        upgrade_protocol.validate_protocol_metadata(value)

    def test_mandatory_feature_code_fails_closed_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            upgrade_protocol.validate_feature_pack(feature)
            for filename, replacement, message in (
                ("publication_control.py", None, "missing"),
                ("upgrade_extensions.py", "def broken(:\n", "not importable"),
                ("review_policy_upgrade.py", "import not_in_the_pack\n", "unavailable import"),
            ):
                with self.subTest(filename=filename):
                    mutated = root / f"mutated-{filename}.zip"
                    with zipfile.ZipFile(feature, "r") as source, zipfile.ZipFile(mutated, "w") as target:
                        for info in source.infolist():
                            if info.filename.endswith("/" + filename):
                                if replacement is not None:
                                    target.writestr(info, replacement)
                                continue
                            target.writestr(info, source.read(info.filename))
                    with self.assertRaisesRegex(upgrade_protocol.UpgradeProtocolError, message):
                        upgrade_protocol.validate_feature_pack(mutated)

    def test_mandatory_feature_code_must_import_and_declare_protocol_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            for filename, transform, message in (
                (
                    "review_policy_upgrade.py",
                    lambda source: source.replace(
                        "from __future__ import annotations\n",
                        "from __future__ import annotations\n\n"
                        "raise RuntimeError('import boom')\n",
                        1,
                    ),
                    "not importable",
                ),
                (
                    "upgrade_protocol.py",
                    lambda source: source.replace(
                        "UPGRADE_PROTOCOL_VERSION = 2",
                        "UPGRADE_PROTOCOL_VERSION = 999",
                    ),
                    "declarations do not match protocol 2",
                ),
            ):
                with self.subTest(filename=filename):
                    mutated = root / f"import-{filename}.zip"
                    with zipfile.ZipFile(feature, "r") as source, zipfile.ZipFile(mutated, "w") as target:
                        for info in source.infolist():
                            body = source.read(info.filename)
                            if info.filename.endswith("/" + filename):
                                body = transform(body.decode("utf-8")).encode("utf-8")
                            target.writestr(info, body)
                    with self.assertRaisesRegex(upgrade_protocol.UpgradeProtocolError, message):
                        upgrade_protocol.validate_feature_pack(mutated)

    def test_supported_floor_hook_refuses_feature_before_extract(self):
        with tempfile.TemporaryDirectory() as tmp:
            feature = self._feature(Path(tmp))
            ctx = type("LegacyContext", (), {"zip_path": feature})()
            output = io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as raised:
                upgrade_extensions.post_preflight(ctx)
            self.assertEqual(raised.exception.code, 3)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["code"], "bridge_release_required")
            self.assertEqual(payload["runner_protocol"], 1)
            self.assertEqual(payload["package"], str(feature))
            self.assertTrue(payload["package_present"])
            self.assertEqual(payload["command_argv"][1], str(feature))
            self.assertIn("Wavefoundry dashboard and MCP server", payload["hosts_to_stop"])
            self.assertIn("keep the agent session idle", payload["hosts_to_stop"])
            self.assertIn("ordinary non-MCP shell", payload["restart_guidance"])
            self.assertIn("restart every attached host", payload["restart_guidance"])
            self.assertIn(
                "already-loaded protocol-1 MCP wrapper",
                payload["legacy_wrapper_limitation"],
            )
            self.assertIn(
                "operator does not enter a command",
                payload["legacy_wrapper_limitation"],
            )

    def test_public_bridge_carriers_assign_agent_shell_and_multihost_restart(self):
        repo_root = SCRIPTS.parents[2]
        carriers = (
            repo_root / "README.md",
            repo_root / ".wavefoundry/README.md",
            repo_root / ".wavefoundry/framework/install/install-block.md",
            repo_root / "docs/agents/personas/framework-operator.md",
        )
        for carrier in carriers:
            with self.subTest(carrier=carrier):
                text = carrier.read_text(encoding="utf-8")
                normalized = " ".join(text.split())
                self.assertIn("ordinary non-MCP shell", normalized)
                self.assertIn("operator does not copy or type", normalized)
                self.assertIn("restart every attached host", normalized.lower())

    def test_handoff_command_rendering_keeps_structured_argv_authoritative(self):
        fixtures = (
            ["python3", "/tmp/Üpgrade package.zip", "--root", "/tmp/repo space"],
            ["python.exe", r"C:\Users\A Name\package.zip", "--root", r"C:\work\repo"],
            ["python3", "/mnt/c/Users/A Name/package.zip", "--root", "/mnt/c/work/repo"],
        )
        for argv in fixtures:
            with self.subTest(argv=argv):
                original = list(argv)
                posix = upgrade_extensions._render_command(argv, platform_name="posix")
                windows = upgrade_extensions._render_command(argv, platform_name="nt")
                self.assertEqual(shlex.split(posix), argv)
                self.assertTrue(posix)
                self.assertTrue(windows)
                self.assertEqual(argv, original, "rendering must not mutate argv authority")

    def test_windows_handoff_uses_console_python_not_pythonw(self):
        pythonw = r"C:\Wavefoundry\venv\Scripts\pythonw.exe"
        self.assertEqual(
            upgrade_extensions._operator_python(pythonw, platform_name="nt"),
            r"C:\Wavefoundry\venv\Scripts\python.exe",
        )
        python = r"C:\Wavefoundry\venv\Scripts\python.exe"
        self.assertEqual(
            upgrade_extensions._operator_python(python, platform_name="nt"), python
        )
        self.assertEqual(
            upgrade_extensions._operator_python("/usr/bin/python3", platform_name="posix"),
            "/usr/bin/python3",
        )

    def test_public_windows_refusal_payload_uses_console_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            ctx = type("LegacyContext", (), {"zip_path": feature, "root": root})()
            output = io.StringIO()
            operator_python = upgrade_extensions._operator_python
            with patch.object(
                upgrade_extensions.sys,
                "executable",
                r"C:\Wavefoundry\venv\Scripts\pythonw.exe",
            ), patch.object(
                upgrade_extensions,
                "_operator_python",
                side_effect=lambda executable: operator_python(
                    executable, platform_name="nt"
                ),
            ), contextlib.redirect_stdout(output), self.assertRaises(SystemExit):
                upgrade_extensions.post_preflight(ctx)
            payload = json.loads(output.getvalue())
            self.assertTrue(payload["package_present"])
            self.assertEqual(payload["package"], str(feature))
            self.assertEqual(
                payload["command_argv"][0],
                r"C:\Wavefoundry\venv\Scripts\python.exe",
            )

    def test_builder_bundle_contains_exact_selected_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature, version="1.15.0", build_prefix="bundle",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            feature_payload = feature.read_bytes()
            bridge_name = artifacts["bridge"].name
            bridge_payload = artifacts["bridge"].read_bytes()
            selection_name = artifacts["selection"].name
            selection_payload = artifacts["selection"].read_bytes()
            bundle = build_pack.build_upgrade_bundle(
                feature, artifacts, version="1.15.0", build_prefix="bundle",
                bundle_source=SCRIPTS / "upgrade_bundle.py",
            )
            self.assertEqual(bundle, feature)
            with zipfile.ZipFile(bundle, "r") as archive:
                self.assertEqual(
                    archive.read("upgrade/payload/" + feature.name), feature_payload
                )
                self.assertEqual(
                    archive.read("upgrade/payload/" + bridge_name), bridge_payload,
                )
                self.assertEqual(
                    archive.read("upgrade/payload/" + selection_name), selection_payload,
                )
                self.assertIn(
                    ".wavefoundry/framework/UPGRADE-PROTOCOL.json", archive.namelist()
                )
                self.assertIn("__main__.py", archive.namelist())
                self.assertIn("upgrade/upgrade_bridge_bootstrap.py", archive.namelist())
                self.assertIn("upgrade/subprocess_util.py", archive.namelist())
                self.assertEqual({n.partition("/")[0] for n in archive.namelist()} - {"install-wavefoundry.md"},
                                 {".wavefoundry", "__main__.py", "upgrade"})
            self.assertFalse(any(path.exists() for path in artifacts.values()))
            self.assertEqual(list(root.glob("wavefoundry-*")), [feature])
            refused = subprocess.run(
                [sys.executable, str(bundle), "--root", str(root / "target")],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            self.assertEqual(refused.returncode, 2, refused.stderr)
            self.assertEqual(
                json.loads(refused.stdout)["code"], "host_quiescence_required"
            )

    def test_bundle_refuses_before_materialization_without_confirmation(self):
        with patch.object(
            upgrade_bridge_bootstrap,
            "install",
            side_effect=AssertionError("install/materialization must not run"),
        ):
            with self.assertRaisesRegex(
                upgrade_bridge_bootstrap.BridgeError, "host_quiescence_required"
            ):
                upgrade_bundle.run(Path("missing.pyz"), Path("missing-root"), hosts_stopped=False)

    def test_bundle_rejects_cross_platform_payload_traversal_before_writes(self):
        bad_names = (
            r"payload/..\framework\VERSION",
            r"payload/C:\outside\feature.zip",
        )
        for index, bad_name in enumerate(bad_names):
            with self.subTest(name=bad_name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                bundle = root / f"bad-{index}.pyz"
                with zipfile.ZipFile(bundle, "w") as archive:
                    archive.writestr("__main__.py", "")
                    archive.writestr("upgrade_bridge_bootstrap.py", "")
                    archive.writestr("subprocess_util.py", "")
                    archive.writestr(bad_name, "payload")
                destination = root / "materialized"
                destination.mkdir()
                with self.assertRaisesRegex(
                    upgrade_bridge_bootstrap.BridgeError, "payload paths are malformed"
                ):
                    upgrade_bundle._materializer(bundle)(destination)
                self.assertEqual(list(destination.iterdir()), [])
        self.assertTrue(upgrade_bundle._safe_payload_name("upgrade/payload/feature.zip"))

    def test_spawn_failure_after_bridge_swap_returns_bounded_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".wavefoundry").mkdir()
            bridge = {
                "status": "bridge_installed",
                "source_version": "1.14.0",
                "source_protocol": 1,
                "target_version": "1.15.0",
                "target_protocol": 2,
                "rollback": str(root / ".wavefoundry/framework.rollback-test"),
                "next_argv": ["python.exe", "runner.py", "--yes"],
            }
            with patch.object(
                upgrade_bridge_bootstrap, "install", return_value=bridge
            ), patch.object(
                upgrade_bundle.subprocess_util,
                "isolated_run",
                side_effect=OSError("cannot spawn"),
            ):
                code, payload = upgrade_bundle.run(
                    root / "bundle.pyz", root, hosts_stopped=True
                )
            self.assertEqual(code, 2)
            self.assertEqual(payload["feature_state"], "spawn_failed")
            self.assertEqual(payload["rollback"], bridge["rollback"])
            self.assertEqual(payload["recovery"]["argv"], bridge["next_argv"])
            instruction = payload["recovery"]["instruction"]
            self.assertIn("agent execute the exact recovery argv", instruction)
            self.assertIn("ordinary non-MCP shell", instruction)
            self.assertIn("operator does not copy or type", instruction)
            self.assertIn("Restart every attached host", instruction)
            self.assertIn("cannot spawn", payload["stderr"])

    def test_primary_success_recovery_names_reconciliation_cleanup_and_audit(self):
        recovery = upgrade_bundle._recovery(
            Path("/repo"), {"next_argv": []}, "primary_phase_complete"
        )
        self.assertEqual(recovery["kind"], "restart_reconcile_then_cleanup")
        instruction = recovery["instruction"]
        self.assertIn("Restart every attached agent/MCP host", instruction)
        self.assertIn("reconciliation/editing pass", instruction)
        self.assertIn("wf_upgrade(phase='cleanup')", instruction)
        self.assertIn("wf_audit", instruction)

    def test_legacy_memory_pause_continues_index_then_cleanup_without_restart(self):
        recovery = upgrade_bundle._recovery(
            Path("/repo"), {"next_argv": []}, "awaiting_memory_validation"
        )
        self.assertEqual(recovery["kind"], "continue_index_then_cleanup")
        self.assertNotIn("Restart every attached agent/MCP host", recovery["instruction"])
        self.assertIn("update_index", recovery["instruction"])
        self.assertIn("cleanup", recovery["instruction"])

    def test_failed_upgrade_without_checkpoint_never_replays_the_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            recovery = upgrade_bundle._recovery(
                Path(tmp),
                {"next_argv": ["python3", "runner.py", "--yes"]},
                "failed",
            )
        self.assertEqual(recovery["kind"], "upgrade_recovery_unavailable")
        self.assertIn("checkpoint", recovery["instruction"])
        self.assertNotIn("argv", recovery)
        self.assertNotIn("runner.py", json.dumps(recovery))

    def test_a_post_docs_gate_checkpoint_recovers_through_resume_after_gate(self):
        # Wave 1zeyo (1zeyn): a crash after the docs gate gets the targeted
        # recovery, not a full rerun, in both its new and pre-1.28 labels.
        shapes = {
            "post_docs_gate": {"failed_phase": "post_docs_gate", "current_phase": "docs_gate_complete"},
            "pre_1_28": {"failed_phase": "awaiting_memory_validation", "current_phase": "docs_gate_complete"},
        }
        for label, lock in shapes.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                runner = root / ".wavefoundry/framework/scripts/upgrade_wavefoundry.py"
                runner.parent.mkdir(parents=True)
                runner.touch()
                lock.update(to_version="1.15.0", started_at="2026-12-23T00:00:00Z")
                (root / ".wavefoundry" / "upgrade-in-progress.json").write_text(json.dumps(lock), encoding="utf-8")
                recovery = upgrade_bundle._recovery(root, {"next_argv": ["python3", "runner.py", "--yes"]}, "failed")
                self.assertIn("--resume-after-gate", recovery["argv"])

    def test_the_handler_predicate_matches_the_runner(self):
        import importlib

        runner = importlib.import_module("upgrade_wavefoundry")
        # The ZIP now uses the runner directly. The MCP handler keeps its
        # own copy because a reload does not refresh a cached runner module.
        handlers = importlib.import_module("wf_server.upgrade_handlers")
        shapes = [
            {},
            {"failed_phase": "docs_gate"},
            {"failed_phase": "post_docs_gate"},
            {"failed_phase": "awaiting_memory_validation", "current_phase": "docs_gate_complete"},
            {"failed_phase": "awaiting_memory_validation", "current_phase": "docs_gate_complete", "memory_backfill_run_id": "r"},
            {"failed_phase": "awaiting_memory_validation", "current_phase": "docs_gate_complete", "action_required": {"kind": "x"}},
            {"failed_phase": "awaiting_memory_validation", "current_phase": "awaiting_memory_validation"},
            {"failed_phase": "index_update", "current_phase": "docs_gate_complete"},
        ]
        for shape in shapes:
            with self.subTest(shape=shape):
                self.assertEqual(
                    handlers._is_post_docs_gate_failure(shape),
                    runner._is_post_docs_gate_failure(shape),
                )

    def test_bundle_validation_failure_cleans_composition_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature,
                version="1.15.0",
                build_prefix="cleanup",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            artifact_paths = tuple(artifacts.values())
            with feature.open("ab") as handle:
                handle.write(b"tampered")

            with self.assertRaisesRegex(
                RuntimeError,
                "feature artifact no longer matches",
            ):
                build_pack.build_upgrade_bundle(
                    feature,
                    artifacts,
                    version="1.15.0",
                    build_prefix="cleanup",
                    bundle_source=SCRIPTS / "upgrade_bundle.py",
                )

            self.assertTrue(feature.is_file())
            self.assertTrue(all(not path.exists() for path in artifact_paths))

    def test_bundle_executes_hash_pinned_feature_once_and_reports_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".wavefoundry").mkdir()
            bridge = {
                "status": "bridge_installed",
                "source_version": "1.14.0",
                "source_protocol": 1,
                "target_version": "1.15.0",
                "target_protocol": 2,
                "rollback": str(root / ".wavefoundry/framework.rollback-test"),
                "next_argv": [sys.executable, "runner.py", "--pack", "exact.zip", "--yes"],
            }
            completed = type(
                "Completed", (), {"returncode": 4, "stdout": "paused", "stderr": ""}
            )()
            with patch.object(
                upgrade_bridge_bootstrap, "install", return_value=bridge
            ) as install_call, patch.object(
                upgrade_bundle.subprocess_util, "isolated_run", return_value=completed
            ) as run_call:
                code, payload = upgrade_bundle.run(
                    root / "bundle.pyz", root, hosts_stopped=True
                )
            self.assertEqual(code, 4)
            install_call.assert_called_once()
            run_call.assert_called_once()
            self.assertEqual(run_call.call_args.args[0], bridge["next_argv"])
            self.assertEqual(payload["feature_state"], "awaiting_memory_validation")
            self.assertEqual(payload["recovery"]["kind"], "continue_index_then_cleanup")
            self.assertTrue(payload["restart_required"])

    def test_bridge_checks_incoming_catalog_and_lint_before_replacing_old_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature, version="1.15.0", build_prefix="rehearsal",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            bundle = build_pack.build_upgrade_bundle(
                feature, artifacts, version="1.15.0", build_prefix="rehearsal",
                bundle_source=SCRIPTS / "upgrade_bundle.py",
            )
            target = root / "old project"
            state = target / ".wavefoundry"
            original = {
                ".wavefoundry/framework/VERSION": "1.9.8\n",
                ".wavefoundry/framework/scripts/docs_lint.py": "raise SystemExit('unrecognized arguments: --read-only')\n",
                "docs/prompts/index.md": "| Shortcut | Purpose | Doc |\n| --- | --- | --- |\n"
                                        "| Guru | Ask | docs/agents/guru.md |\n"
                                        "| Investigate | Ask | docs/agents/investigator.md |\n",
            }
            for name, body in original.items():
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(body.encode())

            def check(*args):
                result = subprocess.run(
                    [sys.executable, "-I", str(bundle), "--root", str(target), "--confirm-hosts-stopped", *args],
                    capture_output=True, text=True, timeout=60,
                )
                payload = json.loads(result.stdout.splitlines()[-1])
                self.assertNotEqual(result.returncode, 0, payload)
                self.assertFalse(payload["restart_required"])
                self.assertFalse((state / "upgrade-in-progress.json").exists())
                self.assertFalse((state / "upgrade-assets").exists())
                self.assertFalse(list(state.glob("framework.*")))
                self.assertFalse(list(state.glob("bridge-stage-*")))
                observed = {f.relative_to(target).as_posix(): f.read_bytes()
                            for folder in (state / "framework", target / "docs")
                            for f in folder.rglob("*") if f.is_file()}
                if (target / "README.md").is_file():
                    observed["README.md"] = (target / "README.md").read_bytes()
                self.assertEqual(observed, {name: body.encode() for name, body in original.items()})
                return payload

            self.assertEqual(check("--dry-run")["feature_state"], "preview_refused")
            failure = check()
            self.assertEqual(failure["code"], "bridge_preflight_failed")
            self.assertIn("docs/prompts/index.md", failure["message"])
            self.assertIn("same verified ZIP", failure["message"])
            (target / "docs/prompts/index.md").unlink()
            del original["docs/prompts/index.md"]
            original["docs/agents/sample.md"] = "# Missing role metadata\n"
            path = target / "docs/agents/sample.md"
            path.parent.mkdir()
            path.write_bytes(original["docs/agents/sample.md"].encode())
            self.assertEqual(check("--dry-run")["feature_state"], "preview_refused")
            failure = check()
            self.assertIn("docs_preflight_failed", failure["message"])
            self.assertIn("docs/agents/sample.md", failure["message"])

            path.unlink()
            del original["docs/agents/sample.md"]
            original["README.md"] = "Use the pre-implementation review gate.\n"
            (target / "README.md").write_bytes(original["README.md"].encode())
            self.assertIn("README.md", check("--dry-run")["stderr"])
            self.assertIn("README.md", check()["message"])

    def test_interruption_after_bridge_swap_preserves_evidence_without_blind_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root, interrupt_after_swap=True)
            options = dict(version="1.15.0", build_prefix="rehearsal")
            artifacts = build_pack.build_protocol_bridge_artifacts(feature, **options)
            bundle = build_pack.build_upgrade_bundle(feature, artifacts, **options)
            target = root / "old"
            framework = target / ".wavefoundry/framework"
            framework.mkdir(parents=True)
            (framework / "VERSION").write_bytes(b"1.9.8\n")
            result = subprocess.run(
                [sys.executable, "-I", str(bundle), "--root", str(target), "--confirm-hosts-stopped"],
                capture_output=True, text=True, timeout=60,
            )
            payload = json.loads(result.stdout.splitlines()[-1])
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(payload["bridge_state"], "bridge_installed")
            self.assertTrue(payload["restart_required"])
            self.assertEqual(payload["recovery"]["kind"], "upgrade_recovery_unavailable")
            self.assertNotIn("argv", payload["recovery"])
            self.assertEqual((target / "local-change").read_bytes(), b"preserve")
            self.assertEqual((Path(payload["rollback"]) / "VERSION").read_bytes(), b"1.9.8\n")
            self.assertTrue((framework / "BRIDGE-ROLLBACK.json").is_file())

    def test_real_bundle_crosses_bridge_and_invokes_installed_feature_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature, version="1.15.0", build_prefix="rehearsal",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            bundle = build_pack.build_upgrade_bundle(
                feature, artifacts, version="1.15.0", build_prefix="rehearsal",
                bundle_source=SCRIPTS / "upgrade_bundle.py",
            )
            target = root / "tagged 1.8 fixture"
            framework = target / ".wavefoundry/framework"
            framework.mkdir(parents=True)
            (framework / "VERSION").write_text("1.8.0\n", encoding="utf-8")
            completed = subprocess.run(
                [
                    sys.executable,
                    str(bundle),
                    "--root",
                    str(target),
                    "--confirm-hosts-stopped",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=60,
                check=False,
            )
            payload = json.loads(completed.stdout.splitlines()[-1])
            self.assertEqual(payload["bridge_state"], "bridge_installed")
            self.assertEqual(payload["source_version"], "1.8.0")
            self.assertEqual(payload["target_version"], "1.15.0")
            # The real feature hop must checkpoint even a never-indexed OLD
            # framework before its new setup can create schema7. This fixture
            # proves bridge dispatch plus that restart boundary, not completed
            # product publication (the target remains deliberately minimal).
            self.assertEqual(payload["feature_exit_code"], 3)
            self.assertIn("--confirm-hosts-stopped", payload["recovery"]["argv"], payload)
            self.assertEqual(payload["recovery"]["argv"][1], str(framework.resolve() / "scripts/upgrade_wavefoundry.py"))
            self.assertTrue(payload["restart_required"])
            index = target / ".wavefoundry/index"
            receipt = json.loads((index / "sqlite-migration.json").read_text("utf-8"))
            self.assertEqual(receipt["state"], "restart_required")
            self.assertEqual(receipt["reason"], "existing_framework_without_index")
            for owned in (index_paths.index_database_path(index),
                          index_paths.legacy_index_database_path(index)):
                self.assertFalse(owned.exists(), owned)
            self.assertTrue((target / ".wavefoundry/upgrade-in-progress.json").is_file())
            self.assertTrue((framework / "UPGRADE-PROTOCOL.json").is_file())
            retained = target / ".wavefoundry/upgrade-assets" / feature.name
            with zipfile.ZipFile(feature, "r") as package:
                feature_payload = package.read("upgrade/payload/" + feature.name)
            self.assertEqual(retained.read_bytes(), feature_payload)

    # Change 24bn7: the documented direct entry of the release zip,
    # ``python3 <zip> --root <repo> --confirm-hosts-stopped``, must resolve the
    # framework modules its entry code imports inside functions from the zip's own
    # scripts. The feature runner is a stub built into the feature zip, so the
    # selection hashes match and the run stops at the bridge's next step.
    _STUB_RUNNER = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "root = Path(sys.argv[sys.argv.index('--root') + 1])\n"
        "(root / 'stub-next-argv.json').write_text(json.dumps(sys.argv[1:]), encoding='utf-8')\n"
        "raise SystemExit(0)\n"
    )
    _PROBE_IMPORT = (
        "    import contained_files\n"
        "    import index_paths as _probe_24bn7\n"
        "    if '.zip' not in _probe_24bn7.__file__:\n"
        "        raise AssertionError('probe import did not resolve from the zip: ' + _probe_24bn7.__file__)\n"
    )

    def _stub_feature(self, root: Path) -> Path:
        fw = root / ".wavefoundry/framework"
        (fw / "scripts").mkdir(parents=True)
        for source in framework_source_files(include_aliases=True):
            target = fw / "scripts" / source.relative_to(SCRIPTS)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        (fw / "scripts" / "upgrade_wavefoundry.py").write_text(self._STUB_RUNNER, encoding="utf-8")
        (fw / "VERSION").write_text("1.52.0+test\n", encoding="utf-8")
        return build_pack.build_zip(
            root, "1.52.0", "test", framework_dir=fw, write_version=False,
            update_manifest=False, inject_install_templates=False,
        )

    def _direct_entry_zips(self, base: Path, bundle_source: Path) -> dict[str, Path]:
        import model_bundle
        source = base / "source"; source.mkdir()
        feature = self._stub_feature(source)
        artifacts = build_pack.build_protocol_bridge_artifacts(
            feature, version="1.52.0", build_prefix="direct",
            bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
        )
        plain = build_pack.build_upgrade_bundle(
            feature, artifacts, version="1.52.0", build_prefix="direct",
            bundle_source=bundle_source,
        )
        companion = base / model_bundle.bundle_name()
        with zipfile.ZipFile(companion, "w") as archive:
            archive.writestr("placeholder.txt", "companion stand-in")
        with patch.object(model_bundle, "verify_bundle_archive", return_value=None):
            combined = build_pack.build_embedded_package(plain, companion)
        return {"plain": plain, "with-models": combined}

    def _run_direct_entry(self, base: Path, bundle: Path, label: str, *, with_cleanup_runner=False) -> tuple[subprocess.CompletedProcess, Path]:
        target = base / f"target {label}"
        framework = target / ".wavefoundry/framework"
        framework.mkdir(parents=True)
        (framework / "VERSION").write_text("1.51.0+q5hc\n", encoding="utf-8")
        (framework / "UPGRADE-PROTOCOL.json").write_text(
            json.dumps({"upgrade_protocol_version": 2}) + "\n", encoding="utf-8")
        if with_cleanup_runner:
            shutil.copytree(SCRIPTS, framework / "scripts",
                            ignore=shutil.ignore_patterns("tests", "__pycache__"))
            shutil.copytree(SCRIPTS.parent / "install", framework / "install")
            shutil.copytree(SCRIPTS.parent / "seeds", framework / "seeds")
        outside = base / f"cwd {label}"; outside.mkdir()
        completed = subprocess.run(
            [sys.executable, "-I", str(bundle), "--root", str(target), "--confirm-hosts-stopped"],
            cwd=str(outside), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=120, check=False,
        )
        return completed, target

    def _assert_direct_entry_reached_next_step(self, completed, target: Path, bundle: Path) -> None:
        self.assertNotIn("ModuleNotFoundError", completed.stderr)
        self.assertNotIn("upgrade_protocol_invalid", completed.stdout)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        payload = json.loads(completed.stdout.splitlines()[-1])
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["source_protocol"], 2)
        self.assertEqual(payload["target_version"], "1.52.0")
        recorded = json.loads((target / "stub-next-argv.json").read_text("utf-8"))
        resolved = target.resolve()
        self.assertEqual(recorded[recorded.index("--root") + 1], str(resolved))
        pack = Path(recorded[recorded.index("--pack") + 1])
        self.assertEqual(pack.parent, resolved / ".wavefoundry/upgrade-assets")
        self.assertEqual(
            recorded[recorded.index("--expected-pack-sha256") + 1],
            upgrade_bridge_bootstrap._sha256(bundle),
        )
        self.assertEqual(recorded[-1], "--yes")
        self.assertNotIn("--dry-run", recorded)
        # The retained source was owned by the run and cleaned after exit 0.
        self.assertFalse(pack.exists())
        self.assertEqual((target / ".wavefoundry/framework/VERSION").read_text("utf-8"), "1.51.0+q5hc\n")

    def test_incoming_zip_preview_and_retained_render_retries(self):
        import venv
        from test_spec_tool_permissions import isolate_host_policy
        from wf_server.upgrade_handlers import wf_upgrade_status_response

        isolate_host_policy(self)
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        venv.EnvBuilder(system_site_packages=True, symlinks=os.name != "nt").create(base / "venv")
        self.enterContext(patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(base / "venv")}))
        feature = self._feature(base, render_fixture=True)
        artifacts = build_pack.build_protocol_bridge_artifacts(feature, version="1.15.0", build_prefix="test")
        bundle = build_pack.build_upgrade_bundle(feature, artifacts, version="1.15.0", build_prefix="test")
        catalog = ("| Shortcut | Purpose | Source | Owner |\n| --- | --- | --- | --- |\n"
                   "| **Guru** / Local | Explain | `docs/agents/guru.md` · `/wf-guru` | Project |\n")
        expected = catalog.replace("Guru", "Investigate").replace("agents/guru", "agents/investigator").replace(
            "wf-guru", "wf-investigate")
        scratch = base / "scratch"
        scratch.mkdir()

        def invoke(*argv):
            result = subprocess.run(argv, cwd=target, text=True, capture_output=True, timeout=90,
                                    env={**os.environ, "TMPDIR": str(scratch), "TEMP": str(scratch)})
            self.assertFalse(list(scratch.glob("wf-incoming-runner-*")))
            return result

        for cut in ("ambiguous", "before", "after"):
            with self.subTest(cut=cut):
                target = base / f"operator's {cut} project"
                fw = target / ".wavefoundry/framework"
                (fw / "scripts").mkdir(parents=True)
                shutil.copy2(SCRIPTS / "index_compatibility.py", fw / "scripts")
                (fw / "VERSION").write_text("1.14.0+old")
                (fw / "UPGRADE-PROTOCOL.json").write_text(json.dumps({"upgrade_protocol_version": 2}))
                (fw / "MANIFEST").write_text("obsolete.txt\n")
                (fw / "obsolete.txt").write_text("old")
                index = target / "docs/prompts/index.md"
                index.parent.mkdir(parents=True)
                original = catalog.replace("agents/guru", "agents/local") if cut == "ambiguous" else catalog
                index.write_text(original, encoding="utf-8")
                command = [sys.executable, "-I", str(bundle), "--root", "."]
                for flags in ([], ["--dry-run"]):
                    denied = invoke(*command, *flags)
                    self.assertEqual(denied.returncode, 2)
                    self.assertIn("host_quiescence_required", denied.stdout)
                command.append("--confirm-hosts-stopped")
                before = {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}
                preview = invoke(*command, "--dry-run")
                report = json.loads(preview.stdout)
                self.assertTrue(report["dry_run"])
                self.assertFalse(report["restart_required"])
                self.assertEqual(report["feature_exit_code"], preview.returncode)
                logs = {target / rel for rel in report["preview_logs"]}
                self.assertTrue(all(p.name.endswith(".preview.log") and p.parent == target / ".wavefoundry/logs"
                                    for p in logs))
                self.assertEqual(before, {p: p.read_bytes() for p in target.rglob("*")
                                          if p.is_file() and p not in logs})
                self.assertNotIn("argv", report["recovery"])
                for stale in ("wf-incoming-runner-", "preview.zip", "primary_phase_complete",
                              "cleanup_complete", "zip_applied", "--update-index", "wf_upgrade("):
                    self.assertNotIn(stale, preview.stdout)
                self.assertEqual(index.read_text(encoding="utf-8"), original)
                self.assertEqual((fw / "VERSION").read_text(), "1.14.0+old")
                lock = target / ".wavefoundry/upgrade-in-progress.json"
                self.assertFalse(lock.exists())
                if cut == "ambiguous":
                    self.assertNotEqual(preview.returncode, 0, report)
                    self.assertEqual(report["feature_state"], "preview_refused")
                    self.assertIn("docs/prompts/index.md", report["stderr"])
                    denied = invoke(*command)
                    self.assertNotEqual(denied.returncode, 0)
                    self.assertEqual(index.read_text(encoding="utf-8"), original)
                    self.assertFalse(lock.exists())
                    continue
                self.assertEqual(preview.returncode, 0, report)
                self.assertEqual(report["feature_state"], "preview")
                self.assertIn("checksum", report["recovery"]["instruction"])
                self.assertIn("cannot verify write access", report["stdout"])
                if cut == "before":
                    # Apply must recheck ownership even after a successful preview.
                    changed = original.replace("agents/guru", "agents/local")
                    index.write_text(changed, encoding="utf-8")
                    refused = invoke(*command)
                    self.assertNotEqual(refused.returncode, 0)
                    self.assertIn("docs/prompts/index.md", refused.stdout)
                    self.assertEqual(index.read_text(encoding="utf-8"), changed)
                    self.assertEqual((fw / "VERSION").read_text(), "1.14.0+old")
                    self.assertFalse(lock.exists())
                    index.write_text(original, encoding="utf-8")
                (target / cut).touch()
                failure = invoke(*command)
                report = json.loads(failure.stdout)
                self.assertEqual(failure.returncode, 2, report)
                self.assertEqual(report["feature_state"], "failed:surface_rendering", report)
                self.assertEqual(index.read_text(encoding="utf-8"), expected if cut == "after" else catalog)
                recovery = report["recovery"]
                self.assertIn("argv", recovery, report)
                self.assertNotIn("wf-incoming-runner-", failure.stdout)
                self.assertNotIn("WF_RENDER_RECOVERY=", failure.stdout)
                self.assertNotIn("re-run the full upgrade", failure.stdout)
                retry = recovery["argv"]
                self.assertIn("--confirm-hosts-stopped", retry)
                self.assertEqual(retry[1], str(fw / "scripts/upgrade_wavefoundry.py"))
                state = lock.read_bytes()
                self.assertEqual(retry[retry.index("--pack") + 1], json.loads(state)["zip_path"])
                status = json.loads(invoke(*retry[:4], "--status").stdout)
                for response in (status, wf_upgrade_status_response(target)["data"]):
                    self.assertEqual(response["guidance"], recovery["instruction"])
                    self.assertEqual(response["action_required"]["command_argv"], retry)
                self.assertEqual(invoke(*command).returncode, 2)
                self.assertEqual(lock.read_bytes(), state)
                (target / cut).unlink()
                resumed = invoke(*retry)
                self.assertEqual(resumed.returncode, 0, resumed.stderr + resumed.stdout[-1500:])
                self.assertIn("skipping re-extract", resumed.stdout)
                self.assertNotIn("Verified private pack retained", resumed.stdout)
                self.assertFalse(lock.exists())
                self.assertFalse((target / ".wavefoundry/upgrade-manifest-old.json").exists())
                self.assertFalse(Path(json.loads(state)["zip_path"]).exists())
                self.assertEqual((fw / "VERSION").read_text().strip(), "1.15.0+test")
                self.assertFalse((fw / "obsolete.txt").exists())
                self.assertEqual(index.read_text(encoding="utf-8"), expected)

    def test_protocol_two_entry_reports_observed_cleanup_without_a_second_command(self):
        from test_spec_tool_permissions import isolate_host_policy
        isolate_host_policy(self)
        # Exercise the packaged entry and actual terminal child. The feature
        # stand-in supplies only the already-published primary checkpoint.
        primary = """from pathlib import Path
import sys
root = Path(sys.argv[sys.argv.index('--root') + 1])
sys.path.insert(0, str(root / '.wavefoundry/framework/scripts'))
import upgrade_lib
import upgrade_wavefoundry as upgrade
upgrade_lib.write_upgrade_lock(root, '1.51.0', '1.52.0')
upgrade._record_index_publication_outcome(root, True)
assert upgrade._auto_cleanup_ready(root, False)
sys.exit(upgrade._run_auto_cleanup(root))
"""
        with tempfile.TemporaryDirectory() as directory, patch.object(self, "_STUB_RUNNER", primary):
            base = Path(directory)
            bundle = self._direct_entry_zips(base, SCRIPTS / "upgrade_bundle.py")["plain"]
            completed, target = self._run_direct_entry(base, bundle, "cleanup", with_cleanup_runner=True)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(completed.stdout.splitlines()[-1])
            self.assertEqual(report["feature_state"], "cleanup_complete", report)
            self.assertIn("Cleanup is complete", report["recovery"]["instruction"])
            self.assertNotIn("wf_upgrade(phase='cleanup')", report["recovery"]["instruction"])
            self.assertFalse((target / ".wavefoundry/upgrade-in-progress.json").exists())

    def test_direct_zip_entry_resolves_framework_imports_from_the_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            zips = self._direct_entry_zips(base, SCRIPTS / "upgrade_bundle.py")
            for label, bundle in zips.items():
                with self.subTest(zip=label):
                    with zipfile.ZipFile(bundle) as archive:
                        top_level = {name for name in archive.namelist() if "/" not in name}
                    self.assertEqual(top_level, {"__main__.py"})
                    completed, target = self._run_direct_entry(base, bundle, label)
                    self._assert_direct_entry_reached_next_step(completed, target, bundle)

    def test_direct_zip_scripts_entry_follows_the_zip_root_and_skips_non_zips(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            bundle = base / "bundle.zip"
            with zipfile.ZipFile(bundle, "w") as archive:
                archive.writestr("__main__.py", "")
            plain_file = base / "upgrade_bundle.py"
            plain_file.write_text("", encoding="utf-8")
            expected = os.path.join(str(bundle), ".wavefoundry", "framework", "scripts")
            with patch.object(sys, "path", [str(bundle), "/stdlib", "/site"]):
                upgrade_bundle._add_bundle_scripts_path(bundle)
                upgrade_bundle._add_bundle_scripts_path(bundle)
                self.assertEqual(sys.path, [str(bundle), expected, "/stdlib", "/site"])
            with patch.object(sys, "path", [str(plain_file), "/stdlib"]):
                upgrade_bundle._add_bundle_scripts_path(plain_file)
                self.assertEqual(sys.path, [str(plain_file), "/stdlib"])

    def test_direct_zip_entry_resolves_a_future_function_level_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            copied = base / "bundle-source"; copied.mkdir()
            shutil.copy2(SCRIPTS / "upgrade_bundle.py", copied / "upgrade_bundle.py")
            text = (SCRIPTS / "embedded_model_bundle.py").read_text("utf-8")
            marker = "    import contained_files\n    directory = contained_files.ensure_contained_dir("
            self.assertIn(marker, text)
            text = text.replace(marker, self._PROBE_IMPORT + "    directory = contained_files.ensure_contained_dir(", 1)
            (copied / "embedded_model_bundle.py").write_text(text, encoding="utf-8")
            zips = self._direct_entry_zips(base, copied / "upgrade_bundle.py")
            for label, bundle in zips.items():
                with self.subTest(zip=label):
                    with zipfile.ZipFile(bundle) as archive:
                        self.assertIn("_probe_24bn7", archive.read("upgrade/embedded_model_bundle.py").decode("utf-8"))
                    completed, target = self._run_direct_entry(base, bundle, label)
                    self._assert_direct_entry_reached_next_step(completed, target, bundle)

    def test_real_builder_emits_framework_only_bridge_and_verified_bootstrap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature,
                version="1.15.0",
                build_prefix="test",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            self.assertNotEqual(artifacts["bridge"], feature)
            selection = json.loads(artifacts["selection"].read_text("utf-8"))
            self.assertNotEqual(selection["bridge_build_id"], "test")
            self.assertEqual(selection["minimum_source_version"], "1.8.0")
            self.assertEqual(selection["supported_source_protocol"], 1)
            self.assertEqual(selection["feature_release_version"], "1.15.0")
            with zipfile.ZipFile(artifacts["bridge"], "r") as archive:
                names = archive.namelist()
                self.assertTrue(names)
                self.assertTrue(all(name.startswith(".wavefoundry/framework/") for name in names))
                self.assertNotIn("install-wavefoundry.md", names)
                self.assertEqual(
                    archive.read(".wavefoundry/framework/VERSION"),
                    b"protocol-bridge-2\n",
                )

            target = root / "target with spaces"
            current = target / ".wavefoundry/framework"
            current.mkdir(parents=True)
            (current / "old.txt").write_text("old\n", encoding="utf-8")
            (current / "VERSION").write_text("1.8.0\n", encoding="utf-8")
            result = upgrade_bridge_bootstrap.install(
                target,
                artifacts["selection"],
                hosts_stopped=True,
            )
            self.assertEqual(result["status"], "bridge_installed")
            self.assertEqual(result["source_version"], "1.8.0")
            self.assertTrue((current / "UPGRADE-PROTOCOL.json").is_file())
            self.assertTrue(Path(result["rollback"]).joinpath("old.txt").is_file())
            self.assertIn("--pack", result["next_command"])
            self.assertIn("--expected-pack-sha256", result["next_argv"])
            self.assertIn("--yes", result["next_argv"])
            self.assertTrue(Path(result["feature_archive"]).is_file())
            if sys.platform != "win32":
                self.assertEqual(shlex.split(result["next_command"]), result["next_argv"])
            self.assertEqual((current / "VERSION").read_text("utf-8"), "1.8.0\n")
            rollback_record = json.loads((current / "BRIDGE-ROLLBACK.json").read_text("utf-8"))
            self.assertTrue(rollback_record["hosts_stopped_confirmed"])

    def test_bridge_rejects_wrong_or_already_upgraded_source_before_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature, version="1.15.0", build_prefix="identity",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            for installed, protocol, message in (
                ("1.7.9", None, "at least 1.8.0"),
                ("9.9.9", None, "feature release must advance the source"),
                ("1.14.0", 2, "already uses protocol 2"),
            ):
                with self.subTest(installed=installed, protocol=protocol):
                    target = root / f"target-{installed}-{protocol}"
                    current = target / ".wavefoundry/framework"
                    current.mkdir(parents=True)
                    (current / "VERSION").write_text(installed + "\n", encoding="utf-8")
                    if protocol is not None:
                        (current / "UPGRADE-PROTOCOL.json").write_text(
                            json.dumps({"upgrade_protocol_version": protocol}), encoding="utf-8"
                        )
                    with patch.object(
                        tempfile, "mkdtemp",
                        side_effect=AssertionError("identity rejection must precede staging"),
                    ), self.assertRaisesRegex(upgrade_bridge_bootstrap.BridgeError, message):
                        upgrade_bridge_bootstrap.install(
                            target, artifacts["selection"], hosts_stopped=True
                        )
                    self.assertEqual((current / "VERSION").read_text("utf-8"), installed + "\n")

    def test_bridge_build_id_is_a_bounded_identifier_before_staging(self):
        invalid = (
            "../escape",
            r"..\escape",
            ".",
            "..",
            "/absolute",
            "C:drive",
            "unicode-\N{SNOWMAN}",
            "control\nvalue",
            "a" * 129,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature,
                version="1.15.0",
                build_prefix="build-id",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            original = json.loads(artifacts["selection"].read_text(encoding="utf-8"))
            valid = dict(original, bridge_build_id="bridge_1.15-test")
            valid_path = artifacts["selection"].with_name("valid-selection.json")
            valid_path.write_text(json.dumps(valid), encoding="utf-8")
            self.assertEqual(
                upgrade_bridge_bootstrap._load_selection(valid_path)["bridge_build_id"],
                "bridge_1.15-test",
            )
            target = root / "target"
            current = target / ".wavefoundry/framework"
            current.mkdir(parents=True)
            (current / "VERSION").write_text("1.14.0\n", encoding="utf-8")
            for index, value in enumerate(invalid):
                with self.subTest(value=value):
                    selection = dict(original, bridge_build_id=value)
                    selection_path = artifacts["selection"].with_name(
                        f"invalid-selection-{index}.json"
                    )
                    selection_path.write_text(json.dumps(selection), encoding="utf-8")
                    with patch.object(
                        upgrade_bridge_bootstrap.tempfile,
                        "mkdtemp",
                        side_effect=AssertionError("invalid build id must precede staging"),
                    ), self.assertRaisesRegex(
                        upgrade_bridge_bootstrap.BridgeError,
                        "bridge_build_id must be a bounded ASCII identifier",
                    ):
                        upgrade_bridge_bootstrap.install(
                            target, selection_path, hosts_stopped=True
                        )
                    self.assertEqual(
                        (current / "VERSION").read_text(encoding="utf-8"),
                        "1.14.0\n",
                    )
                    self.assertFalse(any(
                        path.name.startswith("framework.rollback-")
                        for path in (target / ".wavefoundry").iterdir()
                    ))

    def test_windows_busy_lock_probe_preserves_existing_carrier_bytes(self):
        def refuse(_fd, _mode, _length):
            raise OSError("busy")

        fake_msvcrt = types.SimpleNamespace(
            LK_NBLCK=1,
            LK_UNLCK=2,
            locking=refuse,
        )
        with tempfile.TemporaryDirectory() as tmp:
            for offset in (0, upgrade_bridge_bootstrap.LIFECYCLE_OFFSET):
                with self.subTest(offset=offset):
                    carrier = Path(tmp) / f"lock-{offset}.bin"
                    before = b"active-owner-metadata\n"
                    carrier.write_bytes(before)
                    lock = upgrade_bridge_bootstrap._StrictLock(
                        carrier, offset, style="flock"
                    )
                    with patch.object(
                        upgrade_bridge_bootstrap.os, "name", "nt"
                    ), patch.dict(sys.modules, {"msvcrt": fake_msvcrt}):
                        with self.assertRaisesRegex(
                            upgrade_bridge_bootstrap.BridgeError,
                            "cannot acquire strict lock",
                        ):
                            lock.__enter__()
                    self.assertEqual(carrier.read_bytes(), before)

    def test_dashboard_lock_refusal_names_service_pid_and_stop_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            carrier = root / ".wavefoundry/locks/dashboard-server.lock"
            carrier.parent.mkdir(parents=True)
            carrier.write_text(json.dumps({"pid": 27688}), encoding="utf-8")
            hint = upgrade_bridge_bootstrap._lock_owner_hint(carrier)
            self.assertIn("Wavefoundry dashboard", hint)
            self.assertIn("pid 27688", hint)
            self.assertIn("wf_stop_dashboard()", hint)
            self.assertIn(str(root), hint)

    @unittest.skipIf(sys.platform == "win32", "POSIX lock styles use fcntl")
    def test_bridge_uses_product_lock_styles(self):
        import fcntl

        with tempfile.TemporaryDirectory() as tmp:
            record = upgrade_bridge_bootstrap._StrictLock(
                Path(tmp) / "record.lock", 17, style="record"
            )
            flock = upgrade_bridge_bootstrap._StrictLock(
                Path(tmp) / "flock.lock", 0, style="flock"
            )
            with patch.object(fcntl, "lockf", wraps=fcntl.lockf) as lockf_call, \
                 patch.object(fcntl, "flock", wraps=fcntl.flock) as flock_call:
                with record:
                    self.assertTrue(lockf_call.called)
                    self.assertFalse(flock_call.called)
                lockf_call.reset_mock()
                flock_call.reset_mock()
                with flock:
                    self.assertTrue(flock_call.called)
                    self.assertFalse(lockf_call.called)

    @unittest.skipIf(sys.platform == "win32", "POSIX symlink fixture")
    def test_bridge_carrier_open_retries_spurious_enoent_in_every_form(self):
        # Delivery finding DEL-F2: macOS can return ENOENT to the loser of a
        # concurrent O_CREAT by dir_fd (reproduced); every carrier-open form
        # retries it, the full-path form defensively. One retry succeeds.
        real_open = os.open
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cases = [
                ("boundary", base / ".wavefoundry" / "locks" / "a.lock", "posix"),
                ("no-boundary", base / "scratch" / "b.lock", "posix"),
                ("windows-full-path", base / "win" / "c.lock", "nt"),
            ]
            for label, path, name in cases:
                with self.subTest(label=label):
                    failures = {"left": 1}

                    def flaky_open(target, flags, *args, **kwargs):
                        if flags & os.O_CREAT and failures["left"]:
                            failures["left"] -= 1
                            raise FileNotFoundError(errno.ENOENT, "spurious", target)
                        return real_open(target, flags, *args, **kwargs)

                    with patch.object(
                        upgrade_bridge_bootstrap.os, "open", side_effect=flaky_open
                    ), patch.object(upgrade_bridge_bootstrap.os, "name", name):
                        upgrade_bridge_bootstrap._open_strict_carrier(path).close()
                        self.assertEqual(failures["left"], 0)
                        self.assertTrue(path.is_file())
                        failures["left"] = upgrade_bridge_bootstrap._OPEN_ATTEMPTS
                        with self.assertRaises(FileNotFoundError):
                            upgrade_bridge_bootstrap._open_strict_carrier(
                                path.with_name("gone.lock")
                            )
            with self.assertRaisesRegex(OSError, "contains a .. component below .wavefoundry"):
                upgrade_bridge_bootstrap._open_strict_carrier(
                    Path(os.path.join(tmp, ".wavefoundry", "locks", "..", "x.lock"))
                )

    def test_bridge_refuses_symlinked_lock_paths_and_creates_nothing_outside(self):
        # Wave 1z8ot (1z8oq): the bridge followed a committed link at a lock
        # carrier or a directory above it and locked files outside the repository.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            outside = base / "outside"
            outside.mkdir()
            victim = outside / "victim.txt"
            victim.write_bytes(b"keep me\n")
            missing = outside / "created-through-link.lock"

            carrier_root = base / "carrier-link"
            (carrier_root / ".wavefoundry").mkdir(parents=True)
            lifecycle = carrier_root / upgrade_bridge_bootstrap.LIFECYCLE_LOCK
            for target in (victim, missing):
                with self.subTest(target=target.name):
                    lifecycle.symlink_to(target)
                    lock = upgrade_bridge_bootstrap._StrictLock(
                        lifecycle, upgrade_bridge_bootstrap.LIFECYCLE_OFFSET, style="record"
                    )
                    with self.assertRaises(upgrade_bridge_bootstrap.BridgeError):
                        lock.__enter__()
                    self.assertIsNone(lock.handle)
                    lifecycle.unlink()

            dir_root = base / "dir-link"
            (dir_root / ".wavefoundry").mkdir(parents=True)
            (dir_root / ".wavefoundry" / "locks").symlink_to(outside, target_is_directory=True)
            for rel in (
                upgrade_bridge_bootstrap.PUBLICATION_LOCK,
                upgrade_bridge_bootstrap.DASHBOARD_LOCK,
            ):
                with self.subTest(rel=str(rel)):
                    lock = upgrade_bridge_bootstrap._StrictLock(dir_root / rel, 0, style="flock")
                    with self.assertRaisesRegex(
                        upgrade_bridge_bootstrap.BridgeError, "real directory"
                    ):
                        lock.__enter__()

            state_root = base / "state-link"
            state_root.mkdir()
            (state_root / ".wavefoundry").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(upgrade_bridge_bootstrap.BridgeError):
                upgrade_bridge_bootstrap._StrictLock(
                    state_root / upgrade_bridge_bootstrap.PUBLICATION_LOCK, 0, style="flock"
                ).__enter__()

            self.assertEqual(sorted(p.name for p in outside.iterdir()), ["victim.txt"])
            self.assertEqual(victim.read_bytes(), b"keep me\n")

            # A link above .wavefoundry (the repository root) is not checked.
            real = base / "real-checkout"
            real.mkdir()
            linked = base / "linked-checkout"
            linked.symlink_to(real, target_is_directory=True)
            with upgrade_bridge_bootstrap._StrictLock(
                linked / upgrade_bridge_bootstrap.PUBLICATION_LOCK, 0, style="flock"
            ):
                pass
            self.assertTrue((real / upgrade_bridge_bootstrap.PUBLICATION_LOCK).is_file())

    def test_windows_bridge_refuses_junction_before_writing_carrier_byte(self):
        tags = {"locks": 0xA0000003, "cloud": 0x9000001A}
        calls = []
        fake_msvcrt = types.SimpleNamespace(
            LK_NBLCK=1, LK_UNLCK=2, locking=lambda fd, mode, n: calls.append(mode),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".wavefoundry" / "locks").mkdir(parents=True)
            (root / ".wavefoundry" / "cloud").mkdir()
            real_lstat = os.lstat

            def fake_lstat(path, *args, **kwargs):
                info = real_lstat(path, *args, **kwargs)
                tag = tags.get(os.path.basename(os.fspath(path)))
                if tag is not None:
                    return types.SimpleNamespace(st_mode=info.st_mode, st_reparse_tag=tag)
                return info

            with patch.object(upgrade_bridge_bootstrap.os, "name", "nt"), \
                 patch.object(upgrade_bridge_bootstrap.os, "lstat", side_effect=fake_lstat), \
                 patch.dict(sys.modules, {"msvcrt": fake_msvcrt}):
                with self.assertRaisesRegex(
                    upgrade_bridge_bootstrap.BridgeError, "symlink or junction"
                ):
                    upgrade_bridge_bootstrap._StrictLock(
                        root / upgrade_bridge_bootstrap.PUBLICATION_LOCK, 0, style="flock"
                    ).__enter__()
                self.assertEqual(calls, [])
                self.assertEqual(list((root / ".wavefoundry" / "locks").iterdir()), [])
                # A non-name-surrogate reparse point (OneDrive) is allowed.
                cloud = root / ".wavefoundry" / "cloud" / "x.lock"
                with upgrade_bridge_bootstrap._StrictLock(cloud, 0, style="flock"):
                    pass
            self.assertEqual(cloud.read_bytes(), b"\0")

    def test_bridge_lock_construction_matches_cross_platform_product_domains(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature, version="1.15.0", build_prefix="lock-census",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            target = root / "target"
            current = target / ".wavefoundry/framework"
            current.mkdir(parents=True)
            (current / "VERSION").write_text("1.14.0\n", encoding="utf-8")
            real_lock = upgrade_bridge_bootstrap._StrictLock
            observed = []

            def construct(path, offset, *, style):
                observed.append((Path(path).name, offset, style))
                return real_lock(path, offset, style=style)

            with patch.object(
                upgrade_bridge_bootstrap, "_StrictLock", side_effect=construct
            ):
                upgrade_bridge_bootstrap.install(
                    target, artifacts["selection"], hosts_stopped=True
                )
            self.assertEqual(
                observed,
                [
                    (
                        lifecycle_lock.LIFECYCLE_MUTATION_LOCK_REL.name,
                        lifecycle_lock.LIFECYCLE_MUTATION_LOCK_SENTINEL,
                        "record",
                    ),
                    (
                        review_evidence.PROJECT_STATE_PUBLICATION_LOCK_REL.name,
                        0,
                        "flock",
                    ),
                    (
                        dashboard_lib.DASHBOARD_SERVER_LOCK_NAME,
                        dashboard_lib._LOCK_BYTE_OFFSET,
                        "flock",
                    ),
                ],
            )

    def test_bridge_rejects_archive_swapped_at_lock_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature, version="1.15.0", build_prefix="swap",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            target = root / "target"
            current = target / ".wavefoundry/framework"
            current.mkdir(parents=True)
            (current / "VERSION").write_text("1.14.0\n", encoding="utf-8")
            original_enter = upgrade_bridge_bootstrap._StrictLock.__enter__
            swapped = False

            def enter(lock):
                nonlocal swapped
                value = original_enter(lock)
                if not swapped:
                    swapped = True
                    artifacts["bridge"].write_bytes(b"replacement")
                return value

            from unittest.mock import patch
            with patch.object(upgrade_bridge_bootstrap._StrictLock, "__enter__", enter):
                with self.assertRaisesRegex(upgrade_bridge_bootstrap.BridgeError, "hash mismatch"):
                    upgrade_bridge_bootstrap.install(
                        target, artifacts["selection"], hosts_stopped=True
                    )
            self.assertTrue((current / "VERSION").is_file())

    def test_full_install_ignores_preexisting_predictable_feature_stage_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature,
                version="1.15.0",
                build_prefix="exclusive-stage",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            target = root / "target"
            current = target / ".wavefoundry/framework"
            current.mkdir(parents=True)
            (current / "VERSION").write_text("1.14.0\n", encoding="utf-8")
            assets = target / ".wavefoundry/upgrade-assets"
            assets.mkdir()
            outside = root / "outside-sentinel.bin"
            before = b"outside-must-remain-unchanged"
            outside.write_bytes(before)
            predictable = assets / f".{feature.name}.tmp-{upgrade_bridge_bootstrap.os.getpid()}"
            try:
                predictable.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")

            result = upgrade_bridge_bootstrap.install(
                target, artifacts["selection"], hosts_stopped=True
            )

            retained = Path(result["feature_archive"])
            self.assertEqual(outside.read_bytes(), before)
            self.assertFalse(retained.is_symlink())
            self.assertTrue(retained.is_file())
            self.assertEqual(retained.resolve().parent, assets.resolve())
            self.assertEqual(retained.read_bytes(), feature.read_bytes())

    def test_bridge_rejects_symlinked_wavefoundry_state_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = self._feature(root)
            artifacts = build_pack.build_protocol_bridge_artifacts(
                feature, version="1.15.0", build_prefix="link",
                bootstrap_source=SCRIPTS / "upgrade_bridge_bootstrap.py",
            )
            target = root / "target"
            target.mkdir()
            outside = root / "outside"
            (outside / "framework").mkdir(parents=True)
            try:
                (target / ".wavefoundry").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(upgrade_bridge_bootstrap.BridgeError, "root_containment_failed"):
                upgrade_bridge_bootstrap.install(
                    target, artifacts["selection"], hosts_stopped=True
                )
            self.assertTrue((outside / "framework").is_dir())


class JournalIncomingRunnerTests(unittest.TestCase):
    """206is: real unchanged older runner, zip loader, extraction and dispatcher.

    This stops at the journal boundary rather than running setup/index phases.
    The runner file is copied before extraction and never rewritten or mocked.
    """

    TRIGGER = "EXTENSION_JOURNAL_PRE_MIGRATION_TRIGGER"
    NAMES = ("c6_dependency", "c6_package", "c6_package.child", "c6_package.new_child", "mcp_tool_extensions")

    def setUp(self):
        import importlib.util

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / "target"
        self.root.mkdir()
        self.old = self.base / "old-scripts"
        self.old.mkdir()
        self.incoming = self.root / ".wavefoundry/framework/scripts"
        self.incoming.mkdir(parents=True)
        self.saved_path = list(sys.path)
        self.saved_modules = {name: sys.modules.get(name) for name in self.NAMES}
        self.addCleanup(self._restore_host)
        runner_path = self.old / "upgrade_wavefoundry.py"
        runner_path.write_bytes((SCRIPTS / "upgrade_wavefoundry.py").read_bytes())
        spec = importlib.util.spec_from_file_location("_c6_older_runner", runner_path)
        self.runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.runner)
        self.assertEqual(Path(self.runner.__file__).parent, self.old)
        (self.root / "docs/agents/journals").mkdir(parents=True)
        (self.root / "docs/agents/journals/note.md").write_bytes(b"operator note\x00")
        (self.root / ".wavefoundry/upgrade-in-progress.json").write_text('{"review_sidecar_cleanup": {}}')
        # Import genuine old-tree dependencies before the incoming extraction.
        # The disk copies also make a wrong sys.path order observable after purge.
        (self.old / "c6_dependency.py").write_text("VALUE = 'old-on-disk'\n")
        (self.old / "mcp_tool_extensions.py").write_text("VALUE = 'old-declaration'\n")
        (self.old / "c6_package").mkdir()
        (self.old / "c6_package/__init__.py").write_text("VALUE = 'old-on-disk'\n")
        (self.old / "c6_package/child.py").write_text("VALUE = 'old-on-disk'\n")
        (self.old / "c6_package/new_child.py").write_text("VALUE = 'old-on-disk'\n")
        sys.path.insert(0, str(self.old))
        sys.path.append(str(self.incoming))
        for name in self.NAMES:
            sys.modules.pop(name, None)
        import importlib

        self.cached = {name: importlib.import_module(name) for name in self.NAMES
                       if name != "c6_package.new_child"}
        for name, module in self.cached.items():
            self.assertTrue(Path(module.__file__).is_relative_to(self.old), name)
        self.before_path = list(sys.path)
        self.package = self.base / "incoming.zip"

    def _restore_host(self):
        sys.path[:] = self.saved_path
        for name, module in self.saved_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    def _pack(self, *, fail="", dataclass=False):
        import re

        declaration = (SCRIPTS / "mcp_tool_extensions.py").read_text(encoding="utf-8")
        for name, value in (
            ("EXTENSION_HELPER_MODULES", ("acme_journal_hooks",)),
            ("EXTENSION_JOURNAL_PRE_MIGRATION_HOOK", "acme_journal_hooks:prepare"),
            (self.TRIGGER, "journals_present"),
        ):
            declaration, count = re.subn(
                rf"(?m)^({name}(?:[ \t]*:[^=\n]*)?[ \t]*=[ \t]*)[^\n]*$",
                lambda match, value=value: match.group(1) + repr(value), declaration,
            )
            self.assertEqual(count, 1)
        declaration += (
            "\nimport c6_dependency\nimport c6_package.child\n"
            "assert c6_dependency.VALUE == 'incoming', 'declaration got old dependency'\n"
            "assert c6_package.child.VALUE == 'incoming-child', 'declaration got old child'\n"
        )
        hook = (
            "from pathlib import Path\nimport c6_dependency\nimport c6_package.child\n"
            "assert c6_dependency.VALUE == 'incoming', 'hook import got old dependency'\n"
            "assert c6_package.child.VALUE == 'incoming-child', 'hook import got old child'\n"
            "def prepare(root):\n"
            "    import c6_dependency\n    import c6_package.new_child\n"
            "    assert c6_dependency.VALUE == 'incoming', 'hook call got old dependency'\n"
            "    assert c6_package.new_child.VALUE == 'incoming-new', 'hook call got old descendant'\n"
            "    root = Path(root)\n"
            "    with (root / 'invocations.txt').open('a') as stream:\n        stream.write('called\\n')\n"
            "    effect = root / 'idempotent-effect.txt'\n"
            "    if not effect.exists():\n        effect.write_text('once')\n"
        )
        if dataclass:
            # 241l1: postponed annotations plus @dataclass make dataclasses
            # look the class's module up in sys.modules while it executes.
            hook = (
                "from __future__ import annotations\nfrom dataclasses import dataclass\n" + hook
                + "\n@dataclass\nclass Entry:\n    path: Path\n    count: int = 0\n"
                "ENTRY = Entry(Path('journal.md'))\n"
            )
        if fail == "import":
            hook += "\nraise RuntimeError('secret-import-' + str(Path(__file__)))\n"
        elif fail == "call":
            hook += "    raise RuntimeError('secret-call-' + str(root))\n"
        overrides = {
            "mcp_tool_extensions.py": declaration,
            "acme_journal_hooks.py": hook,
            "c6_dependency.py": "VALUE = 'incoming'\n",
            "c6_package/__init__.py": "VALUE = 'incoming-package'\n",
            "c6_package/child.py": "VALUE = 'incoming-child'\n",
            "c6_package/new_child.py": "VALUE = 'incoming-new'\n",
        }
        with zipfile.ZipFile(self.package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for source in framework_source_files(include_aliases=True):
                rel = source.relative_to(SCRIPTS).as_posix()
                if rel not in overrides:
                    archive.writestr(".wavefoundry/framework/scripts/" + rel, source.read_bytes())
            for rel, source in overrides.items():
                archive.writestr(".wavefoundry/framework/scripts/" + rel, source)

    def _dispatch(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            extension = self.runner._load_extension_module(self.package)
            self.assertIsNotNone(extension, "the actual older-runner archive loader must load the extension")
            with zipfile.ZipFile(self.package) as archive:
                self.runner._extract_feature_members(archive, self.root)
            self.assertEqual((self.incoming / "upgrade_wavefoundry.py").read_bytes(), (SCRIPTS / "upgrade_wavefoundry.py").read_bytes())
            loads = []
            original = extension._exec_module_from_file

            def count(name, path):
                loads.append(name)
                return original(name, path)

            with patch.object(extension, "_exec_module_from_file", side_effect=count), \
                    patch.object(extension, "_migrate_journals", side_effect=AssertionError("later-version builtin ran")):
                self.runner._run_hook("pre_docs_gate", types.SimpleNamespace(root=self.root, from_version="1.29.0", zip_path=self.package), extension)
        self.assertEqual(loads.count(extension._JOURNAL_DECLARATION_MODULE), 1)
        self.assertEqual(loads.count(extension._JOURNAL_HOOK_MODULE_PREFIX + "acme_journal_hooks"), 1)
        return output.getvalue()

    def _assert_restored(self):
        self.assertEqual(sys.path, self.before_path)
        for name, module in self.cached.items():
            self.assertIs(sys.modules.get(name), module, name)
        self.assertNotIn("c6_package.new_child", sys.modules)
        self.assertFalse(any(name.startswith("acme_journal_hooks.") or name == "acme_journal_hooks" for name in sys.modules))

    def test_cached_old_modules_and_descendants_restore_after_success_and_idempotent_retry(self):
        self._pack()
        for attempt in (1, 2):
            self._dispatch()
            self._assert_restored()
            self.assertEqual((self.root / "invocations.txt").read_text().splitlines(), ["called"] * attempt)
            self.assertEqual((self.root / "idempotent-effect.txt").read_text(), "once")
            self.assertEqual((self.root / "docs/agents/journals/note.md").read_bytes(), b"operator note\x00")

    def test_call_failure_restores_modules_path_and_reports_partial_effect_truthfully(self):
        self._pack(fail="call")
        output = self._dispatch()
        self._assert_restored()
        self.assertEqual((self.root / "invocations.txt").read_text().splitlines(), ["called"])
        self.assertEqual((self.root / "idempotent-effect.txt").read_text(), "once")
        self.assertIn("RuntimeError", output)
        self.assertNotIn("secret-call", output)
        self.assertNotIn(str(self.root), output)
        self.assertNotIn("Journals were left in place", output)

    def test_import_failure_restores_modules_path_and_uses_actual_runner_refusal(self):
        self._pack(fail="import")
        with self.assertRaises(SystemExit) as raised:
            self._dispatch()
        self.assertEqual(raised.exception.code, 3)
        self._assert_restored()
        self.assertFalse((self.root / "invocations.txt").exists())
        self.assertFalse((self.root / "idempotent-effect.txt").exists())

    def test_dataclass_hook_module_with_postponed_annotations_loads_and_is_called(self):
        """241l1: the hook module defines a dataclass under
        ``from __future__ import annotations``; it loads and is called, and
        its private name is not left registered."""
        self._pack(dataclass=True)
        self._dispatch()
        self._assert_restored()
        self.assertEqual((self.root / "invocations.txt").read_text().splitlines(), ["called"])
        self.assertFalse(any(name.startswith(upgrade_extensions._JOURNAL_HOOK_MODULE_PREFIX) for name in sys.modules))


class ExecModuleFromFileTests(unittest.TestCase):
    """241l1: ``_exec_module_from_file`` registers the module only while it
    executes and restores the prior ``sys.modules`` state afterwards."""

    NAME = "_wf_upgrade_journal_hook_241l1_probe"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.saved = sys.modules.pop(self.NAME, None)
        self.addCleanup(self._restore)

    def _restore(self):
        sys.modules.pop(self.NAME, None)
        if self.saved is not None:
            sys.modules[self.NAME] = self.saved

    def _module(self, body: str) -> Path:
        path = Path(self.tmp.name) / "probe_module.py"
        path.write_text(
            "import sys\n"
            "_entry = sys.modules.get(__name__)\n"
            "SEEN_SELF = _entry is not None and vars(_entry) is globals()\n" + body,
            encoding="utf-8",
        )
        return path

    def test_registered_while_executing_and_absent_afterwards(self):
        module = upgrade_extensions._exec_module_from_file(self.NAME, self._module(""))
        self.assertTrue(module.SEEN_SELF)
        self.assertNotIn(self.NAME, sys.modules)

    def test_dataclass_with_postponed_annotations_loads(self):
        path = Path(self.tmp.name) / "dataclass_module.py"
        path.write_text(
            "from __future__ import annotations\nfrom dataclasses import dataclass\n"
            "@dataclass\nclass Row:\n    x: int\nVALUE = Row(1)\n",
            encoding="utf-8",
        )
        module = upgrade_extensions._exec_module_from_file(self.NAME, path)
        self.assertEqual(module.VALUE.x, 1)
        self.assertNotIn(self.NAME, sys.modules)

    def test_prior_entry_restored_by_identity_after_success(self):
        sentinel = types.ModuleType("sentinel")
        sys.modules[self.NAME] = sentinel
        module = upgrade_extensions._exec_module_from_file(self.NAME, self._module(""))
        self.assertTrue(module.SEEN_SELF)
        self.assertIs(sys.modules.get(self.NAME), sentinel)

    def test_prior_entry_restored_by_identity_after_exception_and_system_exit(self):
        for raised, body in ((RuntimeError, "raise RuntimeError('boom')\n"), (SystemExit, "raise SystemExit(7)\n")):
            with self.subTest(raised=raised.__name__):
                sentinel = types.ModuleType("sentinel")
                sys.modules[self.NAME] = sentinel
                with self.assertRaises(raised):
                    upgrade_extensions._exec_module_from_file(self.NAME, self._module(body))
                self.assertIs(sys.modules.get(self.NAME), sentinel)

    def test_absent_entry_stays_absent_after_exception_and_system_exit(self):
        for raised, body in ((RuntimeError, "raise RuntimeError('boom')\n"), (SystemExit, "raise SystemExit(7)\n")):
            with self.subTest(raised=raised.__name__):
                with self.assertRaises(raised):
                    upgrade_extensions._exec_module_from_file(self.NAME, self._module(body))
                self.assertNotIn(self.NAME, sys.modules)

    def test_module_that_removes_its_own_entry_does_not_break_restore(self):
        module = upgrade_extensions._exec_module_from_file(
            self.NAME, self._module("del sys.modules[__name__]\n"))
        self.assertTrue(module.SEEN_SELF)
        self.assertNotIn(self.NAME, sys.modules)


if __name__ == "__main__":
    unittest.main()
