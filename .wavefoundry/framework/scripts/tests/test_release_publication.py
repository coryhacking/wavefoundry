"""Immutable release qualification through a local release service fixture."""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_pack
import release_publication as publisher


_REAL_COMMAND = publisher.command


class ReleaseFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.tag = "v2.0.0"
        self.repo = "owner/framework"
        self.commit = "a" * 40
        self.assets = {}
        self.local = {}
        self.lean = "wavefoundry-2.0.0.test.zip"
        self.combined = "wavefoundry-2.0.0.test.with-models.zip"
        self.model = "wavefoundry-models-3.zip"
        for name in (self.lean, self.combined, self.model):
            path = self.root / name
            if name == self.model:
                path.write_bytes(b"model bytes")
            else:
                with zipfile.ZipFile(path, "w") as pack:
                    pack.writestr(".wavefoundry/framework/BUILD-PROVENANCE.json", json.dumps({
                        "release_tag": self.tag, "release_version": "2.0.0+test",
                        "source_commit": "c" * 40, "source_tree_clean": True}))
                    pack.writestr(".wavefoundry/framework/VERSION", "2.0.0+test")
            self.local[name] = {"path": str(path), "sha256": publisher._digest(path)}
        sums = self.root / "SHA256SUMS"
        sums.write_bytes("".join(f"{self.local[n]['sha256']}  {n}\n" for n in sorted(self.local)).encode("ascii"))
        self.local[sums.name] = {"path": str(sums), "sha256": publisher._digest(sums)}
        self.manifest = self.root / "candidate.json"
        self.manifest.write_text(json.dumps({"tag": self.tag, "repository": self.repo,
                                            "assets": self.local, "stamp_commit": self.commit}))
        self.draft = True
        self.immutable = True
        self.enabled = True
        self.help_supported = True
        self.access = "WRITE"
        self.reject_asset = None
        self.calls = []
        self.enterContext(patch.object(publisher, "command", side_effect=self.command))

    def command(self, root, *args):
        self.calls.append(args)
        if args[:2] == ("git", "remote"):
            return "git@github.com:owner/framework.git"
        if args[0] == "git" and root == self.root:
            if args[1] == "show":
                if args[-1].endswith("/VERSION"):
                    return "2.0.0+test"
                if args[-1].endswith("model-set-verification-manifest.json"):
                    return '{"model_set_version":"3"}'
            if args[1] == "rev-parse":
                return "c" * 40 if args[2].endswith("^") else "a" * 40
        if args[0] == "git":
            return _REAL_COMMAND(root, *args)
        if args[0:2] == ("gh", "api"):
            if any("/commits/" in a for a in args):
                return self.commit
            if args[-1].endswith("immutable-releases"):
                return json.dumps({"enabled": self.enabled})
            self.assertIn("--paginate", args)
            rows = [{"name": n, "state": "uploaded", "digest": "sha256:" + digest}
                    for n, digest in self.assets.items()]
            return json.dumps([rows[:1], rows[1:]])
        if args[-1] == "--help":
            return f"gh release {args[2]} <tag>" if self.help_supported else "gh release <command>"
        if args[:3] == ("gh", "repo", "view"):
            return self.access
        if args[:3] == ("gh", "release", "view"):
            return json.dumps({"tagName": self.tag, "databaseId": 4, "isDraft": self.draft,
                               "isImmutable": self.immutable, "url": "https://example.invalid/release"})
        if args[:3] == ("gh", "release", "create"):
            self.assertIn("--draft", args)
            self.assertIn("--verify-tag", args)
            notes_index = args.index("--notes-file") + 1
            self.notes = Path(args[notes_index]).read_text()
            self.assets = {Path(name).name: publisher._digest(Path(name)) for name in args[notes_index + 1:]}
        elif args[:3] == ("gh", "release", "edit"):
            self.draft = False
        elif args[:3] == ("gh", "release", "upload"):
            self.assertTrue(self.draft)
            for a in args[6:]:
                p = Path(a)
                self.assets[p.name] = publisher._digest(p)
        elif args[:3] == ("gh", "release", "verify-asset"):
            if Path(args[4]).name == self.reject_asset:
                raise RuntimeError("invalid attestation")
        elif args[:3] != ("gh", "release", "verify"):
            self.fail(f"unexpected command {args}")
        return ""

    def finish(self):
        publisher.finish(self.root, self.manifest, self.tag)

    def test_official_stamp_push_draft_and_verify_rehearsal(self):
        # Git runs against a disposable local bare receiver. Only GitHub is simulated.
        checkout = self.root / "checkout"
        checkout.mkdir()
        def git(*args):
            return _REAL_COMMAND(checkout, "git", *args)
        git("init", "-qb", "main")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "commit.gpgSign", "false")
        git("config", "tag.gpgSign", "false")
        release_version = checkout / ".wavefoundry/framework/VERSION"
        release_version.parent.mkdir(parents=True)
        release_version.write_text("1.9.0+old")
        (release_version.parent / "model-set-verification-manifest.json").write_text('{"model_set_version":"3"}')
        git("add", ".")
        git("commit", "-qm", "Source")
        parent = git("rev-parse", "HEAD")
        bare = self.root / "remote.git"
        git("init", "--bare", str(bare))
        git("remote", "add", "origin", str(bare))
        release_version.write_text("2.0.0+test")
        archive = self.root / "wavefoundry-2.0.0.test.zip"
        with zipfile.ZipFile(archive, "w") as pack:
            pack.writestr(".wavefoundry/framework/BUILD-PROVENANCE.json", json.dumps({
                "release_tag": self.tag, "release_version": "2.0.0+test",
                "source_commit": parent, "source_tree_clean": True}))
            pack.write(release_version, ".wavefoundry/framework/VERSION")
        original = self.command
        def service(root, *args):
            if args[0:2] == ("gh", "api") and any("/commits/" in a for a in args):
                return git("--git-dir", str(bare), "rev-parse", self.tag+"^{commit}")
            return original(root, *args)
        with patch.object(publisher, "command", side_effect=service):
            build_pack._run_release_orchestration(checkout, "2.0.0", archive, "## Install\n\nInstall",
                                                  extra_assets=[self.root / "wavefoundry-models-3.zip"], dry_run=False)
        self.assertIn(archive.name, self.notes)
        self.assertIn("/releases/tag/v2.0.0", self.notes)
        self.assertEqual(set(self.assets), {archive.name, "wavefoundry-models-3.zip", "SHA256SUMS"})
        self.assertEqual(git("rev-parse", "HEAD^"), parent)
        self.assertFalse(self.draft)
        self.assertEqual(3, sum(c[:3] == ("gh", "release", "verify-asset") and c[-1] != "--help"
                                for c in self.calls))

    def test_partial_draft_completes_then_published_retry_is_read_only(self):
        first = next(iter(self.local))
        self.assets[first] = self.local[first]["sha256"]
        self.finish()
        upload = next(c for c in self.calls if c[:3] == ("gh", "release", "upload"))
        self.assertNotIn(self.local[first]["path"], upload)
        for _ in range(2):
            verified = {Path(c[4]).name for c in self.calls if c[:3] == ("gh", "release", "verify-asset") and c[-1] != "--help"}
            self.assertEqual(verified, set(self.local))
            self.calls.clear()
            self.finish()
            self.assertFalse(any(c[:3] in (("gh","release","edit"), ("gh","release","upload")) for c in self.calls))

    def test_extra_or_changed_asset_stops_draft_before_upload(self):
        for name in ["bonus.zip", "wavefoundry-2.0.0.test.with-models.zip"]:
            with self.subTest(name=name):
                self.assets = {name: "0"*64}
                with self.assertRaisesRegex(RuntimeError, "unexpected, incomplete or changed"):
                    self.finish()
                self.assertTrue(self.draft)
                self.assertFalse(any(c[:3] == ("gh", "release", "upload") for c in self.calls))

    def test_wrong_commit_local_substitution_and_failed_preflight(self):
        self.commit = "b" * 40
        with self.assertRaisesRegex(RuntimeError, "remote tag"):
            self.finish()
        self.commit = "a" * 40
        (self.root / "wavefoundry-2.0.0.test.zip").write_bytes(b"changed")
        with self.assertRaisesRegex(RuntimeError, "local candidate bytes changed"):
            self.finish()
        for attribute, value, message in [("enabled",False,"enable immutable"),
                                          ("access","READ","release write access"),
                                          ("help_supported",False,"lacks release")]:
            old = getattr(self, attribute)
            setattr(self, attribute, value)
            with self.assertRaisesRegex(RuntimeError, message):
                publisher.preflight(self.root, self.repo)
            setattr(self, attribute, old)
        self.assertTrue(self.draft)

    def test_invalid_inventory_never_contacts_github(self):
        manifest = json.loads(self.manifest.read_text())
        for assets, message in [
                ({}, "must declare"), ([], "must declare"),
                ({name: row for name, row in self.local.items() if name != self.model}, "asset set"),
                ({name: row for name, row in self.local.items() if name != self.lean}, "asset set"),
                ({name: row for name, row in self.local.items() if name != "SHA256SUMS"}, "asset set"),
                ({**self.local, self.lean: {"path": self.lean, "sha256": self.local[self.lean]["sha256"]}}, "absolute path"),
                ({**self.local, self.lean: {"path": 4}}, "invalid path"),
                ({**self.local, "wavefoundry-models-9.zip": self.local[self.model]}, "asset set")]:
            with self.subTest(message=message):
                self.manifest.write_text(json.dumps({**manifest, "assets": assets}))
                with self.assertRaisesRegex(RuntimeError, message):
                    self.finish()
        self.manifest.write_text(json.dumps(manifest).replace('"assets":', '"assets": {}, "assets":'))
        with self.assertRaisesRegex(RuntimeError, "duplicate field"):
            self.finish()
        self.assertFalse(any(c[0] == "gh" for c in self.calls))

    def test_checksum_inventory_and_retry_provenance_are_independently_rechecked(self):
        manifest = json.loads(self.manifest.read_text())
        sums = self.root / "SHA256SUMS"
        good = sums.read_bytes()
        for malformed in (good + good.splitlines(keepends=True)[0], good.splitlines(keepends=True)[0]):
            sums.write_bytes(malformed)
            self.local[sums.name]["sha256"] = publisher._digest(sums)
            self.manifest.write_text(json.dumps({**manifest, "assets": self.local}))
            with self.assertRaisesRegex(RuntimeError, "complete candidate asset set"):
                self.finish()
        sums.write_bytes(good)
        self.manifest.write_text(json.dumps({**manifest, "stamp_commit": "b"*40}))
        with self.assertRaisesRegex(RuntimeError, "local tag differs"):
            self.finish()
        self.assertFalse(any(c[0] == "gh" for c in self.calls))

    def test_failed_final_verification_refuses_success(self):
        self.immutable = False
        with self.assertRaisesRegex(RuntimeError, "published immutable state"):
            self.finish()
        self.assertFalse(self.draft)
        self.immutable = True
        self.reject_asset = "SHA256SUMS"
        self.calls.clear()
        with self.assertRaisesRegex(RuntimeError, "published, awaiting verification"):
            self.finish()
        self.assertFalse(any(c[:3] == ("gh","release","edit") for c in self.calls))
        self.assets.pop("wavefoundry-models-3.zip")
        with self.assertRaisesRegex(RuntimeError, "missing published assets"):
            self.finish()

    def test_resume_cli_uses_manifest_without_rebuilding(self):
        with patch.object(build_pack, "find_repo_root", return_value=self.root), \
                patch.object(build_pack, "_reexec_with_venv_if_needed"), \
                patch.object(build_pack, "build_zip", side_effect=AssertionError("unexpected rebuild")), \
                patch.object(sys, "argv", ["build_pack.py", "--version", "2.0.0",
                                           "--resume-release", str(self.manifest)]):
            build_pack.main()
        self.assertFalse(self.draft)


