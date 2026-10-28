from __future__ import annotations

import json
import os
import tempfile
import unittest

from scripts.bookmarks.decisions import Decision, format_cell, load_decisions, merge, parse_cell, save_decisions
from scripts.bookmarks.settings import load_settings

EXAMPLE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "settings.example.json")


def dec(action="file", folder="Gaming", source="agent", decided="2026-10-28"):
    return Decision(action=action, folder=folder, title=None, reason="", source=source, decided=decided)


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.s = load_settings(EXAMPLE)

    def test_parse_folder(self):
        d = parse_cell("Gaming", self.s)
        self.assertEqual((d.action, d.folder, d.title), ("file", "Gaming", None))

    def test_parse_work_subfolder(self):
        d = parse_cell("Work/Example Client | Kickoff deck", self.s)
        self.assertEqual((d.action, d.folder, d.title), ("file", "Work/Example Client", "Kickoff deck"))

    def test_parse_discard_and_undecided(self):
        self.assertEqual(parse_cell("discard", self.s).action, "discard")
        self.assertEqual(parse_cell("?", self.s).action, "undecided")
        self.assertEqual(parse_cell("", self.s).action, "undecided")

    def test_parse_rejects_unknown(self):
        self.assertEqual(parse_cell("Gamng", self.s), "unknown folder: Gamng")
        self.assertEqual(parse_cell("Work/Nope", self.s), "unknown folder: Work/Nope")
        self.assertEqual(parse_cell("Gaming/Sub", self.s), "unknown folder: Gaming/Sub")

    def test_format_roundtrip(self):
        for cell in ["Gaming", "Work/Example Client | Kickoff deck", "discard", "?"]:
            self.assertEqual(format_cell(parse_cell(cell, self.s)), cell)

    def test_merge_priority(self):
        base = {"g": dec(folder="Gaming", source="user", decided="2026-01-01")}
        self.assertEqual(merge(base, {"g": dec(folder="Fun", source="agent", decided="2026-12-01")})["g"].folder, "Gaming")
        base = {"g": dec(folder="Gaming", source="rule")}
        self.assertEqual(merge(base, {"g": dec(folder="Fun", source="agent", decided="2020-01-01")})["g"].folder, "Fun")
        base = {"g": dec(folder="Gaming", source="agent", decided="2026-10-01")}
        self.assertEqual(merge(base, {"g": dec(folder="Fun", source="agent", decided="2026-10-02")})["g"].folder, "Fun")
        self.assertEqual(merge(base, {"g": dec(folder="Fun", source="agent", decided="2026-09-01")})["g"].folder, "Gaming")

    def test_save_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "decisions.json")
            save_decisions(path, {"g": dec()})
            self.assertEqual(load_decisions(path)["g"].folder, "Gaming")
            json.load(open(path))
            self.assertFalse([f for f in os.listdir(d) if f.endswith(".tmp")])

    def test_load_missing_file_is_empty(self):
        self.assertEqual(load_decisions("/nonexistent/decisions.json"), {})


if __name__ == "__main__":
    unittest.main()
