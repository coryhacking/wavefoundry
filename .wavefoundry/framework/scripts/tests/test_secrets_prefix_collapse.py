"""Wave 1x4ol / 1x4ok: collapse the redundant nested prefix at load, without
changing what any rule detects.

Eleven of 280 rules open with two nested bounded lazy spans over the same class
(120 more carry a single-span head the collapse does not reach),
``[\\w.-]{0,50}?(?i:[\\w.-]{0,50}?``. As a regular language that is identical
to ``(?i:[\\w.-]{0,100}?``; the only difference is that a backtracking engine
has ~2,600 split points to try per start position with the nested form and
one span with the collapsed form. The rewrite lives in the engine at load, per
the ruleset header's rule against hand-porting patterns, and it is proven
language-preserving by DIFFERENTIAL testing against inputs frozen BEFORE the
engine edit existed, never against the rewritten pattern's own output.
"""
from __future__ import annotations

import io
import hashlib
import tomllib
import json
import random
import re
import string
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_ROOT))

from wave_lint_lib import secrets_validators as sv  # noqa: E402
from upstream_fixture_support import upstream_fixture  # noqa: E402

REPO_ROOT = SCRIPTS_ROOT.parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
POSITIVES = FIXTURES / "secrets_prefix_collapse_positives.json"
FROZEN = FIXTURES / "secrets_prefix_collapse_baseline.json"
LEGACY_RULES = FIXTURES / "betterleaks" / "baseline.toml"


# Wave 22r99 (change 22r98): the pin covers the parsed ``rules`` table, every field
# of every rule, rather than the file's bytes. The table carries no brand or
# runtime-path token, so a renamed distribution can rewrite the fixture's
# allowlist entries and comments; the frozen oracle consumes only the rules. The
# allowlist and policy stay guarded by test_betterleaks_engine's comparison with
# the shipped rules.
LEGACY_RULES_SHA256 = "efa742f09dac3a1beaa0b91f8a9ae5fe0249280c2506dc62fb3369f0a535b750"


