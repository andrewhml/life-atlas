"""Apply filing decisions to a fresh read of the bookmarks and produce an importable tree.

Pure functions: the input tree is deep-copied, never modified.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from scripts.bookmarks.decisions import Decision, parse_cell
from scripts.bookmarks.model import Node, iter_urls, normalize_url, origin_of

DEDUPE_REASONS = ("already bookmarked", "duplicate tab")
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
    moved_since_decided: List[str] = field(default_factory=list)
    kept_no_twin: List[str] = field(default_factory=list)
    discarded_guids: List[str] = field(default_factory=list)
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

    # Only act on decisions whose bookmark is still where it was when decided.
    active: Dict[str, Decision] = {}
    for guid, d in decisions.items():
        if d.action == "undecided":
            continue
        if guid not in idx:
            m.missing.append(guid)
        elif d.origin and origin_of(idx[guid][1]) != d.origin:
            m.moved_since_decided.append(guid)
        else:
            active[guid] = d

    # A rule's dedupe discard stands if a twin survives the import or a twin was discarded on its merits;
    # when every copy went only as a duplicate, one copy (filed first) is kept.
    def dedupe(d: Decision) -> bool:
        return d.source == "rule" and d.reason in DEDUPE_REASONS

    discarding = {g for g, d in active.items() if d.action == "discard"}
    surviving = {normalize_url(n.url) for g, (_, n) in idx.items() if g not in discarding and n.url}
    judged = {normalize_url(idx[g][1].url or "") for g in discarding if not dedupe(active[g])}
    for g in sorted(discarding, key=lambda g: (idx[g][1].path[:1] != ("Bookmarks Bar",), g)):
        url = normalize_url(idx[g][1].url or "")
        if dedupe(active[g]) and url not in surviving and url not in judged:
            m.kept_no_twin.append(g)
            surviving.add(url)
            del active[g]

    for guid, d in active.items():
        parent, node = idx[guid]
        if d.action == "discard":
            parent.children.remove(node)
            m.discarded += 1
            m.discarded_guids.append(guid)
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


def _guids(roots: Dict[str, Node]) -> set:
    return {n.guid for k in ("bar", "other", "mobile") for n in iter_urls(roots[k])}


def check_invariant(before: Dict[str, Node], after: Dict[str, Node], discarded: set) -> List[str]:
    """Every bookmark in `before` is either in `after` or deliberately discarded, and nothing is added."""
    b, a = _guids(before), _guids(after)
    errors = []
    lost = b - a - discarded
    if lost:
        errors.append(f"{len(lost)} bookmark(s) lost without a discard decision: {sorted(lost)[:5]}")
    if a - b:
        errors.append(f"{len(a - b)} bookmark(s) appeared from nowhere")
    if discarded & a:
        errors.append(f"{len(discarded & a)} discarded bookmark(s) still present")
    return errors


def _strip_urls(folder: Node) -> None:
    folder.children = [c for c in folder.children if c.kind == "folder"]
    for c in folder.children:
        _strip_urls(c)
