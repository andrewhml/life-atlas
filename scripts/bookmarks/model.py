"""Read a copy of a Chromium `Bookmarks` file into a simple tree.

Never point this at the browser's live profile file for writing; it only reads.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Tuple, Union
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOTS = (("bar", "bookmark_bar", "Bookmarks Bar"),
         ("other", "other", "Other Bookmarks"),
         ("mobile", "synced", "Mobile Bookmarks"))

TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


@dataclass
class Node:
    guid: str
    kind: str  # "url" | "folder"
    name: str
    url: Optional[str]
    date_added: int
    children: List["Node"] = field(default_factory=list)
    path: Tuple[str, ...] = ()


def _build(raw: dict, path: Tuple[str, ...], name_override: Optional[str] = None) -> Node:
    node = Node(
        guid=raw.get("guid", ""),
        kind="folder" if raw.get("type") == "folder" else "url",
        name=name_override if name_override is not None else raw.get("name", ""),
        url=raw.get("url"),
        date_added=int(raw.get("date_added") or 0),
        path=path,
    )
    if node.kind == "folder":
        child_path = path + (node.name,)
        node.children = [_build(c, child_path) for c in raw.get("children", [])]
    return node


def load_bookmarks(path: str) -> Dict[str, Node]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    roots = data["roots"]
    return {key: _build(roots.get(chromium, {"type": "folder", "children": []}), (), label)
            for key, chromium, label in ROOTS}


def iter_urls(root: Node) -> Iterator[Node]:
    for child in root.children:
        if child.kind == "url":
            yield child
        else:
            yield from iter_urls(child)


def short_key(guid: str) -> str:
    return guid.replace("-", "")[:8]


def key_map(guids: List[str]) -> Dict[str, str]:
    """Shortest unique dashless prefix per guid, never shorter than 8 characters."""
    flat = {g: g.replace("-", "") for g in guids}
    out = {}
    for g, f in flat.items():
        n = 8
        while n < len(f) and any(o != g and flat[o].startswith(f[:n]) for o in flat):
            n += 1
        out[g] = f[:n]
    return out


def resolve_key(key: str, guids: List[str]) -> Union[str, None]:
    """Return the guid a key names (full guid, dashless guid or unique prefix); None if unknown or ambiguous."""
    k = key.strip().replace("-", "").lower()
    matches = [g for g in guids if g.replace("-", "").lower().startswith(k)] if len(k) >= 8 else []
    return matches[0] if len(matches) == 1 else None


def normalize_url(url: str) -> str:
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return url.strip()
    scheme = parts.scheme.lower()
    if scheme in ("http", "https"):
        scheme = "https"
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parts.path.rstrip("/")
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                             if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS))
    return urlunsplit((scheme, host, path, query, ""))


def origin_of(node: "Node") -> str:
    return "/".join(node.path)


def strip_query(url: str) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
