from __future__ import annotations

import os
import unittest

from scripts.bookmarks import model

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "Bookmarks.json")


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.roots = model.load_bookmarks(FIXTURE)

    def test_load_roots(self):
        self.assertEqual(set(self.roots), {"bar", "other", "mobile"})
        self.assertEqual(self.roots["mobile"].children[0].name, "Tabs 2026-10-28")

    def test_paths(self):
        wiki = next(n for n in model.iter_urls(self.roots["bar"]) if n.name == "Game Wiki")
        self.assertEqual(wiki.path, ("Bookmarks Bar", "Gaming"))

    def test_iter_urls_counts(self):
        self.assertEqual(len(list(model.iter_urls(self.roots["bar"]))), 3)
        self.assertEqual(len(list(model.iter_urls(self.roots["mobile"]))), 5)

    def test_short_key(self):
        self.assertEqual(model.short_key("0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"), "0f1e2d3c")

    def test_key_map_unique_and_short_when_possible(self):
        keys = model.key_map(["abcdef12-0000-0000-0000-000000000001", "abcdef12-0000-0000-0000-000000000002",
                              "12345678-0000-0000-0000-000000000003"])
        self.assertEqual(keys["12345678-0000-0000-0000-000000000003"], "12345678")
        self.assertEqual(len(set(keys.values())), 3)
        self.assertTrue(keys["abcdef12-0000-0000-0000-000000000001"].startswith("abcdef12"))

    def test_normalize_url_equivalence(self):
        self.assertEqual(
            model.normalize_url("http://www.example.com/a/?utm_source=x#top"),
            model.normalize_url("https://example.com/a"),
        )

    def test_normalize_keeps_meaningful_query(self):
        self.assertNotEqual(
            model.normalize_url("https://example.com/s?q=1"),
            model.normalize_url("https://example.com/s?q=2"),
        )

    def test_strip_query(self):
        self.assertEqual(model.strip_query("https://example.com/p?token=abc#x"), "https://example.com/p")


if __name__ == "__main__":
    unittest.main()