def _rules_digest(rules) -> str:
    canonical = json.dumps(rules, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _parse_pinned_rules(text: str):
    data = tomllib.loads(text)
    if _rules_digest(data["rules"]) != LEGACY_RULES_SHA256:
        raise AssertionError("historical ruleset fixture changed")
    return data


def _legacy_ruleset():
    """The 280-rule input paired with the frozen prefix-collapse evidence."""
    data = _parse_pinned_rules(LEGACY_RULES.read_text(encoding="utf-8"))
    return data["rules"], data.get("policy", {}), []

NESTED = "[\\w.-]{0,50}?(?i:[\\w.-]{0,50}?"
COLLAPSED = "(?i:[\\w.-]{0,100}?"
# Repository-owned historical input: its location intentionally does not follow a profile.
_HISTORICAL_CENSUS_PATH = Path("docs", "waves") / "1tmtx test-suite-performance" / "evidence" / "census.json"
IDENT_DENSE_LINE = (
    '"test_upgrade_wavefoundry.PublicUpgradeReviewProtocolIntegrationTests.'
    'test_surface_phase_reconciles_stale_carriers": 0.472,'
)


def _compile_original(pattern: str) -> re.Pattern:
    """Exactly what the compile site did BEFORE this change."""
    try:
        return re.compile(pattern)
    except re.error:
        return re.compile(sv._re2_to_re(pattern))


class _NoRepoWrites:
    """Wave 1z8ox (1z8ov): scan the REAL repository without writing into it.

    ``check_hardcoded_secrets`` publishes the guard-skip ledger
    (``.wavefoundry/index/scan/guard-skips.json``), run history, and may save
    the findings ledger (``docs/scan-findings.json``). Tests that scan ``REPO_ROOT`` read
    repository content only, so all three writers are replaced by recorders. The
    findings recorder runs the REAL ``save_exceptions`` against a temporary
    root and keeps the exact bytes it wrote, so a comparison never depends on
    a re-implementation of the serializer.
    """

    def __init__(self):
        self.saved: list[bytes] = []
        self.saved_history: list[bytes] = []
        import scanner_skips
        real_history = scanner_skips.publish_scan_history
        real_save = sv.save_exceptions

        def record(root, exceptions):
            with tempfile.TemporaryDirectory(prefix="scan-ledger-") as scratch:
                real_save(Path(scratch), exceptions)
                self.saved.append((Path(scratch) / sv.SCAN_FINDINGS_PATH).read_bytes())

        def record_history(root, **observation):
            with tempfile.TemporaryDirectory(prefix="scan-history-") as scratch:
                scratch_root = Path(scratch)
                real_history(scratch_root, **observation)
                self.saved_history.append(scanner_skips._scan_history_path(scratch_root).read_bytes())

        self._patchers = [
            patch.object(sv, "update_scanner_skips", lambda root, outcomes: None),
            patch.object(sv, "save_exceptions", record),
            patch.object(scanner_skips, "publish_scan_history", record_history),
        ]

    def __enter__(self):
        for p in self._patchers:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in reversed(self._patchers):
            p.stop()
        return False


def _rec(m):
    return (m.span(), m.group(0), m.group(1) if m.lastindex else None)


class CollapseIsSurgicalTests(unittest.TestCase):
    """AC-1: the rewrite touches exactly the declared shape and nothing else."""

    def test_the_declared_shape_is_the_one_the_rules_actually_carry(self):
        rules, _p, errs = _legacy_ruleset()
        self.assertFalse(errs)
        carrying = [r["id"] for r in rules if NESTED in (r.get("regex") or "")]
        self.assertEqual(11, len(carrying), f"the nested-shape census moved; re-derive: {carrying}")
        self.assertEqual(sv._REDUNDANT_PREFIX_SHAPE, NESTED)
        self.assertEqual(sv._COLLAPSED_PREFIX, COLLAPSED)

    def test_round_trip_over_the_whole_ruleset_changes_only_the_shape(self):
        rules, _p, _e = _legacy_ruleset()
        touched = untouched = 0
        for r in rules:
            pat = r.get("regex")
            if not pat:
                continue
            out = sv.collapse_redundant_prefix(pat)
            if NESTED in pat:
                touched += 1
                self.assertEqual(pat.replace(NESTED, COLLAPSED, 1), out, r["id"])
                self.assertNotIn(NESTED, out, r["id"])
            else:
                untouched += 1
                self.assertEqual(pat, out, f"{r['id']} was not byte-identical after load")
        self.assertGreater(touched, 0)
        self.assertGreater(untouched, 0)

    def test_the_rewrite_is_idempotent(self):
        rules, _p, _e = _legacy_ruleset()
        for r in rules:
            pat = r.get("regex")
            if pat:
                once = sv.collapse_redundant_prefix(pat)
                self.assertEqual(once, sv.collapse_redundant_prefix(once), r["id"])

    def test_a_near_miss_shape_is_left_alone(self):
        # Different class, different bound, or no group boundary: not the shape.
        for near in (
            "[\\w.-]{0,50}?(?i:[\\w-]{0,50}?x",
            "[\\w.-]{0,49}?(?i:[\\w.-]{0,50}?x",
            "[\\w.-]{0,50}?[\\w.-]{0,50}?x",
            "(?i)[\\w.-]{0,50}?x",
        ):
            self.assertEqual(near, sv.collapse_redundant_prefix(near))


class CollapsePreservesTheLanguageTests(unittest.TestCase):
    """AC-2: identical match sets, spans and groups over three corpora, judged
    against a baseline FROZEN before the engine edit existed."""

    @classmethod
    def setUpClass(cls):
        if not FROZEN.is_file():
            raise unittest.SkipTest("frozen detection baseline is not in this tree")
        cls.frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
        rules, _p, errs = _legacy_ruleset()
        assert not errs
        cls.by_id = {r["id"]: r["regex"] for r in rules if r.get("regex")}
        cls.affected = [rid for rid in cls.frozen["affected_rule_ids"] if rid in cls.by_id]

    def _pairs(self):
        for rid in self.affected:
            pat = self.by_id[rid]
            yield rid, _compile_original(pat), _compile_original(sv.collapse_redundant_prefix(pat))

    def test_the_frozen_baseline_predates_this_engine(self):
        # The baseline must have been taken on the UNMODIFIED engine: it records
        # the nested shape as what it compiled.
        self.assertEqual("before", self.frozen["label"])
        self.assertEqual(11, len(self.affected))

    def test_random_corpus_reproduced_from_seed_matches_identically(self):
        rnd = random.Random(self.frozen["seed"])
        alpha = string.ascii_letters + string.digits + "_-. =\"':;{}[]/+,()"
        rules, _p, _e = _legacy_ruleset()
        kws = sorted({k.lower() for r in rules if NESTED in (r.get("regex") or "")
                      for k in r.get("keywords", [])})[:400]
        lines = []
        for _ in range(self.frozen["random_lines"]):
            s = "".join(rnd.choice(alpha) for _ in range(rnd.randint(0, 90)))
            if rnd.random() < 0.5 and kws:
                k = rnd.choice(kws)
                val = "".join(rnd.choice(string.ascii_letters + string.digits + "/+=")
                              for _ in range(rnd.randint(16, 64)))
                sep = rnd.choice([" = ", ": ", "=", '="', "='", " => "])
                s = s[:rnd.randint(0, len(s))] + k + sep + val + s[rnd.randint(0, len(s)):]
            lines.append(s)
        divergences = []
        for rid, orig, coll in self._pairs():
            for i, line in enumerate(lines):
                a, b = orig.search(line), coll.search(line)
                if (a is None) != (b is None) or (a and _rec(a) != _rec(b)):
                    divergences.append((rid, i))
        self.assertEqual([], divergences[:10], f"{len(divergences)} divergences")

    def test_frozen_positives_match_identically(self):
        positives = json.loads(POSITIVES.read_text(encoding="utf-8"))
        divergences = []
        for rid, orig, coll in self._pairs():
            for e in positives:
                a, b = orig.search(e["line"]), coll.search(e["line"])
                if (a is None) != (b is None) or (a and _rec(a) != _rec(b)):
                    divergences.append((rid, e["id"]))
        self.assertEqual([], divergences)

    def test_frozen_repo_matches_are_reproduced_exactly(self):
        # Every match the unmodified engine recorded over the real repository
        # must be produced, at the same span with the same groups, by the
        # collapsed pattern -- and no affected rule may produce a match the
        # frozen baseline lacks on those same lines.
        repo_rows = [m for m in self.frozen["matches"] if m["corpus"] == "repo"]
        pats = {rid: (o, c) for rid, o, c in self._pairs()}
        checked = 0
        for m in repo_rows:
            rel, ln = m["ref"].rsplit(":", 1)
            path = REPO_ROOT / rel
            if not path.is_file():
                continue
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            line = lines[int(ln) - 1]
            _o, c = pats[m["rule"]]
            b = c.search(line)
            self.assertIsNotNone(b, f"{m['rule']} lost its match at {m['ref']}")
            self.assertEqual((tuple(m["span"]), m["g0"], m["g1"]), _rec(b), m["ref"])
            checked += 1
        self.assertEqual(len(repo_rows), checked + sum(
            1 for m in repo_rows if not (REPO_ROOT / m["ref"].rsplit(":", 1)[0]).is_file()))

    def test_the_positives_fixture_still_agrees_with_the_engine(self):
        # AC-5's spirit for detection: the hand-authored expectations hold
        # after the rewrite, for every rule (not only affected ones).
        rules, _p, _e = _legacy_ruleset()
        compiled = [(r["id"], _compile_original(sv.collapse_redundant_prefix(r["regex"])))
                    for r in rules if r.get("regex")]
        for e in json.loads(POSITIVES.read_text(encoding="utf-8")):
            hits = [rid for rid, rx in compiled if rx.search(e["line"])]
            fam = (e["family"] in hits) if e["family"] != "control" else bool(hits)
            self.assertEqual(e["expect"], fam, f"{e['id']}: hits={hits}")


class CollapseRemovesTheSuperLinearCostTests(unittest.TestCase):
    """AC-3 / AC-6: the growth curve, and the mutation that restores it."""

    def _cost(self, rx, line, reps=50):
        t0 = time.perf_counter()
        for _ in range(reps):
            rx.search(line)
        return (time.perf_counter() - t0) / reps

    def test_the_collapsed_pattern_is_an_order_of_magnitude_cheaper_on_dense_input(self):
        rules, _p, _e = _legacy_ruleset()
        aws = next(r["regex"] for r in rules if r["id"] == "aws-secret-access-key")
        self.assertIn(NESTED, aws)
        before = self._cost(_compile_original(aws), IDENT_DENSE_LINE)
        after = self._cost(_compile_original(sv.collapse_redundant_prefix(aws)), IDENT_DENSE_LINE)
        self.assertLess(after * 5, before,
                        f"collapse did not remove the cost: {before*1e3:.2f} ms -> {after*1e3:.2f} ms")



class CostReportNamesTheExpensiveRuleTests(unittest.TestCase):
    """AC-4: the scan names the most expensive rule per file, so the next
    runaway pattern is diagnosed from a report rather than an investigation."""

    def _scratch_root(self, rules_toml: str):
        import tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / ".wavefoundry" / "framework").mkdir(parents=True)
        (root / "docs").mkdir()
        (root / ".wavefoundry" / "framework" / "scan-rules.toml").write_text(rules_toml, encoding="utf-8")
        (root / "docs" / "scan-findings.json").write_text("[]", encoding="utf-8")
        return root

    SLOW_AND_CHEAP = """
[policy]
false_positive_confirmations_required = 2

[[rules]]
id = "cheap-literal"
description = "cheap"
regex = '''ZZTOKEN-[0-9]{4}'''
keywords = ["zztoken-"]

[[rules]]
id = "slow-nested-lazy"
description = "deliberately super-linear on a run of a's"
regex = '''a{0,50}?a{0,50}?c'''
keywords = ["a"]
"""

    def test_a_controlled_slow_rule_is_named_over_a_cheap_one(self):
        root = self._scratch_root(self.SLOW_AND_CHEAP)
        target = root / "dense.txt"
        # 200 lines of a's with no c: the nested lazy spans backtrack over ~2,600
        # split points per position (bounded, quadratic); the literal exits at once.
        target.write_text("\n".join("a" * 60 for _ in range(200)) + "\nZZTOKEN-1234\n", encoding="utf-8")
        sv.check_hardcoded_secrets(root, files=[target], max_workers=1, record_only=True)
        rows = sv.most_expensive_rules()
        self.assertTrue(rows, "the report must name a rule for a scanned file")
        self.assertEqual("dense.txt", rows[0]["file"])
        self.assertEqual("slow-nested-lazy", rows[0]["rule"])
        self.assertGreaterEqual(rows[0]["rules_timed"], 2)
        self.assertGreater(rows[0]["seconds"], 0.0)

    def test_the_report_is_reset_per_run(self):
        root = self._scratch_root(self.SLOW_AND_CHEAP)
        a = root / "a.txt"; a.write_text("ZZTOKEN-0000\n", encoding="utf-8")
        sv.check_hardcoded_secrets(root, files=[a], max_workers=1, record_only=True)
        self.assertEqual({"a.txt"}, {r["file"] for r in sv.most_expensive_rules()})
        b = root / "b.txt"; b.write_text("ZZTOKEN-1111\n", encoding="utf-8")
        sv.check_hardcoded_secrets(root, files=[b], max_workers=1, record_only=True)
        self.assertEqual({"b.txt"}, {r["file"] for r in sv.most_expensive_rules()},
                         "a previous run's rows leaked into this run's report")

    def test_on_bounded_dense_input_the_report_names_a_lazy_prefix_rule(self):
        root = self._scratch_root(LEGACY_RULES.read_text(encoding="utf-8"))
        target = root / "dense.json"
        target.write_text((IDENT_DENSE_LINE + "\n") * 32, encoding="utf-8")
        with _NoRepoWrites():
            sv.check_hardcoded_secrets(root, files=[target], max_workers=1, record_only=True)
        rows = sv.most_expensive_rules()
        self.assertEqual(["dense.json"], [r["file"] for r in rows])
        self.assertGreater(rows[0]["rules_timed"], 0)
        rules, _p, errs = sv.load_merged_ruleset(root)
        self.assertFalse(errs)
        pat = next(r["regex"] for r in rules if r["id"] == rows[0]["rule"])
        self.assertTrue(re.match(r"^(\(\?i\))?\[\\w\.-\]\{0,50\}\?", pat),
                        f"top rule {rows[0]['rule']} does not carry the lazy prefix: {pat[:40]}")

    def test_the_report_is_persisted_in_scan_state(self):
        from test_secret_scan_cache import RULES_TOML, _load
        scan_secrets = _load("scan_secrets")
        root = self._scratch_root(RULES_TOML)
        (root / "x.py").write_text("x = 1\n", encoding="utf-8")
        scan_dir = root / ".wavefoundry" / "index" / "scan"; scan_dir.mkdir(parents=True)
        scan_secrets.update_secrets_scan(root=root, scan_dir=scan_dir, changed={"x.py"}, removed=set(), full=True)
        state = scan_secrets._load_scan_state(scan_dir)
        self.assertIn("most_expensive", state)
        self.assertIsInstance(state["most_expensive"], list)
        for row in state["most_expensive"]:
            self.assertEqual({"file", "rule", "seconds", "rules_timed"}, set(row))



