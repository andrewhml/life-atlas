from __future__ import annotations

import os
import unittest

from scripts.bookmarks import model
from scripts.bookmarks.decisions import Decision
from scripts.bookmarks.rules import RuleHit
from scripts.bookmarks.settings import load_settings
from scripts.bookmarks.worksheet import harvest_note, render_note

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "Bookmarks.json")
EXAMPLE = os.path.join(os.path.dirname(HERE), "settings.example.json")
G = "30000000-0000-4000-8000-00000000000{}".format


class WorksheetTests(unittest.TestCase):
    def setUp(self):
        self.s = load_settings(EXAMPLE)
        self.roots = model.load_bookmarks(FIXTURE)
        self.keys = model.key_map([n.guid for k in ("bar", "other", "mobile") for n in model.iter_urls(self.roots[k])])
        self.hits = {G(2): RuleHit("discard", "search results"), G(3): RuleHit("discard", "sign-in or checkout page")}
        self.decisions = {G(5): Decision("file", "Travel", "Travel tips", "", "agent", "2026-10-28")}

    def render(self, errors=None):
        return render_note(self.roots, self.decisions, self.hits, self.s, "2026-10-28", errors or {})

    def section(self, text, heading):
        body = text.split(heading, 1)[1].split("\n## ", 1)[0]
        return [l for l in body.splitlines() if l.startswith("| ") and not l.startswith("| Key")]

    def test_frontmatter(self):
        text = self.render()
        self.assertTrue(text.startswith("---\ntype: collection\n"))
        self.assertIn('up: "[[Life Atlas]]"', text)
        self.assertIn("maintained-by: claude", text)

    def test_sections_and_counts(self):
        text = self.render()
        self.assertEqual(len(self.section(text, "## Unfiled: proposed keep")), 1)
        self.assertEqual(len(self.section(text, "## Unfiled: needs a decision")), 2)
        self.assertEqual(len(self.section(text, "## Unfiled: proposed discard")), 2)
        self.assertIn("5 unfiled (keep 1, discard 2, undecided 2)", text)

    def test_pipe_and_newline_escaped(self):
        self.roots["mobile"].children[0].children[3].name = "a | b\nc"
        text = self.render()
        self.assertIn(r"a \| b c", text)
        row = next(l for l in self.section(text, "## Unfiled: needs a decision") if r"a \| b c" in l)
        edited = text.replace(row, row.replace("? <!-- tool:? -->", "Learning <!-- tool:? -->"))
        got, errors = harvest_note(edited, self.s, "2026-10-28")
        self.assertEqual(errors, [])
        self.assertEqual(got[self.keys[G(4)]].folder, "Learning")

    def test_query_stripped_in_note(self):
        self.roots["mobile"].children[0].children[3].url = "https://example.org/p?token=abc"
        text = self.render()
        self.assertIn("(https://example.org/p)", text)
        self.assertNotIn("token=abc", text)

    def test_harvest_user_edit(self):
        text = self.render()
        row = next(l for l in self.section(text, "## Unfiled: proposed discard") if self.keys[G(2)] in l)
        edited = text.replace(row, row.replace("discard <!-- tool:discard -->", "Gaming <!-- tool:discard -->"))
        got, errors = harvest_note(edited, self.s, "2026-10-28")
        self.assertEqual(errors, [])
        self.assertEqual(got[self.keys[G(2)]].action, "file")
        self.assertEqual(got[self.keys[G(2)]].source, "user")

    def test_harvest_untouched_rows_ignored(self):
        got, errors = harvest_note(self.render(), self.s, "2026-10-28")
        self.assertEqual((got, errors), ({}, []))

    def test_harvest_invalid_cell(self):
        text = self.render()
        row = next(l for l in self.section(text, "## Unfiled: proposed discard") if self.keys[G(2)] in l)
        edited = text.replace(row, row.replace("discard <!-- tool:discard -->", "Gamng <!-- tool:discard -->"))
        got, errors = harvest_note(edited, self.s, "2026-10-28")
        self.assertEqual(errors, [f"{self.keys[G(2)]}: unknown folder: Gamng"])
        self.assertNotIn(self.keys[G(2)], got)

    def test_invalid_cell_shown_with_warning(self):
        text = self.render({self.keys[G(2)]: ("Gamng", "unknown folder: Gamng")})
        row = next(l for l in text.splitlines() if self.keys[G(2)] in l)
        self.assertIn("⚠️ unknown folder: Gamng", row)
        self.assertIn("Gamng", row)

    def test_filed_section_groups_by_folder(self):
        text = self.render()
        self.assertIn("### Gaming", text)
        self.assertIn("### Old Stuff", text)


if __name__ == "__main__":
    unittest.main()
