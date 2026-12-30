# AI agent harness setup

Runbook for keeping several AI coding agents (Claude Code, Codex, Gemini through Antigravity, and Hermes) on the same rules and skills across personal Macs.

**How it fits together:**

- **The knowledge vault** holds the originals of the shared rules and skills, as notes the owner edits.
- **A private git repo** (call it `<your-github>/agent-harness`) holds the approved versions, plus scripts, hooks and Claude Code settings. `~/.claude/` on each Mac is a clone of it.
- **A script in that repo, `agent-harness`**, publishes from the vault to the repo after the owner confirms, and refreshes each agent's copies when that agent starts.
- **Copies, not symlinks.** Each agent reads plain files in its own folder, so a missing vault or a broken link can't stop it from starting.

Secrets are never in the vault or the repo. Per-machine state (sessions, history, caches, tokens) is ignored by git.

---

## 1. Set up a new Mac

You need: this repo cloned, SSH access to GitHub, and `brew` and `gh` installed.

**1. Clone the harness.** An existing `~/.claude/` is moved aside, not deleted:

```sh
ssh -T git@github.com   # should print "Hi <your-github>!"
[ -e ~/.claude ] && mv ~/.claude ~/.claude-before-clone-$(date -u +%Y%m%dT%H%M%SZ)
git clone git@github.com:<your-github>/agent-harness.git ~/.claude
```

**2. Install the apps** and, if the manifest lists any, the secrets:

```sh
brew bundle --file=<life-atlas>/environment/Brewfile
<life-atlas>/environment/setup-claude-secrets.sh ~/.claude/secrets-manifest.txt
```

**3. Sync the knowledge vault** to this Mac and wait for it to finish.

**4. Start each agent once and sign in:** `claude`, `codex`, `agy`, and `hermes` on the host that runs it. Each one creates its own config folder on first start.

**5. Turn on the harness**, naming the agents this Mac has:

```sh
~/.claude/scripts/agent-harness install --agents claude,codex,gemini
```

This backs up each agent's current rules and skills, puts the shared ones in place, and adds the launch commands to `~/.zshrc`. Open a new terminal afterwards.

**6. Trust the Codex startup hook.** Open `codex` once and accept it when asked.

**7. Let the sandboxed agents reach the vault.** These settings are per Mac and aren't synced. Use full paths; `~` isn't expanded:

- Codex, `~/.codex/config.toml`:

  ```toml
  [sandbox_workspace_write]
  writable_roots = ["/Users/<you>/<vault>"]
  ```

- Gemini, `~/.gemini/antigravity-cli/settings.json`:

  ```json
  { "permissions": { "allow": ["read_file(/Users/<you>/.claude/scripts)", "write_file(/Users/<you>/<vault>)"] } }
  ```

**8. Reinstall Claude Code plugins** from `~/.claude/plugins/installed_plugins.lock.json` (run each entry's `install_cmd`), and register MCP servers with `claude mcp add --scope user`. Neither is synced.

**9. Check it:**

```sh
~/.claude/scripts/agent-harness check
```

Then ask each agent "how do I change a working rule?". It should say to edit the vault note and wait for approval.

---

## 2. Day to day

Nothing to do. The `claude`, `codex`, `agy` and `hermes` commands refresh that agent before it starts. Sessions already open keep the version they started with.

### Change a rule or a shared skill

1. Edit it in the vault. Any agent can do this step.
2. Run `~/.claude/scripts/agent-harness approve`, read the changes, and type `yes`. Only the owner does this step.

Every Mac picks it up at each agent's next start. `approve --dry-run` shows the changes without publishing.

### Change a script, hook, or Claude Code setting

Make a pull request to the harness repo from a separate worktree. Running agents read `~/.claude`, so don't switch branches there:

```sh
git -C ~/.claude worktree add -b harness/<slug> ~/workspace/agent-harness-<slug> origin/main
```

### Add an agent to a Mac that is already set up

```sh
~/.claude/scripts/agent-harness install --agents hermes
```

### Skills for one project

They stay in that project's repo, in `.claude/skills/`. Codex and Gemini look in `.agents/skills`, so commit a link: `ln -s ../.claude/skills .agents/skills`.

---

## 3. When something is wrong

| What you see | What to do |
|---|---|
| "could not fetch the agent-harness repo, using the installed version" | Nothing. The Mac is offline and the agent starts on what is installed. |
| "was edited in place … Your version is saved" | The edit was made to a copy. Move it to the original in the vault, then approve it. |
| "was not started" | `~/.claude` has a conflict in the approved files. Run `cd ~/.claude && git status` and resolve it. |
| An agent must start right now | `command codex` (or `claude`, `agy`, `hermes`) skips the refresh once. |
| A bad rule or skill went out | Revert its pull request in the harness repo, then fix the text in the vault. |
| The harness itself is broken on one Mac | `agent-harness uninstall` puts the original files back. If that script is broken too: `bash ~/.config/agent-harness/original/harness-restore.sh`. |

`agent-harness check` lists copies that were edited or are behind, vault edits waiting for approval, and any check that could not be completed.

---

## 4. Repo layout

```
.
├── CLAUDE.md             # Claude Code's own instructions; imports the shared rules
├── agent-rules/          # generated: the shared rules, one file per agent
├── skills/               # generated from the vault, plus third-party skills
├── antigravity/plugins/  # the Gemini plugin
├── scripts/              # agent-harness and its helpers, with tests/
├── hooks/ commands/ agents/
├── settings.json         # Claude Code settings
├── plugins/installed_plugins.lock.json   # which plugins to install
├── secrets-manifest.txt  # Keychain item names, never values
└── .gitignore            # ignores everything, then allows the paths above
```

An allowlist `.gitignore` matters because agents write runtime state into the same folder:

```gitignore
*
!CLAUDE.md
!scripts/
!scripts/**
# ...one pair of lines per shared path
```

---

## 5. Secrets

The password manager holds the original of every secret. When an MCP server needs one at startup, it goes in the macOS Keychain as `claude-mcp-<server>-<credential>`, and a small wrapper script reads it when the server starts:

```sh
#!/usr/bin/env bash
set -euo pipefail
export NOTION_TOKEN="$(security find-generic-password -s claude-mcp-notion-token -a "$USER" -w)"
exec npx -y @notionhq/notion-mcp-server "$@"
```

Add the item's name to `secrets-manifest.txt`; `setup-claude-secrets.sh` then asks for any value that is missing on a Mac.

Before every commit to the harness repo:

```sh
rg -i 'token|secret|api[_-]?key|password|bearer|authorization' <changed files>
gitleaks protect --staged --redact
```

---

## 6. Start a harness from scratch

For someone building this pattern for the first time:

1. Back up `~/.claude/` and search it for secrets before running any git command.
2. `git init` in `~/.claude/`, add the allowlist `.gitignore`, and check that only the intended files are staged.
3. Run `gitleaks`, then commit and push to a private repo.
4. Move the rules every agent should follow into one shared file, and generate each agent's copy from it: `~/.codex/AGENTS.md` for Codex, a plugin rule for Antigravity, `~/.hermes/SOUL.md` for Hermes, and an `@import` in `CLAUDE.md` for Claude Code.
5. Refresh the copies when an agent starts, instead of with a scheduled job. Keep the last good version, so a failed refresh never stops an agent.

---

## Pointers

- Which agents exist and how they share memory: [`ai-setup.md`](./ai-setup.md)
- Secret setup script: [`setup-claude-secrets.sh`](./setup-claude-secrets.sh)
- Apps: [`Brewfile`](./Brewfile), [`apps-manual.md`](./apps-manual.md)