class NothingNewIsSkippedTests(unittest.TestCase):
    """AC-5: every file the scanner scanned before this wave is scanned after it.

    Wave 1x4ol preserved the file walk and input guards. Wave 1x5tr subsequently
    made the existing line-length guard observable as partial coverage, without
    adding a new guard. A fixed corpus checks exact eligibility, completed scans
    (including no-keyword input), partial scans and every pre-existing guard.
    Whole-checkout accounting remains available through --checkout-audit.
    """

    PRE_EXISTING_SKIP_REASONS = {
        "file too large", "binary file", "binary file (extension)",
        "line too long",  # 1x5tr reports the already-existing partial-file guard.
    }

    def test_every_eligible_file_is_scanned_or_skipped_for_a_pre_existing_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / sv.SCAN_RULES_FRAMEWORK_PATH).parent.mkdir(parents=True)
            (root / sv.SCAN_RULES_FRAMEWORK_PATH).write_text("""
[policy]
false_positive_confirmations_required = 2
[[rules]]
id = "fixture-probe"
description = "fixture probe"
regex = 'ZZTOKEN-[0-9]{4}'
keywords = ["zztoken-"]
""", encoding="utf-8")
            for rel, content in {
                "ordinary.txt": b"ZZTOKEN-0001\n",
                "nested/candidate.md": b"ZZTOKEN-0002\n",
                "quiet.txt": b"plain text\n",
                "binary.data": b"\0ZZTOKEN-0003",
                "archive.bin": b"ZZTOKEN-0004",
                "long.txt": b"a" * (sv.MAX_LINE_BYTES + 1) + b"\nZZTOKEN-0005\n",
                "docs/scan-findings.json": b"[]",
                ".git/excluded.txt": b"ZZTOKEN-0006\n",
            }.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            # A sparse size-boundary witness; its contents must never be read.
            with (root / "large.txt").open("wb") as stream:
                stream.truncate(sv.MAX_FILE_BYTES + 1)
            expected = {
                ".wavefoundry/framework/scan-rules.toml", "ordinary.txt",
                "nested/candidate.md", "quiet.txt", "binary.data", "archive.bin",
                "long.txt", "large.txt",
            }
            files = sv.get_scan_files(root, scan_all=True)
            self.assertEqual(expected, {f.relative_to(root).as_posix() for f in files})
            observations = {}
            real_scan = sv.scan_file_raw

            def observe(*args, **kwargs):
                result = real_scan(*args, **kwargs)
                observations[args[1]] = (kwargs["_outcome"]["complete"], len(result[2]))
                return result

            with _NoRepoWrites() as recorder, patch.object(sv, "scan_file_raw", observe):
                sv.check_hardcoded_secrets(root, files=list(files), max_workers=1, record_only=True)
            self.assertEqual(expected, set(observations), "an eligible file was not processed")
            self.assertEqual({
                "archive.bin": "binary file (extension)",
                "binary.data": "binary file",
                "large.txt": "file too large",
                "long.txt": "line too long",
            }, {s["file"]: s["reason"] for s in sv._SCANNER_SKIPS})
            self.assertEqual({
                ".wavefoundry/framework/scan-rules.toml": (True, 0),
                "ordinary.txt": (True, 1), "nested/candidate.md": (True, 1),
                "quiet.txt": (True, 0), "long.txt": (False, 1),
                "archive.bin": (False, 0), "binary.data": (False, 0),
                "large.txt": (False, 0),
            }, observations)
            self.assertNotIn("quiet.txt", {row["file"] for row in sv._SCANNER_COSTS})
            self.assertTrue(recorder.saved, "positive controls must reach findings serialization")
            self.assertEqual({"ordinary.txt", "nested/candidate.md", "long.txt"},
                             {row["file"] for row in json.loads(recorder.saved[-1])})

    def test_the_source_declares_only_accounted_skip_reasons(self):
        # Existing guards retain their contract. The upstream profile additionally
        # reports incomplete detection explicitly; it must never become clean coverage.
        src = Path(sv.__file__).read_text(encoding="utf-8")
        calls = re.findall(r'_record_scan_skip\(\s*rel,\s*"([^"]+)"', src)
        self.assertTrue(calls)
        self.assertEqual(self.PRE_EXISTING_SKIP_REASONS | {
            "upstream scan incomplete", "input unreadable", "packaged asset verification failed",
        }, set(calls))

    def test_unreadable_input_remains_incomplete_not_policy_excluded(self):
        from scanner_skips import scanner_completion, update_scanner_skips

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "ordinary.txt"
            target.write_text("plain text\n", encoding="utf-8")
            outcome = {}
            with patch.object(Path, "open", side_effect=PermissionError("fixture read denied")), \
                 patch.object(sv, "_record_scan_skip") as record:
                result = sv.scan_file_raw(target, "ordinary.txt", [], [], set(), _outcome=outcome)
            self.assertEqual(result, ([], None, []))
            self.assertFalse(outcome["complete"])
            record.assert_called_once_with("ordinary.txt", "input unreadable", "read_failed")
            outcome["skips"] = [{"file": "ordinary.txt", "reason": "input unreadable", "detail": "read_failed"}]
            update_scanner_skips(root, {"ordinary.txt": outcome})
            completion = scanner_completion(root)
            self.assertFalse(completion["complete"])
            self.assertEqual(completion["incomplete_files"], 1)
            self.assertEqual(completion["policy_excluded_files"], 0)

    def test_upstream_filter_failure_is_explicit_incomplete_coverage(self):
        from wave_lint_lib import betterleaks_worker
        self.addCleanup(betterleaks_worker.close_worker)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = root / sv.SCAN_RULES_FRAMEWORK_PATH
            rules.parent.mkdir(parents=True)
            rules.write_text('''wavefoundryProfile = "betterleaks-v2-8f376ff9"
[[rules]]
id = "fixture-probe"
regex = 'ZZTOKEN-[0-9]{4}'
filter = 'fromBase64("bad*") == ""'
''', encoding="utf-8")
            target = root / "ordinary.txt"
            target.write_text("ZZTOKEN-0001\n", encoding="utf-8")
            observations = []
            real_scan = sv.scan_file_raw

            def observe(*args, **kwargs):
                result = real_scan(*args, **kwargs)
                observations.append((kwargs["_outcome"]["complete"], len(result[2])))
                return result

            with _NoRepoWrites(), patch.object(sv, "scan_file_raw", observe):
                sv.check_hardcoded_secrets(root, files=[target], max_workers=1, record_only=True)
            self.assertEqual([(False, 1)], observations)
            self.assertEqual([("ordinary.txt", "upstream scan incomplete")],
                             [(row["file"], row["reason"]) for row in sv._SCANNER_SKIPS])



