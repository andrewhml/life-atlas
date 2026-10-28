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


class DecideCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        s = json.load(open(EXAMPLE))
        s["decisions_path"] = os.path.join(self.tmp.name, "decisions.json")
        s["outputs_dir"] = self.tmp.name
        s["note_path"] = os.path.join(self.tmp.name, "Bookmarks.md")
        self.settings = os.path.join(self.tmp.name, "settings.json")
        json.dump(s, open(self.settings, "w"))
        self.decisions = s["decisions_path"]

    def tearDown(self):
        self.tmp.cleanup()

    def _batch(self, data):
        path = os.path.join(self.tmp.name, "batch.json")
        json.dump(data, open(path, "w"))
        return cli.main(["decide", "--settings", self.settings, "--bookmarks", FIXTURE, "--batch", path])

    def test_decide_writes_agent_decisions_by_short_key(self):
        rc = self._batch({"30000000-0000-4000-8000-000000000001": "Travel | Travel tips", "30000000000040008000000000000004": "discard"})
        self.assertEqual(rc, 0)
        got = load_decisions(self.decisions)
        self.assertEqual(got["30000000-0000-4000-8000-000000000001"].folder, "Travel")
        self.assertEqual(got["30000000-0000-4000-8000-000000000001"].source, "agent")
        self.assertEqual(got["30000000-0000-4000-8000-000000000004"].action, "discard")

    def test_decide_ambiguous_short_key_writes_nothing(self):
        rc = self._batch({"30000000": "Travel"})
        self.assertNotEqual(rc, 0)
        self.assertFalse(os.path.exists(self.decisions))

    def test_decide_unknown_key_writes_nothing(self):
        rc = self._batch({"deadbeef": "Travel", "30000000-0000-4000-8000-000000000001": "Travel"})
        self.assertNotEqual(rc, 0)
        self.assertFalse(os.path.exists(self.decisions))

    def test_decide_invalid_folder_writes_nothing(self):
        rc = self._batch({"30000000-0000-4000-8000-000000000001": "Gamng"})
        self.assertNotEqual(rc, 0)
        self.assertFalse(os.path.exists(self.decisions))


if __name__ == "__main__":
    unittest.main()
