# 🔖 scripts/bookmarks

Tooling for the bookmarks system in [plan 0023](../../docs/plans/0023-bookmarks-system.md). Python 3.9 standard library only, so it runs on the stock macOS `/usr/bin/python3`.

Run everything from the repo root:

```bash
/usr/bin/python3 -m scripts.bookmarks <subcommand> ...
/usr/bin/python3 -m unittest discover -s scripts/bookmarks/tests -t . -v
```

## 🧭 Ground rules

- **Read-only toward the browser.** Every command takes `--bookmarks`, a *copy* of the Chromium `Bookmarks` file. Nothing writes the browser's profile file; changes reach the browser only through an HTML import the user performs.
- **No personal data here.** Real settings, decisions, snapshots and the vault note live in the cloud drive folder and the private vault. Tests use invented `example.*` data.

## 🛠️ Subcommands

| Command | What it does |
|---|---|
| `snapshot --bookmarks P --out-dir D` | Writes `bookmarks_<date>.html` (importable) and `bookmarks_<date>.json` (normalized) to `D` |
| `worksheet --settings S --bookmarks P` | Harvests `File to` edits from the vault note, runs the triage rules on unfiled bookmarks (Inbox, Mobile, Other), saves decisions, re-renders the note |
| `decide --settings S --bookmarks P --batch B` | Merges an agent's batch `{"<key>": "<File to cell>"}` as agent decisions; writes nothing if any key or folder is invalid |
| `build-import --settings S --bookmarks P` | Applies decisions to a fresh copy, moves leftovers from Mobile/Other into `Inbox`, writes `import_<date>.html` + `.manifest.json`; refuses invalid decisions |

`File to` grammar: `<Folder>` · `Work/<Name>` · `discard` · `?`, optionally ` | <New title>`. Decision priority: user > agent > rule.

## ⚙️ Settings

Copy `settings.example.json` to the private settings location (reference implementation: `~/Atlas/config/atlas/bookmarks.json`) and fill in the real `work_folders` and paths.

## 🔁 Pass 1 run order (tab triage)

1. Bookmark the phone's open tabs into a dated folder under Mobile Bookmarks.
2. Fetch a fresh copy of the `Bookmarks` file from the always-on host.
3. `snapshot` (restore point).
4. `worksheet` (seeds the note; rules pre-discard the obvious).
5. Triage the rest: agent batches via `decide`, user edits in the note; re-run `worksheet` after each.
6. Fetch a fresh copy again, then `build-import`.
7. Import the file in the browser (clear bar, Other and Mobile first), then verify the count against the manifest.
