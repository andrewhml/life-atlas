"""Command line entry: python3 -m scripts.bookmarks <subcommand> (run from the repo root)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

from scripts.bookmarks import model, netscape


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bookmarks")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("snapshot", help="write importable HTML + JSON snapshot")
    p.add_argument("--bookmarks", required=True, help="path to a COPY of the Chromium Bookmarks file")
    p.add_argument("--out-dir", required=True)
    p.set_defaults(func=cmd_snapshot)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
