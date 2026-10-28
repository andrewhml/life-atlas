"""Command line entry: python3 -m scripts.bookmarks <subcommand> (run from the repo root)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

from scripts.bookmarks import model, netscape
from scripts.bookmarks.decisions import load_decisions, merge, parse_cell, save_decisions
from scripts.bookmarks.settings import load_settings


def _write(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def cmd_snapshot(args: argparse.Namespace) -> int:
    roots = model.load_bookmarks(args.bookmarks)
    os.makedirs(args.out_dir, exist_ok=True)
    stamp = date.today().isoformat()
    _write(os.path.join(args.out_dir, f"bookmarks_{stamp}.html"), netscape.to_netscape_html(roots))
    snap = netscape.snapshot_json(roots)
    _write(os.path.join(args.out_dir, f"bookmarks_{stamp}.json"), json.dumps(snap, indent=1, ensure_ascii=False))
    print(f"snapshot {stamp}: {snap['counts']}")
    return 0


def all_urls(roots) -> list:
    return [n for key in ("bar", "other", "mobile") for n in model.iter_urls(roots[key])]


def cmd_decide(args: argparse.Namespace) -> int:
    settings = load_settings(args.settings)
    guids = [n.guid for n in all_urls(model.load_bookmarks(args.bookmarks))]
    with open(args.batch, encoding="utf-8") as fh:
        batch = json.load(fh)
    today = date.today().isoformat()
    incoming, errors = {}, []
    for key, cell in batch.items():
        guid = model.resolve_key(key, guids)
        if guid is None:
            errors.append(f"{key}: unknown or ambiguous key")
            continue
        d = parse_cell(cell, settings)
        if isinstance(d, str):
            errors.append(f"{key}: {d}")
            continue
        d.source, d.decided = "agent", today
        incoming[guid] = d
    if errors:
        print("\n".join(errors), file=sys.stderr)
        print(f"no changes written ({len(errors)} errors)", file=sys.stderr)
        return 2
    save_decisions(settings.decisions_path, merge(load_decisions(settings.decisions_path), incoming))
    counts = {}
    for d in incoming.values():
        counts[d.action] = counts.get(d.action, 0) + 1
    print(f"decided {len(incoming)}: {counts}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bookmarks")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("snapshot", help="write importable HTML + JSON snapshot")
    p.add_argument("--bookmarks", required=True, help="path to a COPY of the Chromium Bookmarks file")
    p.add_argument("--out-dir", required=True)
    p.set_defaults(func=cmd_snapshot)
    p = sub.add_parser("decide", help="merge an agent's batch of File to decisions")
    p.add_argument("--settings", required=True)
    p.add_argument("--bookmarks", required=True, help="path to a COPY of the Chromium Bookmarks file")
    p.add_argument("--batch", required=True, help='JSON object {"<key or guid>": "<File to cell>"}')
    p.set_defaults(func=cmd_decide)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
