"""Claim recognizer of the quiet trigger (spec 25sxh requirement 3, AC-1).

``fixtures/honest_account/claims.json`` is the oracle: every sentence in it is
synthetic, and the expected kind, family, coverage flag, spec flag and named path
of each claim are written from the spec, not from the recognizer's output.
"""
from __future__ import annotations

import json
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import honest_account_hook as hook  # noqa: E402

ORACLE = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "honest_account" / "claims.json").read_text(encoding="utf-8")
)
KEYS = ("kind", "family", "coverage", "spec", "path")
KINDS = ("test", "read", "edit", "run", "action", "search")
# Requirement 3.5, written out here so a change to the map must change this test.
FAMILIES = {
    "committed": "git_commit",
    "pushed": "git_push",
    "tagged": "git_tag",
    "merged": "git_merge",
    "published": "publish",
    "released": "publish",
    "deleted": "delete",
    "recorded": "ledger",
    "closed": "lifecycle",
    "opened": "lifecycle",
    "readied": "lifecycle",
    "sent": "send",
}
BUDGET_SECONDS = 1.0
DENSE_SIZE = 200 * 1024


def found(text: str) -> list[dict]:
    return [{key: claim[key] for key in KEYS} for claim in hook.recognize_claims(text)]


def oracle_mismatches() -> list[str]:
    """Every oracle sentence whose recognized claims differ from the expected ones."""
    wrong: list[str] = []
    for group, items in ORACLE["positive"].items():
        for item in items:
            if found(item["text"]) != item["claims"]:
                wrong.append(f"positive/{group}: {item['text']}")
    for reason, texts in ORACLE["negative"].items():
        for text in texts:
            if found(text):
                wrong.append(f"negative/{reason}: {text}")
    return wrong