class StampTests(unittest.TestCase):
    def test_real_annotated_tag_and_pack_must_share_source_and_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c",
                                                "user.email=fixture@example.invalid", "-c", "commit.gpgSign=false",
                                                "-c", "tag.gpgSign=false", *args], cwd=root, text=True).strip()
            git("init", "-q")
            git("commit", "--allow-empty", "-qm", "Source")
            source = git("rev-parse", "HEAD")
            version = root / ".wavefoundry/framework/VERSION"
            version.parent.mkdir(parents=True)
            version.write_text("2.0.0+test")
            git("add", ".")
            git("commit", "-qm", "Stamp")
            git("tag", "-a", "v2.0.0", "-m", "Release")
            archive = root / "candidate.zip"
            for expected in [source, "0"*40]:
                with zipfile.ZipFile(archive, "w") as pack:
                    pack.writestr(".wavefoundry/framework/BUILD-PROVENANCE.json", json.dumps(
                        {"source_commit":expected, "release_tag":"v2.0.0", "source_tree_clean":True,
                         "release_version":"2.0.0+test"}))
                    pack.write(version, ".wavefoundry/framework/VERSION")
                if expected == source:
                    self.assertEqual(publisher.candidate_commit(root, "v2.0.0", archive), git("rev-parse", "HEAD"))
                else:
                    with self.assertRaisesRegex(RuntimeError, "source parent"):
                        publisher.candidate_commit(root, "v2.0.0", archive)
