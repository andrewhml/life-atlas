from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest

from scripts.bookmarks import cli, model
from scripts.bookmarks.build_import import apply_decisions, validate
from scripts.bookmarks.decisions import Decision, save_decisions
from scripts.bookmarks.settings import load_settings

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "Bookmarks.json")
EXAMPLE = os.path.join(os.path.dirname(HERE), "settings.example.json")
G = "30000000-0000-4000-8000-00000000000{}".format


def file_to(folder, title=None):
    return Decision("file", folder, title, "", "agent", "2026-10-28")


DISCARD = Decision("discard", None, None, "search results", "rule", "2026-10-28")


def find(roots, guid):
    for k in ("bar", "other", "mobile"):
        for n in model.iter_urls(roots[k]):
            if n.guid == guid:
                return n
    return None


def names(folder):
    return [c.name for c in folder.children]


class BuildImportTests(unittest.TestCase):
    def setUp(self):
        self.s = load_settings(EXAMPLE)
        self.roots = model.load_bookmarks(FIXTURE)

    def test_discard_and_move(self):
        d = {G(2): DISCARD, G(3): DISCARD, G(5): file_to("Gaming", "Game: Wiki")}
        out, m = apply_decisions(self.roots, d, self.s)
        self.assertEqual((m.before, m.after, m.moved, m.retitled, m.discarded), (8, 6, 1, 1, 2))
        node = find(out, G(5))
        self.assertEqual((node.path, node.name), (("Bookmarks Bar", "Gaming"), "Game: Wiki"))

    def test_creates_missing_scheme_folder_in_order(self):
        self.roots["bar"].children.append(model.Node("arch", "folder", "Archive", None, 0, [], ("Bookmarks Bar",)))
        out, m = apply_decisions(self.roots, {G(5): file_to("Travel")}, self.s)
        self.assertEqual(names(out["bar"])[0], "Inbox")  # leftover phone tabs land in Inbox, first in scheme order
        self.assertEqual([n for n in names(out["bar"]) if n != "Inbox"], ["Gaming", "Old Stuff", "Travel", "Archive"])
        self.assertIn("Travel", m.created_folders)

    def test_work_subfolder_created(self):
        out, _ = apply_decisions(self.roots, {G(5): file_to("Work/Example Client")}, self.s)
        self.assertEqual(find(out, G(5)).path, ("Bookmarks Bar", "Work", "Example Client"))

    def test_missing_guid_reported_not_fatal(self):
        _, m = apply_decisions(self.roots, {"no-such-guid": file_to("Gaming")}, self.s)
        self.assertEqual(m.missing, ["no-such-guid"])

    def test_empty_tab_folder_removed(self):
        d = {G(i): DISCARD for i in range(1, 6)}
        out, m = apply_decisions(self.roots, d, self.s)
        self.assertIn("Mobile Bookmarks/Tabs 2026-10-28", m.removed_empty_folders)
        self.assertEqual(out["mobile"].children, [])

    def test_undecided_bar_items_stay(self):
        out, _ = apply_decisions(self.roots, {}, self.s)
        self.assertEqual(find(out, "10000000-0000-4000-8000-000000000003").path, ("Bookmarks Bar", "Old Stuff"))

    def test_mobile_remainder_to_inbox(self):
        d = {G(i): DISCARD for i in (1, 2, 3, 5)}
        out, m = apply_decisions(self.roots, d, self.s)
        node = find(out, G(4))
        self.assertEqual((node.path, node.name), (("Bookmarks Bar", "Inbox"), "Tabs 2026-10-28: Setup Guide"))
        self.assertEqual(m.to_inbox, 1)
        self.assertEqual(out["mobile"].children, [])

    def test_validate_blocks_bad_target(self):
        bad = {G(5): file_to("Gamng")}
        self.assertEqual(validate(bad, self.s), [f"{G(5)}: unknown folder: Gamng"])
        with tempfile.TemporaryDirectory() as tmp:
            s = json.load(open(EXAMPLE))
            s.update(decisions_path=os.path.join(tmp, "d.json"), outputs_dir=tmp, note_path=os.path.join(tmp, "n.md"))
            settings = os.path.join(tmp, "s.json")
            json.dump(s, open(settings, "w"))
            save_decisions(s["decisions_path"], bad)
            rc = cli.main(["build-import", "--settings", settings, "--bookmarks", FIXTURE])
            self.assertEqual(rc, 2)
            self.assertFalse([f for f in os.listdir(tmp) if f.startswith("import_")])

    def test_cli_writes_import_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = json.load(open(EXAMPLE))
            s.update(decisions_path=os.path.join(tmp, "d.json"), outputs_dir=tmp, note_path=os.path.join(tmp, "n.md"))
            settings = os.path.join(tmp, "s.json")
            json.dump(s, open(settings, "w"))
            save_decisions(s["decisions_path"], {G(2): DISCARD})
            self.assertEqual(cli.main(["build-import", "--settings", settings, "--bookmarks", FIXTURE]), 0)
            manifest = [f for f in os.listdir(tmp) if f.endswith(".manifest.json")][0]
            self.assertEqual(json.load(open(os.path.join(tmp, manifest)))["after"], 7)

    def test_input_never_mutated(self):
        before = copy.deepcopy(self.roots)
        apply_decisions(self.roots, {G(2): DISCARD, G(5): file_to("Travel", "x")}, self.s)
        self.assertEqual(self.roots, before)


if __name__ == "__main__":
    unittest.main()
