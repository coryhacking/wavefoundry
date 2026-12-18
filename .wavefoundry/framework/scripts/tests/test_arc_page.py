"""Offline walkthrough rendering from the shared view model."""

from base64 import b64encode
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arc_markdown import ArcView, Delivery, Section
from arc_page import render


GUIDE = ArcView(
    "Community garden", "Planned", "2026-12-17", "abc123", "garden%20plan.md",
    "Initiative", "milestones",
    (Section("Decision", ("Use raised beds",)), Section("Next step", ("Invite neighbors",))),
    (), ("Choose site", "Plant seeds"),
)


class ArcPageTests(unittest.TestCase):
    def test_offline_fallback(self):
        page = render(GUIDE)
        self.assertEqual(page, render(GUIDE))
        for token in ("No milestones linked yet", "Initiative", "2026-12-17", "abc123",
                      'href="garden%20plan.md"', "Use raised beds", "Invite neighbors",
                      "<li>Choose site</li><li>Plant seeds</li>", "@media print"):
            self.assertIn(token, page)
        self.assertLess(page.index("Delivery milestones"), page.index("Next step"))
        self.assertNotRegex(page, r'https?://| src=')

    def test_policy_matches_exact_inline_assets(self):
        page = render(GUIDE)
        self.assertIn("default-src 'none'", page)
        for tag in ("script", "style"):
            asset, = re.findall(f"<{tag}>(.*?)</{tag}>", page, re.S)
            digest = b64encode(sha256(asset.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", page)

    def test_optional_duplicate_and_non_latin_headings(self):
        sections = tuple(Section(name, ("Choose site",) if name == "Workflow" else ("Soil",))
                         for name in ("Example", "Workflow", "Budget", "Budget", "庭"))
        page = render(replace(GUIDE, sections=sections))
        self.assertEqual(page.count("Choose site"), 1)
        self.assertEqual(page.count("Soil"), 4)
        ids = re.findall(' id="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertCountEqual(ids, re.findall('href="#([^"]+)"', page))

    def test_delivery_status_and_warning(self):
        waves = (Delivery("First", "Closed", "Planned", "Site visit", "../a%20b.md", "Conflict"),
                 Delivery("Second", "", "", "", "", "Missing record"))
        page = render(replace(GUIDE, waves=waves))
        for token in ('href="../a%20b.md"', "Closed", "Site visit", "Conflict",
                      "Unknown", "Missing record"):
            self.assertIn(token, page)
        self.assertNotIn('href=""', page)

    def test_untrusted_fields(self):
        bad = '"><img onerror=alert(1)>'
        wave = Delivery(bad, bad, bad, bad, "//example.org", bad)
        view = ArcView(bad, bad, bad, bad, "java\nscript:alert(1)", bad, bad,
                       (Section(bad, (bad,)),), (wave,), (bad,))
        page = render(view)
        self.assertIn("&lt;img", page)
        self.assertNotIn("<img", page)
        self.assertNotIn("example.org", page)
        self.assertNotIn("alert(1)\"", page)
        self.assertNotRegex(page, 'href="(?!#)')