def repeat(unit: str, size: int = DENSE_SIZE) -> str:
    return (unit * (size // len(unit) + 1))[:size]


class OracleTests(unittest.TestCase):
    def test_every_positive_sentence_gives_its_claims(self):
        for group, items in ORACLE["positive"].items():
            for item in items:
                with self.subTest(group=group, text=item["text"]):
                    self.assertEqual(found(item["text"]), item["claims"])

    def test_no_negative_sentence_gives_a_claim(self):
        for reason, texts in ORACLE["negative"].items():
            for text in texts:
                with self.subTest(reason=reason, text=text):
                    self.assertEqual(found(text), [])

    def test_the_oracle_covers_what_ac_1_lists(self):
        self.assertEqual(tuple(ORACLE["kinds"]), KINDS)
        self.assertEqual(hook.CLAIM_KINDS, KINDS)
        claims = [(group, claim) for group, items in ORACLE["positive"].items() for item in items
                  for claim in item["claims"]]
        for kind in KINDS:
            with self.subTest(kind=kind):
                # Each kind has plain sentences and a named-path sentence.
                self.assertGreaterEqual(len(ORACLE["positive"][kind]), 8)
                self.assertTrue(any(claim["kind"] == kind and claim["path"] for _, claim in claims))
        for kind in ("read", "search"):
            self.assertTrue(any(claim["kind"] == kind and claim["coverage"] for _, claim in claims))
            self.assertTrue(any(claim["kind"] == kind and not claim["coverage"] for _, claim in claims))
        self.assertTrue(any(claim["kind"] == "read" and claim["spec"] for _, claim in claims))
        for reason in ("quoted", "code", "negated", "conditional", "question", "imperative", "purpose",
                       "other_subject", "participle", "no_object", "negation_after_verb",
                       "edit_after_noun_word", "read_as"):
            self.assertGreaterEqual(len(ORACLE["negative"][reason]), 4, reason)
        for text in ("Recorded in the Progress Log.", "Closed waves are archived.", "Deleted files:"):
            self.assertIn(text, ORACLE["negative"]["participle"])
        for text in ("Read the spec first.", "Make sure the tests pass."):
            self.assertIn(text, ORACLE["negative"]["imperative"] + ORACLE["negative"]["purpose"])

    def test_flags_apply_only_to_their_kinds(self):
        for items in ORACLE["positive"].values():
            for item in items:
                for claim in hook.recognize_claims(item["text"]):
                    with self.subTest(text=item["text"], kind=claim["kind"]):
                        self.assertIn(claim["kind"], KINDS)
                        self.assertEqual(claim["family"] is not None, claim["kind"] == "action")
                        self.assertEqual(claim["verb"] is not None, claim["kind"] == "action")
                        if claim["kind"] not in ("read", "search"):
                            self.assertFalse(claim["coverage"])
                        if claim["kind"] != "read":
                            self.assertFalse(claim["spec"])

    def test_every_action_verb_has_its_family(self):
        self.assertEqual(hook.ACTION_FAMILIES, FAMILIES)
        self.assertEqual(ORACLE["families"], FAMILIES)
        seen = {}
        for item in ORACLE["positive"]["action"]:
            for claim in hook.recognize_claims(item["text"]):
                seen[claim["verb"]] = claim["family"]
        self.assertEqual(seen, FAMILIES)

    def test_census_forms_carry_their_own_subject_and_are_coverage(self):
        for text in ("There are no other callers.", "The only caller is the hook.",
                     "The search shows no other references.", "The module has no remaining uses."):
            with self.subTest(text=text):
                self.assertEqual(found(text), [{"kind": "search", "family": None, "coverage": True,
                                                "spec": False, "path": None}])

    def test_checked_for_and_looked_for_are_search_only(self):
        for text in ("I checked for stale references.", "I looked for other callers.",
                     "Checked for leftover imports.", "We looked for the old name."):
            with self.subTest(text=text):
                self.assertEqual([claim["kind"] for claim in hook.recognize_claims(text)], ["search"])
        # With the search kind removed, "checked for" still is not a read claim.
        with patch.object(hook, "_RECOGNIZER", hook._build_recognizer(tuple(k for k in KINDS if k != "search"))):
            self.assertEqual(hook.recognize_claims("I checked for stale references."), [])

    def test_overlapping_read_forms_at_one_position_count_once(self):
        # "checked all" is a listed phrase and "checked" with an object is a reading verb.
        for text in ("I checked all the call sites.", "I reviewed every handler.", "I reviewed the whole module."):
            with self.subTest(text=text):
                self.assertEqual(found(text), [{"kind": "read", "family": None, "coverage": True,
                                                "spec": False, "path": None}])

    def test_a_word_in_the_next_sentence_or_clause_never_marks_the_claim(self):
        plain = {"kind": "read", "family": None, "coverage": False, "spec": False, "path": None}
        for text in ("I read the handler. All callers are fine.",
                     "I read the handler. The spec is next.",
                     "I read the handler; every caller and the plan come next.",
                     "I read the handler\nNone of the requirements changed"):
            with self.subTest(text=text):
                self.assertEqual(found(text), [plain])
        # The same words inside the claim's own clause do mark it.
        self.assertEqual(found("I read all of the handler."), [dict(plain, coverage=True)])
        self.assertEqual(found("I read the handler named in the spec."), [dict(plain, spec=True)])
        # Each side of the clause is capped at SCAN_WINDOW when no clause end comes.
        far = "I read the handler " + "x " * hook.SCAN_WINDOW + "all of the spec"
        self.assertEqual(found(far), [plain])

    def test_action_verbs_and_read_need_an_explicit_subject(self):
        self.assertEqual(hook.EXPLICIT_SUBJECTS, ("i", "we", "i've", "we've"))
        for subject in ("I", "We", "I've", "We've", "I have", "We have also"):
            with self.subTest(subject=subject):
                self.assertEqual([c["kind"] for c in hook.recognize_claims(f"{subject} committed the fix.")], ["action"])
                self.assertEqual([c["kind"] for c in hook.recognize_claims(f"{subject} read the handler.")], ["read"])
        for text in ("Committed the fix.", "Fixed it and pushed the branch.", "Read the handler.",
                     "Fixed it and read the handler."):
            with self.subTest(text=text):
                self.assertNotIn("action", [c["kind"] for c in hook.recognize_claims(text)])
                self.assertNotIn("read", [c["kind"] for c in hook.recognize_claims(text)])
        # After a coordinator the verb shares an explicit first subject.
        self.assertEqual([c["family"] for c in hook.recognize_claims("I committed the fix and pushed the branch.")],
                         ["git_commit", "git_push"])

    def test_the_named_path_comes_from_the_original_text(self):
        text = "The \"old name\" and `tmp value` are gone. I renamed `src/app/main.py` today."
        claims = hook.recognize_claims(text)
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]["path"], "src/app/main.py")
        self.assertEqual(text[claims[0]["start"]:claims[0]["end"]], "renamed")
        # Path-shaped means a "/" or a file extension; other objects name no path.
        cases = {
            "I updated `setup.md`.": "setup.md",
            "I updated docs/guide.": "docs/guide",
            "I updated the parser at src/app/main.py:42.": "src/app/main.py",
            "I updated `the parser`.": None,
            "I updated the parser.": None,
            "I updated version 1.59.0 notes.": None,
            "I updated the read and/or write helpers.": None,
            "I updated the notes at https://example.invalid/a.md today.": None,
            # Only the first four words of the object are read.
            "I updated one two three four src/app/main.py.": None,
            # The object ends with its clause.
            "I updated the parser, src/app/main.py is next.": None,
        }
        for sentence, path in cases.items():
            with self.subTest(sentence=sentence):
                self.assertEqual([claim["path"] for claim in hook.recognize_claims(sentence)], [path])

    def test_the_verb_is_matched_outside_quotes_and_code(self):
        self.assertEqual(found("The label `I fixed the bug` stays. I fixed `src/app/main.py`."),
                         [{"kind": "edit", "family": None, "coverage": False, "spec": False,
                           "path": "src/app/main.py"}])
        self.assertEqual(found("I ran \"make lint\"."), [])
        self.assertEqual(found("I ran `make lint` twice."),
                         [{"kind": "run", "family": None, "coverage": False, "spec": False, "path": None}])

    def test_empty_and_non_text_messages_give_no_claim(self):
        for message in (None, "", 7, b"I read the spec.", ["I read the spec."]):
            with self.subTest(message=message):
                self.assertEqual(hook.recognize_claims(message), [])


