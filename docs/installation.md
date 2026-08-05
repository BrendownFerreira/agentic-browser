# Installation

## Prerequisites

- Python **3.10+** on `PATH` (`python` / `python3`)
- **Git** (only if installing from GitHub)
- Disk space for Playwright Chromium (~300MB)

## From a local clone (development)

```bash
git clone https://github.com/OWNER/agentic-browser.git
cd agentic-browser
```

**Windows**

```powershell
.\install\install.ps1 -Target all -From .
agentic-browser doctor
```

**macOS / Linux**

```bash
chmod +x install/install.sh bin/agentic-browser bin/ab
./install/install.sh --target all --from .
agentic-browser doctor
```

## From GitHub (end users)

Replace `OWNER` with the GitHub user or org that hosts the repo.

**Windows**

```powershell
irm https://raw.githubusercontent.com/OWNER/agentic-browser/main/install/install.ps1 | iex
```

Or clone + install:

```powershell
git clone https://github.com/OWNER/agentic-browser.git
cd agentic-browser
.\install\install.ps1 -Target all -From .
```

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/OWNER/agentic-browser/main/install/install.sh | bash
```

## Targets

| Flag | Effect |
|------|--------|
| `-Target all` / `--target all` | Install skill to all known agent dirs + CLI |
| `grok` | `~/.grok/skills/agentic-browser` |
| `claude` | `~/.claude/skills/agentic-browser` |
| `cursor` | `~/.cursor/skills/agentic-browser` |
| `codex` | `~/.codex/skills/agentic-browser` |
| `agents` | `~/.agents/skills/agentic-browser` |
| `cli` | CLI shims only |

Managed skill + metadata:

```text
~/.agentic-browser/skill/
~/.agentic-browser/install.json
```

## Updating

Re-run the installer against the repo (or GitHub URL). This overwrites the managed skill and agent skill copies.

```powershell
.\install\update.ps1 -RepoUrl https://github.com/OWNER/agentic-browser.git -Ref main
```

```bash
AGENTIC_BROWSER_REPO=https://github.com/OWNER/agentic-browser.git ./install/update.sh
```

## Uninstall

1. Delete skill dirs under `~/.grok/skills/agentic-browser`, `~/.claude/skills/...`, etc.  
2. Delete `~/.agentic-browser`  
3. Remove `~/.local/bin/agentic-browser` and `ab` (or `.cmd` on Windows)  
4. Optionally remove Playwright browsers: `python -m playwright uninstall`  

## Offline / air-gapped

1. Copy the repo onto the machine.  
2. Run installer with `-From .` / `--from .`.  
3. Pre-cache Chromium where Playwright expects it, or run `agentic-browser setup` once with network.
