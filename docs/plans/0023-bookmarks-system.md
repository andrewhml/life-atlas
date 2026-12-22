# Plan 0023: Bookmarks system: one organization, agent-assisted filing, surfaced in the daily brief

**Status:** In Progress
**Issue:** none
**Created:** 2026-10-28

---

## Intent

Bookmarks today are one flat bar of 27 top-level folders, with catch-all folders, duplicates, empty folders, past employers mixed with current clients, and stale self-hosted links. On top of that, the phone holds hundreds of open tabs that are really unfiled bookmarks. The user rarely opens any single bookmark daily; bookmarks are a reference shelf for clients, jobs, projects, shopping, gaming and the rest of life, and they change only occasionally.

The goals: the shelf is organized the way the private vault organizes life, looks the same in every browser, gets filed with an agent's help instead of by hand, and shows up where the user already looks every day (the vault's daily brief) instead of in a place that has to be remembered.

This is a **low-priority, low-infrastructure** system: one small weekly script on a host that already runs scheduled jobs. No new services, no browser extensions, no AI dependency inside the job.

This plan holds the **pattern**: the scheme, the flows and the job. It contains no bookmark data; the data lives in the cloud drive folder and the private vault.

## Goals

- One folder scheme, mirroring the vault's focus areas, used in every browser.
- New saves keep happening in the browser, wherever the user is. Phone saves count as inbox items.
- Agents can read every bookmark and propose (and record) where unfiled ones go.
- Agent decisions reach the browser in bulk through a generated import file; small trickles can be dragged by hand.
- A weekly unattended snapshot outside the browser.
- Anything that needs the user shows up as a one-line item in the daily brief.
- A one-time cleanup that reorganizes the existing bookmarks and triages the phone's open tabs, landing as a single import.

## Non-goals

- Two-way sync between browser brands. The secondary browser is a read-only mirror.
- A bookmark manager app, self-hosted service, or browser extension.
- AI calls inside the scheduled job. Agents do the judgment work when asked, in their normal sessions.
- One vault note per bookmark, or a vault Base over bookmarks.
- Committing any bookmark URL or title to this repo.

## Anti-goals (failure even if it technically works)

- The user has to remember a recurring step for the snapshot or the reminders to happen.
- Bookmark state lives in a place nobody visits (an isolated note with no path from the daily brief).
- Bookmarks are lost: an import wipes saves the job never saw, or a mass delete goes unnoticed.
- A broad macOS privacy grant (Full Disk Access to a terminal or a general interpreter).
- Deep nesting returns. Two levels is the ceiling.

## Constraints

- **Public repo.** No URLs, titles, client names or hostnames here.
- **The primary browser** runs on every device (workstations, phone, tablet) with its native sync. It is where saves happen and what the user browses. It is not required to be the authority on organization: the scheme is.
- **Secondary browser** (Chromium-family, on the primary workstation) is used mainly by agents driving the browser. One-way mirror.
- **macOS app-data protection:** on the primary workstation, other processes cannot read the browser's profile files. On the always-on host the profile `Bookmarks` file was readable over SSH on 2026-10-28, and the browser there is running and in the sync chain with the full set. A scheduled job may get different access than SSH; see the permission fallback.
- **Chromium native sync does not honor outside edits** to the profile `Bookmarks` file (they get overwritten or duplicated). Nothing in this system writes that file.
- **Weekly cadence** for the job.

## The organization scheme

```
Bookmarks Bar/
├── Inbox/        desktop saves land here; triaged with an agent's help
├── Work/
│   ├── <Business>/   the user's own consulting business
│   ├── <Client>/     one folder per active client
│   └── Career/       job search, career materials
├── Gaming/
├── Gear/
├── Maker/
├── Fun/
├── Household/    home, shopping, self-hosted services
├── Finance/
├── Health/
├── Travel/
├── Learning/
├── Tools/        general-purpose web utilities
└── Archive/      past employers, finished projects, retired services
Mobile Bookmarks/ the phone's inbox (the browser's default save location on mobile)
Other Bookmarks/  should stay empty
```

Rules:

1. **Two levels maximum.** Only `Work/` has subfolders; every other folder holds links only.
2. **No loose links at the top level of the bar.**
3. **Names match the vault.** Focus-area folders use the vault's area names; a client or business folder uses the exact name of its vault client/initiative note.
4. **Titles carry what subfolders used to.** In a flat folder, prefix the subject: `<Game>: <site>`, `<Brand>: <product>`. Short titles, no site taglines.
5. **No empty folders, no duplicate URLs.**
6. **Retire, don't delete.** Past employers and finished projects go to `Archive/`. Delete only dead or worthless links.
7. **Self-hosted services use their stable private (tailnet) names**, never raw LAN IPs or retired public hostnames.
8. **Browser-internal links** (`chrome://`, `brave://`) and bookmarklets (`javascript:`) live in `Tools/` and may not work in every browser.
9. **Two inboxes, one flow.** `Inbox/` (desktop) and `Mobile Bookmarks/` (phone) are both "unfiled" and are triaged together.
10. **Product pages are wishlist items in `Gear/`.** Keep one link per product (drop duplicate tabs of the same item); the user prunes the wishlist, not the agent.
11. **Videos are kept only when they are reference material** (a guide or tutorial worth returning to). Entertainment and news videos are discarded.
12. **Code repositories go to `Learning/`.**