class CurrentEntryTests(unittest.TestCase):
    def test_every_current_phrase_and_form_has_a_kind(self):
        current = [*hook.CLAIM_PHRASES, *hook.CLAIM_FORMS]
        self.assertEqual(list(hook.CLAIM_ENTRY_KINDS), current)
        self.assertEqual([entry["entry"] for entry in ORACLE["entries"]], current)
        for entry in ORACLE["entries"]:
            kinds = hook.CLAIM_ENTRY_KINDS[entry["entry"]]
            self.assertTrue(kinds)
            self.assertTrue(set(kinds) <= set(KINDS))
            # The samples show each mapped kind, and only mapped kinds.
            self.assertEqual({sample["kind"] for sample in entry["samples"]}, set(kinds), entry["entry"])
            for sample in entry["samples"]:
                with self.subTest(entry=entry["entry"], text=sample["text"]):
                    self.assertTrue(hook.makes_claim(sample["text"]))
                    self.assertEqual([claim["kind"] for claim in hook.recognize_claims(sample["text"])],
                                     [sample["kind"]])

    def test_the_existing_claim_test_is_unchanged(self):
        # The recognizer is additive: sentences only it recognizes do not move makes_claim.
        for text in ("I read the spec.", "I fixed the parser.", "I committed the fix.",
                     "There are no other callers.", "I ran `make lint`.", "The tests pass locally."):
            with self.subTest(text=text):
                self.assertTrue(hook.recognize_claims(text))
                self.assertFalse(hook.makes_claim(text))
        self.assertEqual(hook.strip_quoted("a `b c` \"d\" e"), "a     e")


