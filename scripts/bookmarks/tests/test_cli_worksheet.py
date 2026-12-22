from __future__ import annotations

import json
import os
import tempfile
import unittest

from scripts.bookmarks import cli
from scripts.bookmarks.decisions import load_decisions

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "Bookmarks.json")
EXAMPLE = os.path.join(os.path.dirname(HERE), "settings.example.json")
G = "30000000-0000-4000-8000-00000000000{}".format


class WorksheetCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        s = json.load(open(EXAMPLE))
        s["decisions_path"] = os.path.join(self.tmp.name, "decisions.json")
        s["outputs_dir"] = self.tmp.name
        s["note_path"] = os.path.join(self.tmp.name, "Bookmarks.md")
        self.s = s
        self.settings = os.path.join(self.tmp.name, "settings.json")
        json.dump(s, open(self.settings, "w"))

    def tearDown(self):
        self.tmp.cleanup()

    def run_ws(self):
        return cli.main(["worksheet", "--settings", self.settings, "--bookmarks", FIXTURE])

    def test_seed_records_rule_decisions_and_writes_note(self):
        self.assertEqual(self.run_ws(), 0)
        d = load_decisions(self.s["decisions_path"])
        self.assertEqual(d[G(1)].reason, "already bookmarked")
        self.assertEqual(d[G(2)].reason, "search results")
        self.assertEqual(d[G(1)].source, "rule")
        self.assertNotIn(G(4), d)
        self.assertIn("## Unfiled: needs a decision", open(self.s["note_path"]).read())

    def test_user_edit_harvested_on_rerun(self):
        self.run_ws()
        note = self.s["note_path"]
        text = open(note).read()
        row = next(l for l in text.splitlines() if "search results" in l and l.startswith("| "))
        open(note, "w").write(text.replace(row, row.replace("discard <!--", "Learning <!--")))
        self.run_ws()
        d = load_decisions(self.s["decisions_path"])
        self.assertEqual((d[G(2)].action, d[G(2)].folder, d[G(2)].source), ("file", "Learning", "user"))
        self.assertIn("Learning <!-- tool:Learning -->", open(note).read())

    def test_invalid_user_edit_kept_visible_not_saved(self):
        self.run_ws()
        note = self.s["note_path"]
        text = open(note).read()
        row = next(l for l in text.splitlines() if "search results" in l and l.startswith("| "))
        open(note, "w").write(text.replace(row, row.replace("discard <!--", "Gamng <!--")))
        self.run_ws()
        self.assertEqual(load_decisions(self.s["decisions_path"])[G(2)].action, "discard")
        self.assertIn("⚠️ unknown folder: Gamng", open(note).read())


if __name__ == "__main__":
    unittest.main()