Mapping from the vault's focus areas: Work → `Work/`; Travel, Health, Finance, Household, Learning → same-named folders; Personal → split into `Gaming/`, `Gear/`, `Maker/`, `Fun/`. `Inbox/`, `Tools/`, `Archive/` are utility folders.

## How it fits together

```mermaid
flowchart LR
    subgraph Devices["Primary browser, every device"]
        W[Workstations] --- P[Phone] --- T[Tablet]
    end
    Devices <-- "native sync" --> H["Primary browser on the always-on host"]
    H -- "read-only, weekly" --> J[Bookmarks job]
    J --> C["Cloud drive config/bookmarks/: weekly HTML + JSON snapshots"]
    J --> N["Vault Bookmarks note: inventory + filing worksheet"]
    J --> B["Vault daily brief: one line when action is needed"]
    A["Agent (when asked: 'file my bookmarks')"] -- "fills 'File to' decisions" --> N
    J -- "on demand: build import" --> I["import_<date>.html"]
    I -- "user imports on a workstation" --> Devices
    C -. "occasional manual import" .-> S["Secondary browser"]
```

## The vault side

**The Bookmarks note** (one note in the vault's Atlas notes, `maintained-by: claude`, linked under the Life Atlas map through its frontmatter so it appears in the maps):

- **Header:** last run, counts, and the check results.
- **Unfiled table** (Inbox + Mobile Bookmarks): `Key | Title | Site | Suggested folder | File to`.
  - `Key` is a short form of the bookmark's stable Chromium GUID, so decisions survive title changes.
  - `Suggested folder` comes from the site → folder map (below); "needs a home" when unknown.
  - `File to` is the decision column. Agents and the user fill it with a scheme folder, `discard`, or a new title after a `|`. Blank means undecided.
- **One table per folder** with every filed bookmark: `Key | Title | Link | Added`. Agents may also put a `File to` decision on a filed row to move or retitle it.
- **Includes every folder**, Health and Finance too, so it is a complete copy. URLs in the note drop query strings and fragments (they can carry share tokens); the cloud drive snapshots keep full URLs.
- **Regenerated each run, but decisions are never lost:** before rewriting, the job harvests every filled `File to` value into the decisions file (cloud drive `config/bookmarks/decisions.json`, keyed by GUID) and writes them back into the regenerated tables until they have been applied. A decision is cleared once the browser shows the bookmark where the decision put it.

**The daily brief.** The job appends one line under `## Updates` in that day's brief, following the vault's brief contract (one-liners, only what the user should know today, no activity narration):

- Something to do: `- HH:MM (Bookmarks) 14 unfiled (Inbox 6, phone 8), 2 scheme issues, 9 decisions ready to import. [[Bookmarks]]`
- Problem: `- HH:MM (Bookmarks) ⚠️ could not read the browser's bookmarks on the always-on host` or `⚠️ the host's browser has not synced in N days`.
- Quiet weeks (nothing unfiled, no issues, nothing to import) add no line.

Every run also appends one line to the day's agent log, per the vault's logging rule.

**Site → folder map.** The private settings file holds a map from site (registrable domain, optionally with a path prefix) to folder, seeded from where the existing bookmarks already live after the cleanup. Each run learns from bookmarks the user filed since the last run. Suggestions are a convenience; agents override them freely.

## The weekly job

Runs once a week on the always-on host as a user-level launchd agent, matching the host's existing scheduled jobs.

**Input:** the profile `Bookmarks` file (Chromium JSON), all three roots. Copied to a temp file before parsing. Read-only, always.

**Each run:**

1. Read the bookmarks and the previous snapshot.
2. Harvest `File to` decisions from the vault note into `decisions.json`; clear decisions the browser already reflects.
3. Write the snapshot to the cloud drive `config/bookmarks/`: `bookmarks_<YYYY-MM-DD>.html` (Netscape format, importable anywhere), `bookmarks_<YYYY-MM-DD>.json` (normalized), and `latest.html` / `latest.json`.
4. Run the checks.
5. Regenerate the vault note (with pending decisions written back).
6. Append the brief line if anything needs the user, and the log line.

**Retention:** last 12 weekly snapshots plus the first snapshot of each month for a year. The cloud drive's version history is a second net.

**Checks** (reported in the note; counts and the most important ones in the brief line; nothing auto-fixed):

- Loose links at the top level of the bar
- Folders nested deeper than the scheme allows, or top-level folders not in the scheme
- Empty folders, duplicate URLs
- Self-hosted links using raw LAN IPs or retired hostnames
- Anything in `Other Bookmarks/`
- Unfiled count (Inbox + Mobile) and the oldest unfiled item
- Count drop versus last week beyond a threshold (possible accidental mass delete; the previous snapshot is the restore point)

**Failure behavior:** never fail silently.

- Cannot read the profile file: exit non-zero, write a ⚠️ brief line.
- The host's browser has stopped receiving sync: ⚠️ brief line. Judge this from evidence that the browser is running and its sync data is fresh, not from the `Bookmarks` file's age (quiet weeks are normal). The builder picks the signal and threshold.

**Permission fallback (approved):** if the scheduled context cannot read the profile file, grant Full Disk Access on the always-on host to one single-purpose helper that only performs this read, not to a shell or general interpreter.

## Getting decisions into the browser: the import

On demand (the user or an agent asks for it after a filing session), the job runs in **build-import** mode on the always-on host:

1. Read the browser's bookmarks **fresh** and apply every pending decision in `decisions.json` to that tree: moves, retitles, discards. Saves the job has never seen are kept where they are, so nothing new is wiped.
2. Validate the result against the scheme and checks; refuse to produce a file that breaks a rule.
3. Write `import_<YYYY-MM-DD>.html` to the cloud drive `config/bookmarks/` with a short manifest: totals, number of moves/retitles/discards, and the expected link count after import.
4. Add a brief line that the import is ready.

The user then, on a workstation, soon after the file is built: exports a safety copy (or relies on the last snapshot), clears the bar, `Other Bookmarks` and `Mobile Bookmarks`, imports the file, and confirms the imported folders sit in the bar. Native sync carries it to every device. The next weekly run confirms the count matches the manifest and clears the applied decisions.

Small trickles (a few new saves) can skip the import: the user drags them where the `Suggested folder` / `File to` column says, and the next run clears them.

## One-time cleanup (including the phone's open tabs)

Done once, before the weekly job's first scheduled run.

1. **Back up.** Fresh HTML export from the primary browser into the cloud drive `config/bookmarks/` as the restore point.
2. **Get the phone's open tabs into a bookmark folder.** On the phone, long-press the tab-switcher button from a real page and choose "Add bookmarks for N tabs" (confirmed available on the user's phone, 2026-10-28), saving into a dated folder under `Mobile Bookmarks`. Fallback: on a workstation, History → tabs from other devices → open the phone's tabs → "Bookmark all tabs".
3. **Seed the worksheet.** Run the job once by hand so the note lists every existing bookmark plus every tab-dump link as unfiled, with suggestions.
4. **Agent triage.** An agent fills `File to` for everything: obvious discards first (exact duplicates, links already bookmarked, search-result pages, login and checkout pages, social feeds, tracking redirects), then a scheme folder and cleaned title for the rest. Uncertain items are left blank with a short reason so the user can decide quickly.
5. **User review.** The user reviews in the browser after the import, not in the vault note (decided 2026-10-28: a table of links is no help for judging bookmarks). The safety export before the import is the undo.
6. **Build and import** as above. Close the phone's tabs once the import has synced.
7. **Verify** on the always-on host: count matches the manifest; checks clean.

