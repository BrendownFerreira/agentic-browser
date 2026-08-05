# Agentic Browser

**Sandboxed Chromium for coding agents that don’t ship an in-app browser.**

Give Grok Build, Codex, Kimi, Claude Code, Cursor, OpenAI agents, and other CLI coding tools a real browser environment: navigate pages, inspect interactive elements, take screenshots for visual QA, read console and network logs, click and type through flows, run page JavaScript, and keep cookies after a human login — **without MCP**, without touching the user’s personal Chrome.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-yellow.svg)](https://www.python.org/downloads/)
[![Playwright](https://img.shields.io/badge/browser-Playwright%20Chromium-green.svg)](https://playwright.dev/)

---

## Why Agentic Browser?

| Problem | What this solves |
|--------|-------------------|
| Agent has **no native browser** (Grok Build, many CLIs) | Install a **skill + CLI** that owns a dedicated Chromium |
| MCP browser servers are heavy / token-hungry | **Skill-local scripts** — agent runs short CLI commands |
| You need **visual QA** on localhost | `snapshot` + `screenshot` + one-shot `qa` report |
| Login needs a human (SSO, 2FA, CAPTCHA) | **`auth`** opens a headed window, then saves cookies |
| You want the same tool on every agent stack | One installer → Grok, Claude, Cursor, Codex, Agents, CLI |

**Not** a remote browser SaaS. **Not** remote control of your daily Chrome.  
It is a **clean, agent-owned Chromium** (headless by default) that stops when the job ends.

---

## Who is this for?

- Developers using **coding agents** to build web UIs  
- Teams that want **agent-driven visual smoke tests** on `localhost`  
- Anyone on **Grok Build / Codex / Kimi / Cursor** without an embedded browser pane  
- Claude Code / OpenAI users who want a **portable fallback** skill (not tied to one vendor UI)

---

## Features

- **Background daemon** — multi-step control without relaunching Chromium every command  
- **Interactive snapshots** — stable `e1`, `e2`, … refs for clicks and fills  
- **Screenshots** — viewport or full page (agent vision-friendly paths)  
- **Console + network** — errors and failed requests for debugging  
- **`eval`** — run JavaScript in the page  
- **Cookie / storage persistence** — reuse auth across sessions  
- **Headed mode on demand** — only when the human must act  
- **`qa` one-shot** — open URL → snapshot → screenshot → logs → markdown report → stop  
- **No MCP required** — pure skill + Python CLI  

---

## Quick start

### Windows (PowerShell)

```powershell
# From a clone of this repo:
.\install\install.ps1 -Target all -From .

# Or after you publish to GitHub (replace OWNER):
# irm https://raw.githubusercontent.com/OWNER/agentic-browser/main/install/install.ps1 | iex
```

### macOS / Linux

```bash
./install/install.sh --target all --from .

# Or:
# curl -fsSL https://raw.githubusercontent.com/OWNER/agentic-browser/main/install/install.sh | bash
```

### First commands

```bash
agentic-browser doctor
agentic-browser qa https://example.com
agentic-browser start http://localhost:3000
agentic-browser snapshot
agentic-browser screenshot
agentic-browser stop
```

Short alias: `ab` (same CLI).

---

## Install targets (multi-agent)

The installer copies the skill into common agent skill directories and places CLI shims on your PATH:

| Target | Skill path |
|--------|------------|
| `grok` | `~/.grok/skills/agentic-browser` |
| `claude` | `~/.claude/skills/agentic-browser` |
| `cursor` | `~/.cursor/skills/agentic-browser` |
| `codex` | `~/.codex/skills/agentic-browser` |
| `agents` | `~/.agents/skills/agentic-browser` |
| `cli` | CLI only (`~/.local/bin`) |
| `all` | All of the above (**default**) |

Managed copy (source of truth for the CLI):

```text
~/.agentic-browser/skill/
~/.agentic-browser/sessions/   # runtime data (not in git)
```

```powershell
# Only Grok + CLI
.\install\install.ps1 -Target grok -From .

# Update from GitHub later
.\install\update.ps1 -RepoUrl https://github.com/OWNER/agentic-browser.git -Ref main
```

```bash
./install/install.sh --target claude --from .
./install/update.sh   # after OWNER is set in the script / env
```

---

## Agent usage (skill playbook)

Once installed, agents auto-discover `SKILL.md` (Grok, Claude Code, Cursor, etc.) or you invoke:

```text
/agentic-browser
```

Typical agent loop:

1. `agentic-browser start http://localhost:3000`  
2. `snapshot` → act on `eN` refs  
3. `screenshot` → read PNG for visual issues  
4. `console --level error` / `network --failed`  
5. `stop`  

One-shot:

```bash
agentic-browser qa http://localhost:3000
```

Human login:

```bash
agentic-browser auth http://localhost:3000/login
```

See [docs/installation.md](docs/installation.md), [docs/integrations.md](docs/integrations.md), and [skill/references/cli.md](skill/references/cli.md).

---

## How it works

```text
  Coding agent
       │
       ▼
  agentic-browser (CLI)
       │  JSON-over-TCP
       ▼
  daemon.py  ──►  Playwright Chromium (headless by default)
                       │
                       ├─ snapshot / click / fill / eval
                       ├─ screenshots/
                       └─ storage.json (cookies + localStorage)
```

- **Skill** = instructions + scripts agents already know how to run  
- **Daemon** = long-lived browser for free multi-step control  
- **Stop** = always save storage and tear down  

---

## Requirements

- **Python 3.10+**  
- **Git** (for install-from-GitHub)  
- Network once for `playwright install chromium`  

---

## Project layout

```text
agentic-browser/
  README.md
  LICENSE
  skill/                 # distributable agent skill
    SKILL.md
    scripts/ab.py        # CLI
    scripts/daemon.py    # background browser
    references/cli.md
  bin/                   # launchers for local/dev
  install/               # multi-agent installers
  docs/                  # installation & integrations
```

This repository is intentionally free of private agent config (no `.grok/`, no `AGENTS.md`, no local session dumps). Runtime state lives only under `~/.agentic-browser/`.

---

## Security notes

- Browser profile is **isolated** from your personal browser.  
- Prefer **headless** for automation; review headed sessions on untrusted sites.  
- Do not commit `~/.agentic-browser/` (cookies may contain secrets).  
- Not intended to bypass CAPTCHAs, paywalls, or site terms of service.  

---

## Roadmap

- [x] Headless daemon + snapshot/screenshot/console/network  
- [x] Auth / headed login + storage persistence  
- [x] One-shot `qa` reports  
- [x] Multi-agent install (Grok, Claude, Cursor, Codex, Agents)  
- [ ] Optional npm/winget packaging  
- [ ] CI smoke tests on Linux/macOS/Windows  

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). PRs welcome — keep the public surface **English**, skill-focused, and free of private agent harness files.

---

## License

[MIT](LICENSE)

---

## Keywords

`coding agent browser` · `agent skill playwright` · `visual QA AI` · `grok build browser` · `codex browser skill` · `claude code browser fallback` · `headless chromium agent` · `localhost UI testing agent` · `no MCP browser automation`
