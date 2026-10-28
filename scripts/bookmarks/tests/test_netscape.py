from __future__ import annotations

import os
import unittest
from html.parser import HTMLParser

from scripts.bookmarks import model, netscape

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "Bookmarks.json")


class _ACounter(HTMLParser):
    def __init__(self):
        super().__init__()
        self.count = 0

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.count += 1


class NetscapeTests(unittest.TestCase):
    def setUp(self):
        self.roots = model.load_bookmarks(FIXTURE)

    def test_header_and_toolbar(self):
        html = netscape.to_netscape_html(self.roots)
        self.assertTrue(html.startswith("<!DOCTYPE NETSCAPE-Bookmark-file-1>"))
        self.assertIn('PERSONAL_TOOLBAR_FOLDER="true"', html)

    def test_escaping(self):
        node = self.roots["bar"].children[0].children[0]
        node.name = 'Tom & Jerry <"quoted">'
        node.url = "https://example.com/?a=1&b=2"
        html = netscape.to_netscape_html(self.roots)
        self.assertIn("Tom &amp; Jerry &lt;&quot;quoted&quot;&gt;", html)
        self.assertIn('HREF="https://example.com/?a=1&amp;b=2"', html)

    def test_add_date_seconds(self):
        self.assertIn('ADD_DATE="1655526400"', netscape.to_netscape_html(self.roots))

    def test_roundtrip_count(self):
        parser = _ACounter()
        parser.feed(netscape.to_netscape_html(self.roots))
        self.assertEqual(parser.count, 8)

    def test_snapshot_json_counts(self):
        snap = netscape.snapshot_json(self.roots)
        self.assertEqual(snap["counts"], {"bar": 3, "other": 0, "mobile": 5})
        self.assertEqual(len(snap["items"]), 8)


if __name__ == "__main__":
    unittest.main()