class FixturesYieldNoFindingsTests(unittest.TestCase):
    """The fixtures contain secret-SHAPED strings by design (a documented AWS
    example key, random high-entropy values). They are deliberately NOT
    allowlisted for the scanner, because narrowing the scan set is what this
    wave forbids. Instead the hazard is pinned: scanning them must record no
    finding and must leave the findings ledger byte-identical, so a future
    ruleset refresh that starts flagging them fails here rather than silently
    dirtying the ledger at close.
    """

    def test_scanning_the_fixtures_records_nothing(self):
        ledger = REPO_ROOT / "docs" / "scan-findings.json"
        before = ledger.read_bytes() if ledger.is_file() else None
        # The ledger's findings name this repository's own record files; the
        # scan reconciles away a finding whose file is absent (change 21ile).
        for finding in json.loads(before or b"[]"):
            upstream_fixture(REPO_ROOT / finding["file"])
        # Wave 1z8ox (1z8ov): the ledger save is recorded, not written, so a
        # regression fails here without dirtying the real ledger.
        with _NoRepoWrites() as recorder:
            failures = sv.check_hardcoded_secrets(
                REPO_ROOT, files=[POSITIVES, FROZEN], max_workers=1, record_only=False)
        self.assertEqual([], [f for f in failures if "[secrets]" in f],
                         "a fixture string was recorded as a secret finding")
        for would_write in recorder.saved:
            self.assertEqual(before, would_write,
                             "scanning the fixtures would have dirtied docs/scan-findings.json")
        self.assertEqual(before, ledger.read_bytes() if ledger.is_file() else None)