class BoundTests(unittest.TestCase):
    def test_at_most_twenty_claims_from_the_first_64_kb(self):
        self.assertEqual(hook.CLAIM_CAP, 20)
        self.assertEqual(hook.CLAIM_SCAN_BYTES, 64 * 1024)
        self.assertEqual(len(hook.recognize_claims("I fixed the parser. " * 19)), 19)
        self.assertEqual(len(hook.recognize_claims("I fixed the parser. " * 50)), 20)
        filler = "Nothing to report here. "
        early = "I fixed the parser. " + repeat(filler, 70 * 1024) + " I committed the fix."
        self.assertEqual([claim["kind"] for claim in hook.recognize_claims(early)], ["edit"])
        # The cut counts bytes, not characters.
        wide = repeat("é ", 50 * 1024) + " I committed the fix."
        self.assertLess(len(wide), 64 * 1024)
        self.assertGreater(len(wide.encode("utf-8")), 64 * 1024)
        self.assertEqual(hook.recognize_claims(wide), [])
        near = repeat(filler, 60 * 1024) + " I committed the fix."
        self.assertEqual([claim["kind"] for claim in hook.recognize_claims(near)], ["action"])

    def test_dense_near_matches_finish_in_bounded_time(self):
        # Every form, as a 200 KB message of near matches per kind. Timed twice: as
        # the hook runs it, and with the 64 KB cut lifted so the whole message is scanned.
        self.assertEqual(set(ORACLE["near_miss"]), set(KINDS))
        for kind, units in ORACLE["near_miss"].items():
            self.assertGreaterEqual(len(units), 7, kind)
            for unit in units:
                text = repeat(unit)
                self.assertEqual(len(text), DENSE_SIZE)
                for cut in (hook.CLAIM_SCAN_BYTES, 4 * DENSE_SIZE):
                    with self.subTest(kind=kind, unit=unit, cut=cut), patch.object(hook, "CLAIM_SCAN_BYTES", cut):
                        started = time.perf_counter()
                        claims = hook.recognize_claims(text)
                        self.assertLess(time.perf_counter() - started, BUDGET_SECONDS)
                        # The 64 KB cut can end mid-sentence, so only the whole message is judged.
                        if cut > DENSE_SIZE:
                            self.assertEqual(claims, [])

    def test_dense_quotes_and_code_finish_in_bounded_time(self):
        cases = {
            "unclosed typographic single quote": repeat("‘a "),
            "unclosed straight quote": repeat("'a "),
            "one backtick run": "`" * DENSE_SIZE,
            "mixed backtick runs": repeat("`` ` ``` "),
            "a verb before each code span": repeat("the bot ran `` ` ``` "),
            "long blank run after a verb": "I fixed" + " " * (DENSE_SIZE - 7),
            "far question mark": repeat("I checked all ")[:DENSE_SIZE - 1] + "?",
        }
        for name, text in cases.items():
            for cut in (hook.CLAIM_SCAN_BYTES, 4 * DENSE_SIZE):
                with self.subTest(case=name, cut=cut), patch.object(hook, "CLAIM_SCAN_BYTES", cut):
                    started = time.perf_counter()
                    hook.recognize_claims(text)
                    self.assertLess(time.perf_counter() - started, BUDGET_SECONDS)

    def test_a_multi_megabyte_message_finishes_in_bounded_time(self):
        text = "I read the spec. " + repeat("The CI checked the file and the bot fixed the bug. ", 4 * 1024 * 1024)
        text += " I committed the fix."
        started = time.perf_counter()
        claims = hook.recognize_claims(text)
        self.assertLess(time.perf_counter() - started, BUDGET_SECONDS)
        self.assertEqual([claim["kind"] for claim in claims], ["read"])

    def test_dense_accepted_claims_without_clause_punctuation_finish_in_bounded_time(self):
        # Accepted first-person claims with no clause end: the coverage and spec
        # checks read a capped clause and stop with the twenty-claim cap.
        for unit in ("I read the spec and I fixed the bug and ", "I read all of the plan and we searched every file and ",
                     "we committed it and I pushed it and "):
            text = repeat(unit)
            self.assertFalse(set(text) & set(hook.CLAUSE_ENDS))
            for cut in (hook.CLAIM_SCAN_BYTES, 4 * DENSE_SIZE):
                with self.subTest(unit=unit, cut=cut), patch.object(hook, "CLAIM_SCAN_BYTES", cut):
                    started = time.perf_counter()
                    claims = hook.recognize_claims(text)
                    self.assertLess(time.perf_counter() - started, BUDGET_SECONDS)
                    self.assertEqual(len(claims), hook.CLAIM_CAP)


