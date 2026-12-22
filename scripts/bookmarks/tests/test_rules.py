from __future__ import annotations

import unittest

from scripts.bookmarks.model import Node
from scripts.bookmarks.rules import triage

_n = 0


def url(u: str) -> Node:
    global _n
    _n += 1
    return Node(guid=f"g{_n}", kind="url", name=u, url=u, date_added=0)


def reason(u: str, existing=()) -> str:
    c = url(u)
    hit = triage([c], [url(e) for e in existing]).get(c.guid)
    return hit.reason if hit else None


class RuleTests(unittest.TestCase):
    def test_not_web_page(self):
        self.assertEqual(reason("brave://settings"), "not a web page")
        self.assertEqual(reason("about:blank"), "not a web page")

    def test_already_bookmarked(self):
        self.assertEqual(reason("https://example.org/x", existing=["https://example.org/x"]), "already bookmarked")

    def test_near_duplicate_existing(self):
        self.assertEqual(reason("http://www.example.com/a/?utm_source=x", existing=["https://example.com/a"]),
                         "already bookmarked")

    def test_duplicate_tab(self):
        a, b = url("https://example.org/p"), url("https://example.org/p/")
        hits = triage([a, b], [])
        self.assertNotIn(a.guid, hits)
        self.assertEqual(hits[b.guid].reason, "duplicate tab")

    def test_search_results(self):
        for u in ["https://www.google.com/search?q=x", "https://www.google.co.uk/search?q=x",
                  "https://www.bing.com/search?q=x", "https://duckduckgo.com/?q=x",
                  "https://search.brave.com/search?q=x", "https://www.youtube.com/results?search_query=x",
                  "https://www.amazon.com/s?k=widget"]:
            self.assertEqual(reason(u), "search results", u)

    def test_first_match_wins(self):
        a, b = url("https://www.google.com/search?q=dup"), url("https://www.google.com/search?q=dup")
        hits = triage([a, b], [])
        self.assertEqual(hits[a.guid].reason, "search results")
        self.assertEqual(hits[b.guid].reason, "duplicate tab")

    def test_sign_in_or_checkout(self):
        for u in ["https://shop.example.net/login?next=/", "https://example.net/account/sign-in",
                  "https://example.net/checkout", "https://example.net/cart", "https://accounts.google.com/v3/x",
                  "https://appleid.apple.com/", "https://login.example.com/"]:
            self.assertEqual(reason(u), "sign-in or checkout page", u)

    def test_feed(self):
        for u in ["https://x.com/", "https://twitter.com", "https://www.instagram.com/",
                  "https://www.reddit.com/", "https://www.linkedin.com/feed/", "https://news.ycombinator.com/"]:
            self.assertEqual(reason(u), "feed, not a page", u)

    def test_specific_post_not_feed(self):
        self.assertIsNone(reason("https://x.com/someone/status/123"))

    def test_redirect(self):
        for u in ["https://t.co/abc", "https://l.facebook.com/l.php?u=x", "https://out.reddit.com/t3_x",
                  "https://click.example.com/r/1", "https://links.example.com/u/2"]:
            self.assertEqual(reason(u), "redirect link", u)

    def test_keeps_normal_article(self):
        self.assertIsNone(reason("https://example.org/guide/setup"))


if __name__ == "__main__":
    unittest.main()