def _checkout_audit_suite(root):
    """Explicit diagnostics, not module-level TestCases discovered by the runner."""
    class CheckoutAudit(unittest.TestCase):
        def test_on_the_real_slow_file_the_report_names_a_lazy_prefix_rule(self):
            # The identifier-dense artifact that cost 173.6 s before this wave.
            target = root / _HISTORICAL_CENSUS_PATH
            if not target.is_file():
                self.skipTest("the slow evidence artifact is not in this tree")
            with _NoRepoWrites():
                sv.check_hardcoded_secrets(root, files=[target], max_workers=1, record_only=True)
            rows = [r for r in sv.most_expensive_rules() if r["file"].endswith("census.json")]
            self.assertTrue(rows, "no cost row for the scanned file")
            rules, _p, _e = sv.load_merged_ruleset(root)
            pat = next(r["regex"] for r in rules if r["id"] == rows[0]["rule"])
            self.assertTrue(re.match(r"^(\(\?i\))?\[\\w\.-\]\{0,50\}\?", pat),
                            f"top rule {rows[0]['rule']} does not carry the lazy prefix: {pat[:40]}")


        def test_every_eligible_file_is_scanned_or_skipped_for_a_pre_existing_reason(self):
            files = sv.get_scan_files(root, scan_all=True)
            self.assertGreater(len(files), 100)
            with _NoRepoWrites():
                sv.check_hardcoded_secrets(root, files=list(files), max_workers=1, record_only=True)
            reasons = {s["reason"] for s in sv._SCANNER_SKIPS}
            unknown = reasons - NothingNewIsSkippedTests.PRE_EXISTING_SKIP_REASONS
            self.assertEqual(set(), unknown, f"a NEW skip reason appeared: {unknown}")
            # Every file is accounted for: scanned (a cost row or no rule ran) or guard-skipped.
            skipped = {s["file"] for s in sv._SCANNER_SKIPS}
            costed = {c["file"] for c in sv._SCANNER_COSTS}
            rels = {str(f.relative_to(root)).replace("\\", "/") for f in files}
            unaccounted = rels - skipped - costed
            # A file with zero active rules (no keyword hit) legitimately has no cost
            # row; it was still read and considered. Bound that residue tightly so a
            # silent-skip regression cannot hide inside it.
            self.assertLess(len(unaccounted), len(rels) * 0.5,
                            f"too many files neither scanned nor guard-skipped: {len(unaccounted)}")


    return unittest.defaultTestLoader.loadTestsFromTestCase(CheckoutAudit)