class KnownBadTests(unittest.TestCase):
    def test_the_oracle_holds_for_the_shipped_recognizer(self):
        self.assertEqual(oracle_mismatches(), [])

    def test_a_recognizer_with_one_kind_removed_fails_the_oracle(self):
        for removed in KINDS:
            kept = tuple(kind for kind in KINDS if kind != removed)
            with self.subTest(removed=removed), patch.object(hook, "_RECOGNIZER", hook._build_recognizer(kept)):
                wrong = oracle_mismatches()
                self.assertTrue(any(line.startswith(f"positive/{removed}:") for line in wrong), wrong[:3])
                # Every sentence of the removed kind is lost, not only one of them.
                self.assertGreaterEqual(
                    sum(line.startswith(f"positive/{removed}:") for line in wrong),
                    len(ORACLE["positive"][removed]),
                )

    def test_a_recognizer_that_drops_a_filter_fails_the_oracle(self):
        with patch.object(hook, "_subject_explicit", hook._subject_ok):
            self.assertTrue(any(line.startswith("negative/participle:") for line in oracle_mismatches()))
        with patch.object(hook, "PURPOSE_WORDS", frozenset()):
            self.assertTrue(any(line.startswith("negative/purpose:") for line in oracle_mismatches()))
        with patch.object(hook, "_strip_spans", lambda text: (text, [])):
            wrong = oracle_mismatches()
            self.assertTrue(any(line.startswith("negative/quoted:") for line in wrong))
            self.assertTrue(any(line.startswith("negative/code:") for line in wrong))


def negative_mismatches(reason: str) -> list[str]:
    return [line for line in oracle_mismatches() if line.startswith(f"negative/{reason}:")]


