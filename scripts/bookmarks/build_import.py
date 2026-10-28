"""Apply filing decisions to a fresh read of the bookmarks and produce an importable tree.

Pure functions: the input tree is deep-copied, never modified.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from scripts.bookmarks.decisions import Decision, parse_cell
from scripts.bookmarks.model import Node, iter_urls
from scripts.bookmarks.settings import Settings


@dataclass
class Manifest:
    before: int = 0
    after: int = 0
    moved: int = 0
    retitled: int = 0
    discarded: int = 0
    to_inbox: int = 0
    missing: List[str] = field(default_factory=list)
    created_folders: List[str] = field(default_factory=list)
    removed_empty_folders: List[str] = field(default_factory=list)


def _count(roots: Dict[str, Node]) -> int:
    return sum(len(list(iter_urls(roots[k]))) for k in ("bar", "other", "mobile"))


def _index(roots: Dict[str, Node]) -> Dict[str, Tuple[Node, Node]]:
    """guid -> (parent folder, node) for every url."""
    out = {}

    def walk(folder: Node):
        for child in folder.children:
            if child.kind == "url":
                out[child.guid] = (folder, child)
            else:
                walk(child)

    for k in ("bar", "other", "mobile"):
        walk(roots[k])
    return out


def _repath(node: Node, path: Tuple[str, ...]) -> None:
    node.path = path
    for c in node.children:
        _repath(c, path + (node.name,))


def _ensure_folder(bar: Node, folder: str, settings: Settings, m: Manifest) -> Node:
    parts = folder.split("/")
    top = next((c for c in bar.children if c.kind == "folder" and c.name == parts[0]), None)
    if top is None:
        top = Node(f"new:{parts[0]}", "folder", parts[0], None, 0, [], (bar.name,))
        order = settings.scheme
        later = [i for i, c in enumerate(bar.children)
                 if c.kind == "folder" and c.name in order and order.index(c.name) > order.index(parts[0])]
        bar.children.insert(later[0] if later else len(bar.children), top)
        m.created_folders.append(parts[0])
    if len(parts) == 1:
        return top
    sub = next((c for c in top.children if c.kind == "folder" and c.name == parts[1]), None)
    if sub is None:
        sub = Node(f"new:{folder}", "folder", parts[1], None, 0, [], (bar.name, top.name))
        top.children.append(sub)
        m.created_folders.append(folder)
    return sub


def _prune_empty(folder: Node, label: str, m: Manifest) -> None:
    keep = []
    for c in folder.children:
        if c.kind == "folder":
            _prune_empty(c, f"{label}/{c.name}", m)
            if not c.children:
                m.removed_empty_folders.append(f"{label}/{c.name}")
                continue
        keep.append(c)
    folder.children = keep


def validate(decisions: Dict[str, Decision], settings: Settings) -> List[str]:
    errors = []
    for guid, d in decisions.items():
        if d.action == "file":
            check = parse_cell(d.folder or "", settings)
            if isinstance(check, str):
                errors.append(f"{guid}: {check}")
    return errors


def apply_decisions(roots: Dict[str, Node], decisions: Dict[str, Decision],
                    settings: Settings) -> Tuple[Dict[str, Node], Manifest]:
    out = copy.deepcopy(roots)
    m = Manifest(before=_count(out))
    idx = _index(out)
    bar = out["bar"]
    for guid, d in decisions.items():
        if d.action == "undecided":
            continue
        if guid not in idx:
            m.missing.append(guid)
            continue
        parent, node = idx[guid]
        if d.action == "discard":
            parent.children.remove(node)
            m.discarded += 1
            continue
        target = _ensure_folder(bar, d.folder, settings, m)
        if d.title and d.title != node.name:
            node.name = d.title
            m.retitled += 1
        if target is not parent:
            parent.children.remove(node)
            target.children.append(node)
            m.moved += 1
        _repath(node, (bar.name,) + tuple(d.folder.split("/")))

    # An HTML import cannot recreate the Mobile/Other roots: whatever is left there goes to Inbox.
    for key in ("mobile", "other"):
        leftovers = list(iter_urls(out[key]))
        if leftovers:
            inbox = _ensure_folder(bar, "Inbox", settings, m)
            for node in leftovers:
                folder = node.path[1] if len(node.path) > 1 else ""
                node.name = f"{folder}: {node.name}" if folder else node.name
                node.path = (bar.name, "Inbox")
                inbox.children.append(node)
                m.to_inbox += 1
        _strip_urls(out[key])

    for key, label in (("mobile", "Mobile Bookmarks"), ("other", "Other Bookmarks")):
        _prune_empty(out[key], label, m)
    for c in bar.children:
        if c.kind == "folder" and c.name == "Inbox":
            _prune_empty(c, "Bookmarks Bar/Inbox", m)
    bar.children = [c for c in bar.children if not (c.kind == "folder" and c.name == "Inbox" and not c.children)]
    m.after = _count(out)
    return out, m


def _strip_urls(folder: Node) -> None:
    folder.children = [c for c in folder.children if c.kind == "folder"]
    for c in folder.children:
        _strip_urls(c)
