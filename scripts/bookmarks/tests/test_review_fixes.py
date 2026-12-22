"""Regression tests for the final-review findings (C1, C2, I1-I4, M2, M8)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from scripts.bookmarks import cli, model, netscape
from scripts.bookmarks.build_import import apply_decisions, check_invariant
from scripts.bookmarks.decisions import Decision, load_decisions, save_decisions
from scripts.bookmarks.rules import triage
from scripts.bookmarks.settings import load_settings
from scripts.bookmarks.worksheet import harvest_note, render_note

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "Bookmarks.json")
EXAMPLE = os.path.join(os.path.dirname(HERE), "settings.example.json")
G = "30000000-0000-4000-8000-00000000000{}".format
TAB_ORIGIN = "Mobile Bookmarks/Tabs 2026-10-28"


class _Env:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        s = json.load(open(EXAMPLE))
        s.update(decisions_path=os.path.join(self.tmp.name, "decisions.json"), outputs_dir=self.tmp.name,
                 note_path=os.path.join(self.tmp.name, "Bookmarks.md"))
        self.s = s
        self.settings = os.path.join(self.tmp.name, "settings.json")
        json.dump(s, open(self.settings, "w"))

    def run(self, *argv):
        return cli.main([argv[0], "--settings", self.settings, "--bookmarks", FIXTURE, *argv[1:]])

    def edit_row(self, contains, old, new):
        text = open(self.s["note_path"]).read()
        row = next(l for l in text.splitlines() if contains in l and l.startswith("| "))
        open(self.s["note_path"], "w").write(text.replace(row, row.replace(old, new)))

    def imports(self):
        return [f for f in os.listdir(self.tmp.name) if f.startswith("import_")]


class NetscapeChromiumEscapingTests(unittest.TestCase):
    def setUp(self):
        self.roots = model.load_bookmarks(FIXTURE)
        self.node = self.roots["bar"].children[0].children[0]

    def test_apostrophe_uses_numeric_entity_chromium_decodes(self):
        self.node.name = "Tom's Guide"
        self.node.url = "https://en.wikipedia.org/wiki/Ender's_Game"
        html = netscape.to_netscape_html(self.roots)
        self.assertIn("Tom&#39;s Guide", html)
        self.assertIn('HREF="https://en.wikipedia.org/wiki/Ender&#39;s_Game"', html)
        self.assertNotIn("&#x27;", html)

    def test_newline_in_title_stays_on_one_line(self):
        self.node.name = "line one\nline two"
        html = netscape.to_netscape_html(self.roots)
        line = next(l for l in html.splitlines() if "line one" in l)
        self.assertIn("line one line two</A>", line)


class BuildImportReadsNoteTests(unittest.TestCase):
    def setUp(self):
        self.env = _Env()
        self.env.run("worksheet")

    def tearDown(self):
        self.env.tmp.cleanup()

    def test_invalid_override_blocks_import(self):
        self.env.edit_row("search results", "discard <!--", "Gamng <!--")
        self.env.run("worksheet")
        self.assertEqual(self.env.run("build-import"), 2)
        self.assertEqual(self.env.imports(), [])

    def test_unharvested_edit_blocks_import(self):
        self.env.edit_row("search results", "discard <!--", "Learning <!--")
        self.assertEqual(self.env.run("build-import"), 2)
        self.assertEqual(self.env.imports(), [])

    def test_harvested_edit_allows_import(self):
        self.env.edit_row("search results", "discard <!--", "Learning <!--")
        self.env.run("worksheet")
        self.assertEqual(self.env.run("build-import"), 0)


class RawPipeEditTests(unittest.TestCase):
    def test_unescaped_pipe_in_file_to_is_title(self):
        env = _Env()
        try:
            env.run("worksheet")
            env.edit_row("search results", "discard <!-- tool:discard -->", "Gaming | Better title <!-- tool:discard -->")
            got, errors = harvest_note(open(env.s["note_path"]).read(), load_settings(env.settings), "2026-10-28")
            self.assertEqual(errors, [])
            (d,) = got.values()
            self.assertEqual((d.folder, d.title), ("Gaming", "Better title"))
        finally:
            env.tmp.cleanup()


class MovedSinceDecidedTests(unittest.TestCase):
    def setUp(self):
        self.s = load_settings(EXAMPLE)
        self.roots = model.load_bookmarks(FIXTURE)

    def test_bookmark_moved_after_decision_is_left_alone(self):
        d = {G(2): Decision("discard", None, None, "search results", "rule", "2026-10-28", origin="Bookmarks Bar/Gaming")}
        out, m = apply_decisions(self.roots, d, self.s)
        self.assertEqual(m.discarded, 0)
        self.assertEqual(m.moved_since_decided, [G(2)])

    def test_decision_with_matching_origin_applies(self):
        d = {G(2): Decision("discard", None, None, "search results", "rule", "2026-10-28", origin=TAB_ORIGIN)}
        _, m = apply_decisions(self.roots, d, self.s)
        self.assertEqual(m.discarded, 1)

    def test_dedupe_discard_kept_when_twin_gone(self):
        # G(1) duplicates bar item ...0003; when every copy went only as a duplicate, one survives (the filed one).
        d = {G(1): Decision("discard", None, None, "already bookmarked", "rule", "2026-10-28", origin=TAB_ORIGIN),
             "10000000-0000-4000-8000-000000000003": Decision("discard", None, None, "duplicate tab", "rule",
                                                              "2026-10-28", origin="Bookmarks Bar/Old Stuff")}
        _, m = apply_decisions(self.roots, d, self.s)
        self.assertEqual(m.kept_no_twin, ["10000000-0000-4000-8000-000000000003"])
        self.assertEqual(m.discarded, 1)

    def test_dedupe_discard_follows_twin_judged_worthless(self):
        # The twin was discarded on its merits (by a person, an agent, or a non-dedupe rule): the url goes.
        for source, reason in (("user", ""), ("agent", ""), ("rule", "search results")):
            d = {G(1): Decision("discard", None, None, "already bookmarked", "rule", "2026-10-28", origin=TAB_ORIGIN),
                 "10000000-0000-4000-8000-000000000003": Decision("discard", None, None, reason, source, "2026-10-28",
                                                                  origin="Bookmarks Bar/Old Stuff")}
            _, m = apply_decisions(self.roots, d, self.s)
            self.assertEqual((m.kept_no_twin, m.discarded), ([], 2), source)

    def test_worksheet_drops_stale_rule_decisions(self):
        env = _Env()
        try:
            save_decisions(env.s["decisions_path"], {G(4): Decision("discard", None, None, "search results", "rule",
                                                                     "2026-01-01", origin=TAB_ORIGIN)})
            env.run("worksheet")
            self.assertNotIn(G(4), load_decisions(env.s["decisions_path"]))
        finally:
            env.tmp.cleanup()

    def test_decide_records_origin(self):
        env = _Env()
        try:
            batch = os.path.join(env.tmp.name, "b.json")
            json.dump({G(5): "Travel"}, open(batch, "w"))
            env.run("decide", "--batch", batch)
            self.assertEqual(load_decisions(env.s["decisions_path"])[G(5)].origin, TAB_ORIGIN)
        finally:
            env.tmp.cleanup()


class SnapshotNoOverwriteTests(unittest.TestCase):
    def test_two_snapshots_same_day_both_kept(self):
        with tempfile.TemporaryDirectory() as d:
            cli.main(["snapshot", "--bookmarks", FIXTURE, "--out-dir", d])
            cli.main(["snapshot", "--bookmarks", FIXTURE, "--out-dir", d])
            self.assertEqual(len([f for f in os.listdir(d) if f.endswith(".html")]), 2)


class InvariantTests(unittest.TestCase):
    def test_check_invariant_flags_lost_bookmark(self):
        before = model.load_bookmarks(FIXTURE)
        after = model.load_bookmarks(FIXTURE)
        after["bar"].children[0].children.pop()  # a bookmark vanishes without being discarded
        errors = check_invariant(before, after, discarded=set())
        self.assertTrue(errors)

    def test_check_invariant_passes_for_real_apply(self):
        roots = model.load_bookmarks(FIXTURE)
        d = {G(2): Decision("discard", None, None, "search results", "rule", "2026-10-28", origin=TAB_ORIGIN)}
        out, _ = apply_decisions(roots, d, load_settings(EXAMPLE))
        self.assertEqual(check_invariant(roots, out, discarded={G(2)}), [])


class MalformedUrlTests(unittest.TestCase):
    def test_bad_url_does_not_crash_rules_or_note(self):
        roots = model.load_bookmarks(FIXTURE)
        roots["mobile"].children[0].children[3].url = "http://[bad/"
        node = roots["mobile"].children[0].children[3]
        hits = triage([node], [])
        self.assertEqual(hits[node.guid].reason, "not a web page")
        render_note(roots, {}, hits, load_settings(EXAMPLE), "2026-10-28")


class VaultHygieneTests(unittest.TestCase):
    def test_titles_do_not_create_links_or_tags(self):
        roots = model.load_bookmarks(FIXTURE)
        roots["mobile"].children[0].children[3].name = "[[Some Note]] best #1 #tag"
        text = render_note(roots, {}, {}, load_settings(EXAMPLE), "2026-10-28")
        self.assertIn(r"\[\[Some Note\]\] best \#1 \#tag", text)
        self.assertNotIn("[[Some Note]]", text)


if __name__ == "__main__":
    unittest.main()
