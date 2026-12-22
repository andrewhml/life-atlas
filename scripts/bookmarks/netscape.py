"""Netscape bookmark HTML (importable by every browser) and a JSON snapshot."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List

from scripts.bookmarks.model import Node, iter_urls, short_key

WEBKIT_EPOCH_OFFSET = 11644473600  # seconds between 1601-01-01 and 1970-01-01


def escape(text: str) -> str:
    """Escape for Chromium's bookmark importer, which only decodes &lt; &gt; &amp; &quot; &#39;
    and reads one bookmark per line (so whitespace runs, including newlines, collapse to a space)."""
    text = " ".join((text or "").split())
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def unix_seconds(webkit_us: int) -> int:
    if not webkit_us:
        return 0
    return max(0, webkit_us // 1_000_000 - WEBKIT_EPOCH_OFFSET)


def _folder(node: Node, depth: int, toolbar: bool = False) -> List[str]:
    pad = "    " * depth
    attrs = f' ADD_DATE="{unix_seconds(node.date_added)}"'
    if toolbar:
        attrs += ' PERSONAL_TOOLBAR_FOLDER="true"'
    lines = [f"{pad}<DT><H3{attrs}>{escape(node.name)}</H3>", f"{pad}<DL><p>"]
    for child in node.children:
        if child.kind == "folder":
            lines += _folder(child, depth + 1)
        else:
            lines.append(f'{pad}    <DT><A HREF="{escape(child.url or "")}" '
                         f'ADD_DATE="{unix_seconds(child.date_added)}">{escape(child.name)}</A>')
    lines.append(f"{pad}</DL><p>")
    return lines


def to_netscape_html(roots: Dict[str, Node]) -> str:
    lines = [
        "<!DOCTYPE NETSCAPE-Bookmark-file-1>",
        '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
        "<TITLE>Bookmarks</TITLE>",
        "<H1>Bookmarks</H1>",
        "<DL><p>",
    ]
    lines += _folder(roots["bar"], 1, toolbar=True)
    for key in ("other", "mobile"):
        if roots.get(key) and roots[key].children:
            lines += _folder(roots[key], 1)
    lines.append("</DL><p>")
    return "\n".join(lines) + "\n"


def snapshot_json(roots: Dict[str, Node]) -> dict:
    items = []
    counts = {}
    for key in ("bar", "other", "mobile"):
        urls = list(iter_urls(roots[key]))
        counts[key] = len(urls)
        for n in urls:
            items.append({"key": short_key(n.guid), "guid": n.guid, "path": list(n.path),
                          "title": n.name, "url": n.url, "date_added": n.date_added})
    return {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "counts": counts, "items": items}
