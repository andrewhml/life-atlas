"""Command line entry: python3 -m scripts.bookmarks <subcommand> (run from the repo root)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime

from dataclasses import asdict

from scripts.bookmarks import build_import, model, netscape, rules, worksheet
from scripts.bookmarks.decisions import Decision, load_decisions, merge, parse_cell, save_decisions
from scripts.bookmarks.settings import load_settings


def _write(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def _free_stamp(directory: str, prefix: str, suffixes) -> str:
    base = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    stamp, n = base, 1
    while any(os.path.exists(os.path.join(directory, f"{prefix}{stamp}{sfx}")) for sfx in suffixes):
        n += 1
        stamp = f"{base}-{n}"
    return stamp


def cmd_snapshot(args: argparse.Namespace) -> int:
    roots = model.load_bookmarks(args.bookmarks)
    os.makedirs(args.out_dir, exist_ok=True)
    stamp = _free_stamp(args.out_dir, "bookmarks_", (".html", ".json"))  # never overwrite an earlier restore point
    _write(os.path.join(args.out_dir, f"bookmarks_{stamp}.html"), netscape.to_netscape_html(roots))
    snap = netscape.snapshot_json(roots)
    _write(os.path.join(args.out_dir, f"bookmarks_{stamp}.json"), json.dumps(snap, indent=1, ensure_ascii=False))
    print(f"snapshot {stamp}: {snap['counts']}")
    return 0


def all_urls(roots) -> list:
    return [n for key in ("bar", "other", "mobile") for n in model.iter_urls(roots[key])]


def cmd_decide(args: argparse.Namespace) -> int:
    settings = load_settings(args.settings)
    nodes = {n.guid: n for n in all_urls(model.load_bookmarks(args.bookmarks))}
    guids = list(nodes)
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
        d.source, d.decided, d.origin = "agent", today, model.origin_of(nodes[guid])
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


def cmd_worksheet(args: argparse.Namespace) -> int:
    settings = load_settings(args.settings)
    roots = model.load_bookmarks(args.bookmarks)
    today = date.today().isoformat()
    unfiled, filed = worksheet.unfiled_and_filed(roots)
    keys = model.key_map([n.guid for n in unfiled + filed])
    by_key = {k: g for g, k in keys.items()}
    node_by_guid = {n.guid: n for n in unfiled + filed}

    cell_errors, user = {}, {}
    if os.path.exists(settings.note_path):
        with open(settings.note_path, encoding="utf-8") as fh:
            text = fh.read()
        edits, errors = worksheet.harvest_note(text, settings, today)
        for key, d in edits.items():
            if key in by_key:
                d.origin = model.origin_of(node_by_guid[by_key[key]])
                user[by_key[key]] = d
            else:
                errors.append(f"{key}: bookmark no longer exists")
        for line in errors:
            key, _, err = line.partition(": ")
            shown = _cell_text(text, key)
            if key in by_key:
                cell_errors[key] = (shown, err)
        for line in errors:
            print(f"⚠️ {line}", file=sys.stderr)

    hits = rules.triage(unfiled, filed)
    rule_decisions = {g: Decision("discard", None, None, h.reason, "rule", today, model.origin_of(node_by_guid[g]))
                      for g, h in hits.items()}
    stored = {g: d for g, d in load_decisions(settings.decisions_path).items() if d.source != "rule"}  # rules recomputed
    decisions = merge(merge(rule_decisions, stored), user)
    save_decisions(settings.decisions_path, decisions)

    os.makedirs(os.path.dirname(settings.note_path) or ".", exist_ok=True)
    _write(settings.note_path, worksheet.render_note(roots, decisions, hits, settings, today, cell_errors))
    counts = {}
    for n in unfiled:
        a = decisions[n.guid].action if n.guid in decisions else "undecided"
        counts[a] = counts.get(a, 0) + 1
    reasons = {}
    for h in hits.values():
        reasons[h.reason] = reasons.get(h.reason, 0) + 1
    print(f"unfiled {len(unfiled)}: {counts}; rule discards: {reasons}; user edits harvested: {len(user)}")
    return 0


def cmd_build_import(args: argparse.Namespace) -> int:
    settings = load_settings(args.settings)
    decisions = load_decisions(settings.decisions_path)
    errors = build_import.validate(decisions, settings)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        print("refusing to build an import with invalid decisions", file=sys.stderr)
        return 2
    roots = model.load_bookmarks(args.bookmarks)
    problems = _unharvested(settings, roots, decisions)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        print("the vault note has edits not yet applied; run `worksheet` first, fix any ⚠️ rows, then rebuild",
              file=sys.stderr)
        return 2
    tree, manifest = build_import.apply_decisions(roots, decisions, settings)
    broken = build_import.check_invariant(roots, tree, set(manifest.discarded_guids))
    if broken or manifest.after != manifest.before - manifest.discarded:
        print("\n".join(broken) or "count mismatch", file=sys.stderr)
        print("refusing to write an import that would lose bookmarks", file=sys.stderr)
        return 3
    os.makedirs(settings.outputs_dir, exist_ok=True)
    stamp = _free_stamp(settings.outputs_dir, "import_", (".html", ".manifest.json"))
    _write(os.path.join(settings.outputs_dir, f"import_{stamp}.html"), netscape.to_netscape_html(tree))
    _write(os.path.join(settings.outputs_dir, f"import_{stamp}.manifest.json"),
           json.dumps(asdict(manifest), indent=1, ensure_ascii=False))
    print(json.dumps(asdict(manifest), indent=1, ensure_ascii=False))
    return 0


def _unharvested(settings, roots, decisions) -> list:
    """Errors for note edits that are invalid or not yet in decisions.json (read-only check)."""
    if not os.path.exists(settings.note_path):
        return []
    with open(settings.note_path, encoding="utf-8") as fh:
        edits, errors = worksheet.harvest_note(fh.read(), settings, date.today().isoformat())
    unfiled, filed = worksheet.unfiled_and_filed(roots)
    by_key = {k: g for g, k in model.key_map([n.guid for n in unfiled + filed]).items()}
    for key, d in edits.items():
        stored = decisions.get(by_key.get(key, ""))
        if stored is None or (stored.action, stored.folder, stored.title) != (d.action, d.folder, d.title):
            errors.append(f"{key}: edited in the note but not harvested")
    return errors


def _cell_text(text: str, key: str) -> str:
    for line in text.splitlines():
        if line.startswith(f"| {key} |"):
            cell = worksheet.CELL_SPLIT.split(line.strip().strip("|"))[-1]
            return worksheet.unesc(worksheet.MARKER.sub("", cell))
    return ""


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
    p = sub.add_parser("worksheet", help="harvest note edits, apply rules, regenerate the vault note")
    p.add_argument("--settings", required=True)
    p.add_argument("--bookmarks", required=True, help="path to a COPY of the Chromium Bookmarks file")
    p.set_defaults(func=cmd_worksheet)
    p = sub.add_parser("build-import", help="apply decisions to a fresh copy and write an importable HTML file")
    p.add_argument("--settings", required=True)
    p.add_argument("--bookmarks", required=True, help="path to a FRESH COPY of the Chromium Bookmarks file")
    p.set_defaults(func=cmd_build_import)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
