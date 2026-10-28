"""Filing decisions: the `File to` cell grammar and the decisions store.

Cell grammar: `<Folder>` | `Work/<Name>` | `discard` | `?` (undecided),
optionally followed by ` | <New title>`.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import Dict, Optional, Union

from scripts.bookmarks.settings import Settings

PRIORITY = {"rule": 0, "agent": 1, "user": 2}


@dataclass
class Decision:
    action: str  # "file" | "discard" | "undecided"
    folder: Optional[str]
    title: Optional[str]
    reason: str = ""
    source: str = ""
    decided: str = ""
    origin: str = ""  # folder path of the bookmark when decided, e.g. "Mobile Bookmarks/Saved Tabs"


def parse_cell(text: str, settings: Settings) -> Union[Decision, str]:
    target, _, title = (text or "").partition("|")
    target, title = target.strip(), title.strip() or None
    if target in ("", "?"):
        return Decision("undecided", None, title)
    if target.lower() == "discard":
        return Decision("discard", None, None)
    if target not in settings.valid_folders():
        return f"unknown folder: {target}"
    return Decision("file", target, title)


def format_cell(d: Decision) -> str:
    if d.action == "discard":
        return "discard"
    head = d.folder if d.action == "file" else "?"
    return f"{head} | {d.title}" if d.title else head


def load_decisions(path: str) -> Dict[str, Decision]:
    try:
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
    except FileNotFoundError:
        return {}
    return {guid: Decision(**d) for guid, d in raw.items()}


def save_decisions(path: str, decisions: Dict[str, Decision]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({g: asdict(d) for g, d in sorted(decisions.items())}, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def _wins(new: Decision, old: Decision) -> bool:
    pn, po = PRIORITY.get(new.source, 0), PRIORITY.get(old.source, 0)
    if pn != po:
        return pn > po
    return new.decided >= old.decided


def merge(base: Dict[str, Decision], incoming: Dict[str, Decision]) -> Dict[str, Decision]:
    out = dict(base)
    for guid, d in incoming.items():
        if guid not in out or _wins(d, out[guid]):
            out[guid] = d
    return out