## Secondary browser mirror

Import `latest.html` into the secondary browser when its bookmarks need refreshing, replacing the previous import. Agents that need links should read the vault note instead.

## Decided

- Organization authority is the scheme; the browser is where saves happen; the vault note is the agents' working copy.
- Folders mirror the vault's focus areas, flattened to two levels; only `Work/` nests.
- `Mobile Bookmarks` is the phone's inbox.
- One weekly job on the always-on host; no services, no extensions, no AI inside the job.
- Agent filing happens in the vault note; decisions reach the browser through a generated import or by hand.
- Bookmark actions surface in the daily brief; failures too.
- The vault note includes every folder; query strings are stripped there.
- The vault note is the agents' surface. The user reviews and prunes bookmarks in the browser, not in the note (2026-10-28).
- Permission fallback: Full Disk Access to one single-purpose helper on the always-on host.

## Calls made by the planner (user can override)

- `Inbox/`, `Tools/`, `Archive/` as utility folders outside the vault areas.
- Retention: 12 weekly + monthly for a year.
- Decisions keyed by bookmark GUID and persisted in the cloud drive, not only in the note.
- The site → folder map learns from the user's own filing; no AI suggestions inside the job.
- Code in this repo (`scripts/bookmarks/`), run from the always-on host's clone; private settings (LAN ranges, retired hostnames, expected client folders, paths, site map) in the cloud drive `config/atlas/bookmarks.json` (JSON rather than YAML so the tooling needs only the Python standard library).
- Secondary browser refreshed by manual import.

## Left to the builder

- Language (the always-on host already runs Python jobs), launchd day and hour, log location.
- Exact Markdown layout of the note within the rules above, and how decisions are parsed back out.
- The sync-freshness signal and the thresholds (staleness, unfiled count, count drop).
- How build-import is triggered (a script flag run over SSH by an agent is enough).
- Whether import into an empty bar lands in the bar or an "Imported" folder in this browser, and the matching user instruction.

## Possible later add-on

If agents should move bookmarks directly instead of through the import, a Chromium bookmarks MCP that works through the browser's own bookmarks API (so moves sync) is the candidate. It needs an extension plus a local helper, so it is out of scope while this stays low priority.

## Open questions

- None blocking. The first build step is a one-off probe proving the scheduled launchd context can read the profile file and write to the cloud drive folder and the vault; the permission fallback covers a failure.