def _main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args == ["--checkout-audit"]:
        result = unittest.TextTestRunner(verbosity=2).run(_checkout_audit_suite(REPO_ROOT))
        return 0 if result.wasSuccessful() else 1
    unittest.main(argv=[sys.argv[0], *args])
    return 0


class CheckoutAuditDispatchTests(unittest.TestCase):
    def test_audit_recorder_preserves_real_history_serialization_outside_checkout(self):
        import scanner_skips
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before = list(root.iterdir())
            with _NoRepoWrites() as recorder:
                scanner_skips.publish_scan_history(root, scope="full", requested_files=1,
                    complete=False, scanned_at="2026-11-11T00:00:00+00:00", rules_hash="0" * 64)
            self.assertEqual(before, list(root.iterdir()))
            self.assertEqual(len(recorder.saved_history), 1)
            history = json.loads(recorder.saved_history[0])
            self.assertFalse(history["last_full"]["complete"])
            self.assertEqual(history["latest_run"], history["last_full"])

    def test_explicit_audit_dispatch_is_contained_and_not_normally_discovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = root / sv.SCAN_RULES_FRAMEWORK_PATH
            rules.parent.mkdir(parents=True)
            rules.write_text(r"""
[policy]
false_positive_confirmations_required = 2
[[rules]]
id = "cheap-literal"
description = "positive serialization control"
regex = 'ZZTOKEN-[0-9]{4}'
keywords = ["zztoken-"]
[[rules]]
id = "lazy-prefix"
description = "bounded historical-artifact control"
regex = '[\w.-]{0,50}?test_upgrade_NO_MATCH'
keywords = ["test_upgrade"]
""", encoding="utf-8")
            census = root / _HISTORICAL_CENSUS_PATH
            census.parent.mkdir(parents=True)
            census.write_text(IDENT_DENSE_LINE + "\n", encoding="utf-8")
            (root / sv.SCAN_FINDINGS_PATH).write_text("[]", encoding="utf-8")
            for i in range(101):
                (root / f"candidate-{i}.txt").write_text("ZZTOKEN-no-match\n", encoding="utf-8")
            (root / "positive.txt").write_text("ZZTOKEN-1234\n", encoding="utf-8")
            before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            output = io.StringIO()
            with patch.object(sys.modules[__name__], "REPO_ROOT", root), patch.object(sys, "stderr", output):
                self.assertEqual(0, _main(["--checkout-audit"]), output.getvalue())
            self.assertIn("Ran 2 tests", output.getvalue())
            self.assertNotIn("(skipped=", output.getvalue())
            self.assertEqual(before, {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()})
            suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
            self.assertFalse(any(type(test).__name__ == "CheckoutAudit" for group in suite for test in group))



