# 🔖 Bookmarks

Strategy for browser bookmarks across devices. Full design and reasoning: [plan 0023](../docs/plans/0023-bookmarks-system.md). Tooling: [`scripts/bookmarks/`](../scripts/bookmarks/README.md).

---

## 🎯 Approach

- **Save in the browser, anywhere.** The primary browser and its native sync stay the live surface on every device. The phone's default save location (Mobile Bookmarks) is the mobile inbox.
- **The scheme is the authority, not the browser.** Folders mirror the private vault's focus areas, so a bookmark folder and its vault note share a name.
- **Agents help file.** Unfiled bookmarks are listed in one vault note with a `File to` column; an agent proposes decisions, the user adjusts, and a generated import file carries them back into the browser in one step.
- **A copy outside the browser** keeps itself current (weekly snapshot on an always-on host) and surfaces anything needing attention in the vault's daily brief.
- **Low infrastructure.** No extensions, no bookmark service, no AI inside the scheduled job.

---

## 📂 Organization

```
Bookmarks Bar/
├── Inbox/        desktop saves; triaged with an agent
├── Work/
│   ├── <Business>/
│   ├── <Client>/   one per active client
│   └── Career/
├── Gaming/  Gear/  Maker/  Fun/
├── Household/    home, shopping, self-hosted services
├── Finance/  Health/  Travel/  Learning/
├── Tools/        general-purpose utilities
└── Archive/      past employers, finished projects
Mobile Bookmarks/ the phone's inbox
```

Rules: two levels maximum (only `Work/` nests); no loose links on the bar; folder names match the vault; titles carry what subfolders used to (`<Game>: <site>`); no empty folders or duplicates; retire to `Archive/` rather than delete; self-hosted services use their stable private names, never LAN IPs.

---

## 🔁 Flows

| Flow | How |
|---|---|
| New save | Save in the browser; it lands in `Inbox/` or Mobile Bookmarks |
| Filing | Ask an agent to "file my bookmarks"; it fills `File to` in the vault note; small batches can be dragged by hand |
| Bulk changes | Build an import from a fresh read with the decisions applied; clear and import on a workstation; native sync spreads it |
| Backup | Weekly snapshot (HTML + JSON) in the cloud drive `config/bookmarks/` |
| Secondary browser | Import the latest snapshot when it needs refreshing |

---

## 🔧 Reference implementation

- Primary browser: Brave (desktop + mobile), Brave Sync
- Secondary browser: Chrome, used by agents
- Snapshots, decisions, imports: `~/Atlas/config/bookmarks/`
- Settings: `~/Atlas/config/atlas/bookmarks.json`
- Vault note and brief lines: the private vault (Metis)

---

## 📝 Notes

- This repo does **not** hold bookmark data.
- "Bookmarks well organized and easily ported" is a project completion criterion; track via `area/bookmarks` GitHub issues.
