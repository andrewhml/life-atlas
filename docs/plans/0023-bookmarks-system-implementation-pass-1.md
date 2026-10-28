# Bookmarks System, Pass 1 (Tab Triage and First Import) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the minimum tooling to triage the phone's ~732 bookmarked tabs (expecting most to be discarded), record keep/discard decisions with an agent's help, and land the keepers in the primary browser through one generated import.

**Architecture:** A small stdlib-only Python package in `scripts/bookmarks/` reads a copy of the browser's Chromium `Bookmarks` JSON (fetched read-only from the always-on host), applies deterministic triage rules, keeps decisions in a JSON file in the cloud drive, renders the vault Bookmarks note as the review worksheet, and builds a Netscape-format import file with the decisions applied to a fresh read. The weekly launchd job, daily-brief lines, retention and site-map learning are Pass 2 (separate plan); Pass 1 is run by hand in a session.

**Tech Stack:** Python 3.9 standard library only (`/usr/bin/python3` on both Macs), `unittest`, Markdown (Obsidian), Netscape bookmark HTML.

**Spec:** `docs/plans/0023-bookmarks-system.md`

## Global Constraints

- Python 3.9 stdlib only; every module starts with `from __future__ import annotations`. No third-party packages (no PyYAML, no pytest).
- Run everything from the repo root. Tests: `/usr/bin/python3 -m unittest discover -s scripts/bookmarks/tests -t . -v`. CLI: `/usr/bin/python3 -m scripts.bookmarks <subcommand>`; modules import each other as `from scripts.bookmarks import model`.
- **No personal data in this repo.** Fixtures use `example.com`/`example.org` hosts and invented titles. The personal-data pre-commit hook must pass.
- **Never write the browser's profile `Bookmarks` file.** Input is always a copy.
- Private settings file: `~/Atlas/config/atlas/bookmarks.json` (JSON instead of the spec's `.yaml`, to stay stdlib-only). Decisions file: `~/Atlas/config/bookmarks/decisions.json`. Snapshots and imports: `~/Atlas/config/bookmarks/`. Vault note: `~/Vaults/Metis/Atlas/Notes/Life Atlas/Bookmarks.md`.
- Scheme top-level folders, exact names and order: `Inbox, Work, Gaming, Gear, Maker, Fun, Household, Finance, Health, Travel, Learning, Tools, Archive`. Only `Work` may contain subfolders (one level). Allowed `Work/<name>` values come from the settings file.
- Decision grammar (the `File to` cell and `decisions.json`): `<Folder>` | `Work/<Name>` | `discard` | `?` (undecided), optionally followed by ` | <New title>`.
- Vault note URLs drop query strings and fragments; cloud drive outputs keep full URLs.
- No em dashes in any generated copy or docs.

## Review Focus

1. A title or URL containing `|`, a newline, or backticks breaks the Markdown table row: escape on render, round-trip on harvest (Task 4).
2. Titles or URLs with `&`, `<`, `>`, `"` corrupt the import HTML: escape in the Netscape writer (Task 2).
3. A decided bookmark that the user deleted or moved in the browser before the import is built: skip it, list it in the manifest, do not fail (Task 6).
4. A typo'd or out-of-scheme target folder (`Gamng`, `Work/Unknown`): harvest flags it in the note; build-import refuses to write a file (Tasks 4 and 6).
5. Near-duplicate URLs (`http` vs `https`, trailing slash, `www.`, `utm_*` params) between the tab dump and existing bookmarks: treated as duplicates by the rules (Task 3).

---

### Task 1: Model: load a Chromium Bookmarks file into a tree

**Files:**
- Create: `scripts/bookmarks/__init__.py` (empty), `scripts/bookmarks/model.py`
- Create: `scripts/bookmarks/tests/__init__.py`, `scripts/bookmarks/tests/fixtures/Bookmarks.json`, `scripts/bookmarks/tests/test_model.py`

**Interfaces:**
- Produces:
  - `@dataclass Node: guid: str, kind: str ("url"|"folder"), name: str, url: str | None, date_added: int, children: list[Node], path: tuple[str, ...]` (path = folder names from the root label down to the parent, e.g. `("Bookmarks Bar", "Gaming")`)
  - `load_bookmarks(path: str) -> dict[str, Node]` returning roots keyed `"bar"`, `"other"`, `"mobile"` (from Chromium `bookmark_bar`, `other`, `synced`), root labels `"Bookmarks Bar"`, `"Other Bookmarks"`, `"Mobile Bookmarks"`
  - `iter_urls(root: Node) -> Iterator[Node]` (depth-first, document order)
  - `short_key(guid: str) -> str` (first 8 hex chars of the GUID with dashes removed)
  - `normalize_url(url: str) -> str` (lowercase scheme and host, drop `www.`, treat `http`/`https` as equal, drop trailing slash on the path, drop `utm_*`, `fbclid`, `gclid` params and the fragment)
  - `strip_query(url: str) -> str` (drop query and fragment; used only for the vault note)

- [ ] **Step 1: Write the fixture.** A minimal Chromium Bookmarks JSON with: bar containing folder `Gaming` (2 urls) and folder `Old Stuff` (1 url); `other` empty; `synced` containing folder `Tabs 2026-10-28` with 5 urls including one `http://www.example.com/a/?utm_source=x` and one `https://example.com/a`. Every node has a unique `guid` and `date_added` (WebKit microseconds string).

- [ ] **Step 2: Write failing tests** in `test_model.py`:
  - `test_load_roots`: keys are `{"bar","other","mobile"}`; `roots["mobile"].children[0].name == "Tabs 2026-10-28"`.
  - `test_paths`: a url under bar `Gaming` has `path == ("Bookmarks Bar", "Gaming")`.
  - `test_iter_urls_counts`: 3 urls in bar, 5 in mobile.
  - `test_short_key`: `short_key("0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0") == "0f1e2d3c"`.
  - `test_normalize_url_equivalence`: `normalize_url("http://www.example.com/a/?utm_source=x#top") == normalize_url("https://example.com/a")`.
  - `test_normalize_keeps_meaningful_query`: `normalize_url("https://example.com/s?q=1") != normalize_url("https://example.com/s?q=2")`.
  - `test_strip_query`: `strip_query("https://example.com/p?token=abc#x") == "https://example.com/p"`.

- [ ] **Step 3: Run tests, expect failure** (`ModuleNotFoundError`).

- [ ] **Step 4: Implement `model.py`** with the signatures above using `json`, `dataclasses`, `urllib.parse`.

- [ ] **Step 5: Run tests, expect PASS.**

- [ ] **Step 6: Commit** `feat(bookmarks): load Chromium bookmarks into a tree`.

### Task 2: Netscape HTML writer and snapshot command

**Files:**
- Create: `scripts/bookmarks/netscape.py`, `scripts/bookmarks/cli.py`, `scripts/bookmarks/__main__.py` (calls `cli.main()`)
- Test: `scripts/bookmarks/tests/test_netscape.py`

**Interfaces:**
- Consumes: `Node`, `load_bookmarks`, `iter_urls` (Task 1)
- Produces:
  - `to_netscape_html(roots: dict[str, Node]) -> str`: standard header (`<!DOCTYPE NETSCAPE-Bookmark-file-1>`, UTF-8 meta, `<TITLE>Bookmarks</TITLE>`, `<H1>Bookmarks</H1>`); the bar as an `<H3 PERSONAL_TOOLBAR_FOLDER="true">` folder; `other` and `mobile` emitted as folders only when non-empty; `ADD_DATE` in Unix seconds converted from WebKit microseconds.
  - `snapshot_json(roots) -> dict`: `{"generated": iso8601, "counts": {"bar": n, "other": n, "mobile": n}, "items": [{"key","guid","path","title","url","date_added"}]}`
  - CLI: `python3 -m scripts.bookmarks snapshot --bookmarks PATH --out-dir DIR` writes `bookmarks_<YYYY-MM-DD>.html` and `.json` into DIR and prints the counts.

- [ ] **Step 1: Write failing tests:**
  - `test_header_and_toolbar`: output starts with `<!DOCTYPE NETSCAPE-Bookmark-file-1>` and contains `PERSONAL_TOOLBAR_FOLDER="true"`.
  - `test_escaping`: a node titled `Tom & Jerry <"quoted">` with URL `https://example.com/?a=1&b=2` renders as `Tom &amp; Jerry &lt;&quot;quoted&quot;&gt;` and `HREF="https://example.com/?a=1&amp;b=2"`.
  - `test_add_date_seconds`: WebKit `13300000000000000` renders `ADD_DATE="1655526400"`.
  - `test_roundtrip_count`: parse the generated HTML with `html.parser` and count `<A>` tags equals total urls in the fixture (8).
  - `test_snapshot_json_counts`: `counts == {"bar": 3, "other": 0, "mobile": 5}`.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** `netscape.py` and the `snapshot` subcommand in `cli.py` (argparse subparsers).
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `feat(bookmarks): Netscape HTML export and snapshot command`.

### Task 3: Triage rules

**Files:**
- Create: `scripts/bookmarks/rules.py`
- Test: `scripts/bookmarks/tests/test_rules.py`

**Interfaces:**
- Consumes: `Node`, `normalize_url`, `iter_urls` (Task 1)
- Produces:
  - `@dataclass RuleHit: action: str ("discard"), reason: str`
  - `triage(candidates: list[Node], existing: list[Node]) -> dict[str, RuleHit]` keyed by guid. `candidates` = unfiled urls (Inbox + Mobile); `existing` = filed urls (bar outside `Inbox`). Only returns hits; unmatched candidates are absent.

Rules, first match wins, reason strings exact:
1. Scheme not `http`/`https` (e.g. `about:`, `brave:`, `chrome:`, `file:`, `data:`) → `"not a web page"`
2. Normalized URL already in `existing` → `"already bookmarked"`
3. Normalized URL seen earlier among `candidates` → `"duplicate tab"`
4. Search results: host `google.*` path `/search`; `bing.com/search`; `duckduckgo.com/` with `q=`; `search.brave.com/search`; `youtube.com/results`; `amazon.*/s` with `k=` → `"search results"`
5. Sign-in or checkout: path segment matches `login|signin|sign-in|logout|auth|oauth|sso|checkout|cart|verify`, or host `accounts.google.com`, `appleid.apple.com`, `login.*` → `"sign-in or checkout page"`
6. Bare feeds: path `/` or empty on `x.com`, `twitter.com`, `instagram.com`, `facebook.com`, `reddit.com`, `linkedin.com/feed`, `tiktok.com`, `threads.net`, `news.ycombinator.com` → `"feed, not a page"`
7. Redirect/tracking hosts: `t.co`, `l.facebook.com`, `lm.facebook.com`, `out.reddit.com`, `click.*`, `links.*` → `"redirect link"`

- [ ] **Step 1: Write failing tests**, one per rule plus:
  - `test_first_match_wins`: the same search URL appears twice among candidates; the first occurrence reports `"search results"` and the second reports `"duplicate tab"` (rule 3 runs before rule 4).
  - `test_specific_post_not_feed`: `https://x.com/someone/status/123` is not hit.
  - `test_near_duplicate_existing`: candidate `http://www.example.com/a/?utm_source=x` with existing `https://example.com/a` → `"already bookmarked"`.
  - `test_keeps_normal_article`: `https://example.org/guide/setup` → no hit.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** `triage` as an ordered list of `(predicate, reason)` pairs over `urllib.parse` results.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `feat(bookmarks): deterministic triage rules for tab dumps`.

### Task 4: Decisions store and settings

**Files:**
- Create: `scripts/bookmarks/decisions.py`, `scripts/bookmarks/settings.py`, `scripts/bookmarks/settings.example.json`
- Test: `scripts/bookmarks/tests/test_decisions.py`

**Interfaces:**
- Produces:
  - `@dataclass Settings: scheme: list[str], work_folders: list[str], decisions_path: str, outputs_dir: str, note_path: str`; `load_settings(path: str) -> Settings`
  - `@dataclass Decision: action: str ("file"|"discard"|"undecided"), folder: str | None, title: str | None, reason: str, source: str ("rule"|"agent"|"user"), decided: str (YYYY-MM-DD)`
  - `parse_cell(text: str, settings: Settings) -> Decision | str`: returns a `Decision` (source and date filled by caller) or an error string for an invalid target, e.g. `"unknown folder: Gamng"`
  - `format_cell(d: Decision) -> str` (inverse of `parse_cell`)
  - `load_decisions(path) -> dict[str, Decision]` keyed by guid; `save_decisions(path, decisions)` (atomic: write temp then `os.replace`)
  - `merge(base: dict, incoming: dict) -> dict`: later source wins by priority `user > agent > rule`; same priority, newer `decided` wins
  - CLI: `python3 -m scripts.bookmarks decide --settings PATH --batch FILE.json` where the batch is `{"<short key or guid>": "<cell text>", ...}` from an agent; resolves short keys against `--bookmarks PATH`, validates with `parse_cell`, merges as `source="agent"`, prints counts and any errors, writes nothing if any key is unknown.

- [ ] **Step 1: Write `settings.example.json`** with the scheme list from Global Constraints, `work_folders: ["Example Business", "Example Client"]`, and placeholder paths.
- [ ] **Step 2: Write failing tests:**
  - `test_parse_folder`: `"Gaming"` → action `file`, folder `Gaming`, title None.
  - `test_parse_work_subfolder`: `"Work/Example Client | Kickoff deck"` → folder `Work/Example Client`, title `Kickoff deck`.
  - `test_parse_discard_and_undecided`: `"discard"`, `"?"`, `""` → `discard`, `undecided`, `undecided`.
  - `test_parse_rejects_unknown`: `"Gamng"` → `"unknown folder: Gamng"`; `"Work/Nope"` → `"unknown folder: Work/Nope"`; `"Gaming/Sub"` → `"unknown folder: Gaming/Sub"`.
  - `test_format_roundtrip`: `format_cell(parse_cell(x)) == x` for the valid cases.
  - `test_merge_priority`: user beats agent beats rule regardless of date; same source, newer date wins.
  - `test_save_atomic`: after `save_decisions`, file parses and no `*.tmp` remains.
- [ ] **Step 3: Run, expect failure.**
- [ ] **Step 4: Implement** both modules and the `decide` subcommand.
- [ ] **Step 5: Run, expect PASS.**
- [ ] **Step 6: Commit** `feat(bookmarks): decisions store, settings, agent batch decide`.

### Task 5: Vault worksheet note (render and harvest)

**Files:**
- Create: `scripts/bookmarks/worksheet.py`
- Test: `scripts/bookmarks/tests/test_worksheet.py`

**Interfaces:**
- Consumes: `Node`, `iter_urls`, `short_key`, `strip_query` (Task 1); `triage`, `RuleHit` (Task 3); `Decision`, `parse_cell`, `format_cell`, `merge`, `Settings` (Task 4)
- Produces:
  - `render_note(roots, decisions, rule_hits, settings, today: str) -> str`
  - `harvest_note(text: str, settings: Settings, today: str) -> tuple[dict[str, Decision], list[str]]`: reads every row's `Key` and `File to`; returns decisions with `source="user"` only for cells that differ from what the tool last rendered (detected by a hidden `<!-- tool:<cell> -->` marker in the cell) plus a list of row errors
  - CLI: `python3 -m scripts.bookmarks worksheet --settings PATH --bookmarks PATH` = harvest the existing note (if any) into decisions, run rules on unfiled items, merge (rules never override agent/user), save decisions, re-render the note.

Note layout (in this order):
- Frontmatter: `type: collection`, `tags: [bookmarks]`, `up: "[[Life Atlas]]"`, `in: "[[Life Atlas]]"`, `maintained-by: claude`, `updated: <today>`.
- `# Bookmarks`, then a one-line summary: totals, unfiled count, decided counts (`file`, `discard`, `undecided`).
- `## Unfiled: proposed keep` (action `file`), `## Unfiled: needs a decision` (action `undecided`), `## Unfiled: proposed discard` (grouped under `### <reason>` headings). Columns: `Key | Title | Link | Why | File to`.
- `## Filed` with `### <Folder path>` per existing folder. Columns: `Key | Title | Link | Added | File to`.
- Links rendered as `[site](stripped-url)` where site is the host without `www.`.
- Rows with an invalid `File to` get `⚠️ <error>` in `Why`.

- [ ] **Step 1: Write failing tests:**
  - `test_sections_and_counts`: fixture + two rule discards + one agent `file` decision → the three Unfiled sections contain 1/2/2 rows and the summary line states them.
  - `test_pipe_and_newline_escaped`: title `a | b\nc` renders as `a \| b c` and harvests back without splitting the row.
  - `test_query_stripped_in_note`: `https://example.com/p?token=abc` renders link target `https://example.com/p`.
  - `test_harvest_user_edit`: change one `File to` cell from `discard` to `Gaming` in rendered text → `harvest_note` returns that guid with action `file`, source `user`.
  - `test_harvest_untouched_rows_ignored`: unmodified rows return no decisions.
  - `test_harvest_invalid_cell`: `Gamng` → error list contains `"<key>: unknown folder: Gamng"` and no decision for that key.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** `worksheet.py` and the `worksheet` subcommand.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `feat(bookmarks): vault worksheet render and harvest`.

### Task 6: Build the import

**Files:**
- Create: `scripts/bookmarks/build_import.py`
- Test: `scripts/bookmarks/tests/test_build_import.py`

**Interfaces:**
- Consumes: Tasks 1, 2, 4
- Produces:
  - `@dataclass Manifest: before: int, after: int, moved: int, retitled: int, discarded: int, missing: list[str], created_folders: list[str], removed_empty_folders: list[str]`
  - `apply_decisions(roots, decisions, settings) -> tuple[dict[str, Node], Manifest]` (pure; deep-copies the tree): `discard` removes the url; `file` moves it to the end of `Bookmarks Bar/<folder>` (creating the folder in scheme order if missing) and applies the new title; decisions whose guid is not in the fresh tree go to `missing`. Then, because an HTML import cannot target the browser's Mobile or Other roots, every url still under `Mobile Bookmarks` or `Other Bookmarks` moves to `Bookmarks Bar/Inbox` (title prefixed with its former folder name when it had one, e.g. `Tabs 2026-10-28: <title>`), and folders left empty under `Mobile Bookmarks`, `Other Bookmarks` and `Inbox` are removed. Filed bar nodes without decisions stay where they are. Add `to_inbox: int` to `Manifest`.
  - `validate(decisions, settings) -> list[str]`: every `file` target passes `parse_cell`; returns errors.
  - CLI: `python3 -m scripts.bookmarks build-import --settings PATH --bookmarks PATH` = refuse with exit code 2 and print errors if `validate` fails; otherwise write `import_<YYYY-MM-DD>.html` and `import_<YYYY-MM-DD>.manifest.json` to `outputs_dir` and print the manifest.

- [ ] **Step 1: Write failing tests:**
  - `test_discard_and_move`: fixture with 2 discards and 1 `file` to `Gaming` with title `Game: Wiki` → `after == before - 2`, `moved == 1`, `retitled == 1`, node now under `("Bookmarks Bar","Gaming")`.
  - `test_creates_missing_scheme_folder_in_order`: bar holds `Gaming` and `Archive`; filing into `Travel` creates `Travel` between them (scheme order), and non-scheme folders like `Old Stuff` keep their position.
  - `test_missing_guid_reported_not_fatal`: a decision for an unknown guid lands in `manifest.missing`; no exception.
  - `test_empty_tab_folder_removed`: when every url in `Mobile Bookmarks/Tabs 2026-10-28` is decided, that folder appears in `removed_empty_folders` and is gone from the tree.
  - `test_undecided_bar_items_stay`: undecided items already in the bar remain in place.
  - `test_mobile_remainder_to_inbox`: an undecided url in `Mobile Bookmarks/Tabs 2026-10-28` ends up in `Bookmarks Bar/Inbox` titled `Tabs 2026-10-28: <title>`, `manifest.to_inbox == 1`, and the mobile root is empty.
  - `test_validate_blocks_bad_target`: a decision with folder `Gamng` → `validate` returns `["<guid>: unknown folder: Gamng"]` and the CLI exits 2 without writing files.
  - `test_input_never_mutated`: the `roots` passed in compare equal before and after.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** `build_import.py` and the subcommand.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `feat(bookmarks): build import from decisions with manifest`.

### Task 7: Docs and settings bootstrap

**Files:**
- Create: `scripts/bookmarks/README.md`
- Modify: `bookmarks/README.md` (replace the old Brave-Sync-plus-HTML-snapshots strategy with the plan 0023 pattern: scheme, rules, flows; pattern language only; link plan 0023)
- Modify: `docs/plans/0023-bookmarks-system.md` header to `**Status:** In Progress`, and change `config/atlas/bookmarks.yaml` to `config/atlas/bookmarks.json` with a one-line reason (stdlib only)

- [ ] **Step 1: Write `scripts/bookmarks/README.md`**: what each subcommand does, the run order for Pass 1 (below), where outputs go, and the rule that the browser file is only ever read from a copy.
- [ ] **Step 2: Update `bookmarks/README.md` and the plan header.**
- [ ] **Step 3: Run** `bash scripts/lint-no-personal-data.sh` (or the pre-commit hook) and the full test suite; expect clean and PASS.
- [ ] **Step 4: Commit** `docs(bookmarks): document plan 0023 pattern and Pass 1 tooling`.

### Task 8: Run Pass 1 (operational, in session with the user)

No code. Each step names who acts. Outputs are private (cloud drive, vault), never the repo.

- [ ] **Step 1 (user): bookmark the tabs.** On the phone in the primary browser: long-press the tab switcher from a real page → "Add bookmarks for 732 tabs" → folder `Tabs 2026-10-28` under Mobile Bookmarks. Keep the tabs open.
- [ ] **Step 2 (agent): create the private settings file** `~/Atlas/config/atlas/bookmarks.json` from `settings.example.json` with the real `work_folders` (the vault's client/business note names, confirmed with the user) and real paths.
- [ ] **Step 3 (agent): fetch a fresh copy** once the always-on host's browser shows the folder (count check: the mobile root holds ~732 urls):
  `ssh <always-on-host> 'cat "$HOME/Library/Application Support/BraveSoftware/Brave-Browser/Default/Bookmarks"' > "$TMPDIR/Bookmarks.json"` (the host's SSH alias is in the private reference-implementation file)
- [ ] **Step 4 (agent): restore point.** `python3 -m scripts.bookmarks snapshot --bookmarks "$TMPDIR/Bookmarks.json" --out-dir ~/Atlas/config/bookmarks`
- [ ] **Step 5 (agent): seed the worksheet.** `python3 -m scripts.bookmarks worksheet --settings ~/Atlas/config/atlas/bookmarks.json --bookmarks "$TMPDIR/Bookmarks.json"`. Report the rule-discard counts by reason.
- [ ] **Step 6 (agent + user, in chat): triage the remainder.** Work through the undecided tabs in batches grouped by site, proposing `file` targets for the few keepers and `discard` for the rest; the user confirms or corrects each batch; apply each confirmed batch with `decide --batch`, then re-run `worksheet` so the note reflects it.
- [ ] **Step 7 (user): skim the note** (proposed keep, needs a decision, discard reasons) in Obsidian and edit any `File to` cell; agent re-runs `worksheet` to harvest the edits.
- [ ] **Step 8 (agent): build the import** from a fresh copy (repeat Step 3 first): `python3 -m scripts.bookmarks build-import --settings ... --bookmarks ...`. It refuses if the note has unharvested or invalid edits, or if any bookmark would be lost. Round-trip check before handing it over: parse the generated HTML and confirm every kept title and URL matches the input. Report the manifest, including `moved_since_decided` and `kept_no_twin`.
- [ ] **Step 9 (user): import on a workstation**, immediately after Step 8: first export a safety copy from the browser (Bookmark Manager → Export) into the cloud drive `config/bookmarks/`; then clear the bar, Other Bookmarks and Mobile Bookmarks; import `import_<date>.html`; confirm the folders sit in the bar (move them there if the browser put them in an "Imported" folder).
- [ ] **Step 10 (agent): verify** with a fresh copy: counts equal `manifest.after`; the tab folder is gone. Then the user closes the phone's tabs.
- [ ] **Step 11 (agent): record** a line in the vault daily log and the outcome (kept vs discarded counts) in the Bookmarks note summary.

## Out of scope for Pass 1 (Pass 2 plan)

- launchd weekly job on the always-on host, permission probe and fallback
- daily brief lines and ⚠️ failure lines
- snapshot retention and pruning
- the scheme checks report (loose links, depth, non-scheme folders, LAN IPs, Other Bookmarks, count drop)
- site → folder map learning
- reorganizing the existing ~245 bookmarks into the scheme (uses the same `worksheet` / `decide` / `build-import` tools)
- secondary browser mirror