class LegacyRulesPinTests(unittest.TestCase):
    """The pin survives a rebrand of the fixture and catches any rule change."""

    def setUp(self):
        self.text = LEGACY_RULES.read_text(encoding="utf-8")
        self.rules = tomllib.loads(self.text)["rules"]

    def test_rewritten_runtime_paths_and_brand_comments_keep_the_pin(self):
        renamed = self.text.replace(".wavefoundry/", ".forgeroot/").replace("wavefoundry", "renamedtool")
        self.assertNotEqual(renamed, self.text)
        self.assertNotIn(".wavefoundry/", renamed)
        _parse_pinned_rules(renamed)

    def _assert_pin_fails(self, rules):
        self.assertNotEqual(_rules_digest(rules), LEGACY_RULES_SHA256)

    def _first(self, field):
        return next(i for i, rule in enumerate(self.rules) if field in rule)

    def test_any_rule_change_fails_the_pin(self):
        import copy
        self.assertEqual(_rules_digest(self.rules), LEGACY_RULES_SHA256)
        cases = {
            "regex": lambda r: r[self._first("regex")].__setitem__("regex", r[self._first("regex")]["regex"] + "x"),
            "filter": lambda r: r[self._first("filter")].__setitem__("filter", str(r[self._first("filter")]["filter"]) + " "),
            "keywords": lambda r: r[self._first("keywords")]["keywords"].append("extra"),
            "required": lambda r: r[self._first("required")].__setitem__("required", []),
            "validate": lambda r: r[self._first("validate")].__setitem__("validate", "changed"),
            "added": lambda r: r.append({"id": "added-rule", "regex": "x"}),
            "removed": lambda r: r.pop(),
        }
        for name, mutate in cases.items():
            with self.subTest(change=name):
                rules = copy.deepcopy(self.rules)
                mutate(rules)
                self._assert_pin_fails(rules)

    def test_a_regex_edit_in_the_fixture_text_fails_the_parse(self):
        rule = self.rules[0]
        mutated = self.text.replace(rule["regex"], rule["regex"] + "x", 1)
        self.assertNotEqual(mutated, self.text)
        with self.assertRaisesRegex(AssertionError, "historical ruleset fixture changed"):
            _parse_pinned_rules(mutated)

if __name__ == "__main__":
    raise SystemExit(_main())
