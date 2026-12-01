import unittest

from journal import acknowledge, first_label, labels
from store import Store


class JournalTests(unittest.TestCase):
    def test_completed_acknowledgement_can_be_repeated(self):
        store = Store(["a", "b"])
        for _ in range(2):
            self.assertEqual(acknowledge(store, "a"), "a")
            self.assertEqual(store.receipts, {"a"})
            self.assertEqual(store.pending, {"b"})

    def test_interrupted_receipt_can_be_retried(self):
        store = Store(["a"])
        store.fail_record = True
        with self.assertRaises(OSError):
            acknowledge(store, "a")
        self.assertEqual(store.pending, {"a"})
        self.assertEqual(store.receipts, set())

        store.fail_record = False
        self.assertEqual(acknowledge(store, "a"), "a")
        self.assertEqual(store.pending, set())
        self.assertEqual(store.receipts, {"a"})

    def test_label_readers_preserve_order(self):
        entries = [{"label": "b"}, {"label": "a"}]
        self.assertEqual(labels(entries), ["b", "a"])
        self.assertEqual(first_label(entries), "b")