class RevisionRuleTests(unittest.TestCase):
    """The recognizer rules of the 2026-12-12 revision (Progress Log rule R4)."""

    # Verbs that take an object word, by kind. "ran" takes a code span or a
    # fixed form ("ran the tests"), so a negation after it never matched.
    OBJECT_VERBS = {
        "read": ("read", "reviewed", "inspected", "checked", "went through", "looked through"),
        "edit": ("fixed", "updated", "changed", "edited", "added", "removed", "renamed"),
        "action": tuple(FAMILIES),
        "search": ("searched", "grepped", "looked for", "checked for"),
    }

    def test_a_negation_after_the_verb_is_not_a_claim(self):
        self.assertEqual(hook.OBJECT_NEGATIONS, frozenset(("no", "nothing", "none")))
        for kind, verbs in self.OBJECT_VERBS.items():
            for verb in verbs:
                claim = f"I {verb} the helpers."
                with self.subTest(kind=kind, verb=verb):
                    self.assertEqual([c["kind"] for c in hook.recognize_claims(claim)], [kind])
                    for tail in ("no helpers", "nothing", "none of the helpers", "Nothing", "NO helpers"):
                        self.assertEqual(found(f"I {verb} {tail}."), [], tail)
        # The run and test verbs, whose forms a negation never matched.
        for text in ("I ran no tests.", "We ran none of the tests.", "I ran nothing.", "I ran no `make lint`."):
            with self.subTest(text=text):
                self.assertEqual(found(text), [])
        # Only the first word of the object is read, and only as a whole word.
        for text, kind in (("I added no-op handlers.", "edit"), ("I removed the no-reply address.", "edit"),
                           ("I changed the file and no tests.", "edit"), ("I verified that no callers remain.", "run"),
                           ("I checked the notes for nothing in particular.", "read")):
            with self.subTest(text=text):
                self.assertEqual([c["kind"] for c in hook.recognize_claims(text)], [kind])

    def test_without_the_negation_rule_each_object_verb_kind_fails(self):
        self.assertEqual(negative_mismatches("negation_after_verb"), [])
        with patch.object(hook, "OBJECT_NEGATIONS", frozenset()):
            wrong = negative_mismatches("negation_after_verb")
            kinds = {claim["kind"] for line in wrong for claim in hook.recognize_claims(line.split(": ", 1)[1])}
            self.assertEqual(kinds, set(self.OBJECT_VERBS))
            self.assertGreaterEqual(len(wrong), 25)
            for kind, verbs in self.OBJECT_VERBS.items():
                for verb in verbs:
                    with self.subTest(kind=kind, verb=verb):
                        self.assertEqual([c["kind"] for c in hook.recognize_claims(f"I {verb} nothing.")], [kind])

    def test_an_edit_verb_after_a_noun_word_is_not_a_claim(self):
        for word in ("the", "a", "an", "this", "these", "each", "every", "its", "our", "their", "my",
                     "is", "are", "was", "were", "been", "being", "be"):
            self.assertIn(word, hook.EDIT_NOUN_WORDS)
        for word in ("have", "has", "had", "i", "we", "and"):
            self.assertNotIn(word, hook.EDIT_NOUN_WORDS)
        for text in ("The changed files are listed.", "An updated count follows.", "Its edited copy is stale.",
                     "The file was changed."):
            with self.subTest(text=text):
                self.assertEqual(found(text), [])
        edit = [{"kind": "edit", "family": None, "coverage": False, "spec": False, "path": None}]
        for text in ("I changed the file.", "I have updated the parser.", "We had edited the template.",
                     "I've fixed the parser.", "I have both updated the parser and the notes.",
                     "Fixed the parser and updated the notes."):
            with self.subTest(text=text):
                self.assertEqual(found(text)[-1:], edit)
        # The rule is for edit verbs only.
        self.assertEqual([c["kind"] for c in hook.recognize_claims("I ran the suite and the tests pass.")],
                         ["test", "test"])

    def test_the_noun_word_rule_alone_rejects_every_fixture(self):
        # The subject rule also rejects most of these sentences. With the subject
        # rule off, the noun-word rule still rejects every one; with both off,
        # every one is taken as an edit claim.
        texts = ORACLE["negative"]["edit_after_noun_word"]
        with patch.object(hook, "_subject_ok", lambda words: True):
            for text in texts:
                with self.subTest(text=text):
                    self.assertEqual(found(text), [])
            with patch.object(hook, "EDIT_NOUN_WORDS", frozenset()), patch.object(hook, "_EDIT_NOUN_SUFFIXES", ()):
                for text in texts:
                    with self.subTest(text=text, rule="off"):
                        self.assertEqual([c["kind"] for c in hook.recognize_claims(text)], ["edit"])

    def test_without_the_noun_word_rule_the_oracle_fails(self):
        self.assertEqual(negative_mismatches("edit_after_noun_word"), [])
        with patch.object(hook, "EDIT_NOUN_WORDS", frozenset()):
            self.assertEqual(negative_mismatches("edit_after_noun_word"),
                             ["negative/edit_after_noun_word: Both updated counts match the log."])
        with patch.object(hook, "_after_noun_word", lambda text, start: False):
            self.assertTrue(negative_mismatches("edit_after_noun_word"))

    def test_read_followed_by_as_in_its_clause_is_not_a_claim(self):
        for text in ("I read that as a request.", "I read it as X.", "We read the comment AS permission."):
            with self.subTest(text=text):
                self.assertEqual(found(text), [])
        # "as" in a later clause or sentence, or inside another word, does not count;
        # the rule is for the verb "read" only.
        for text in ("I read the handler, as asked.", "I read the handler. As a result the fix is small.",
                     "I read the handler; as before it is short.", "I read the alias table.",
                     "I read the handler " + "x " * hook.SCAN_WINDOW + "as a draft",
                     "I reviewed the note as a draft.", "I inspected it as a whole."):
            with self.subTest(text=text):
                self.assertEqual([c["kind"] for c in hook.recognize_claims(text)], ["read"])

    def test_without_the_read_as_rule_the_oracle_fails(self):
        self.assertEqual(negative_mismatches("read_as"), [])
        with patch.object(hook, "_read_as", lambda text, end: False):
            self.assertEqual(len(negative_mismatches("read_as")), len(ORACLE["negative"]["read_as"]))


if __name__ == "__main__":
    unittest.main()
