---
name: agentic-browser
description: >
  Sandboxed Chromium browser for coding agents that lack a native in-app browser
  (Grok Build, Codex, Kimi, Claude Code fallback, Cursor, OpenAI agents, and more).
  Headless by default: navigate, snapshot interactive elements, screenshot for
  visual QA, read console and network, click/type via eN refs, run page JS,
  persist cookies after human login, open a headed window only when auth needs
  the user. No MCP required — skill-local Python CLI + background daemon.
  Use when testing UI, validating visuals, opening localhost, checking console
  errors, smoke-testing flows, screenshotting the app, or when native browser
  tools are missing. Triggers: /agentic-browser, browser test, visual QA,
  UI validation, screenshot page, console errors, agent browser.
argument-hint: "[start|qa|snapshot|screenshot|auth|stop] [url]"
compatibility: "Python 3.10+, Playwright Chromium (agentic-browser setup)"
metadata:
  short-description: "Sandboxed browser QA for coding agents (no MCP)"
  version: "0.1.0"
---

# Agentic Browser

**Skill-local sandboxed Chromium** for coding agents without a native in-app browser.

This is **not** the user's personal Chrome and **not** a remote cloud browser.
It is a separate Chromium process controlled by a small CLI. Prefer **headless**;
use **headed** only when a human must log in or click CAPTCHA.

## When to use

- Visual / UI validation of local apps (`localhost`, previews)
- Smoke-test click/fill flows and reason from results
- Console errors and failed network after code changes
- Screenshots + vision analysis of layout
- **Fallback** when the host agent has no native browser tool

Do **not** use for bulk scraping or bypassing security controls.

## Setup (once per machine)

```bash
# after install script, CLI is on PATH:
agentic-browser setup
agentic-browser doctor
```

If CLI is not installed, run from the skill:

```bash
python <skill>/scripts/ab.py setup
```

Resolve CLI once per session:

```text
AB = agentic-browser   # or: python <path-to-skill>/scripts/ab.py
```

## Hard rules

1. **Start** before acting; **stop** when done (saves cookies/storage).
2. Prefer **headless**. Headed only for human auth or when the user must watch.
3. After navigation / UI changes: `snapshot` and/or `screenshot`.
4. Interact with **`eN` refs from the latest snapshot** when possible.
5. After risky actions: `console --level error` and `network --failed`.
6. Always `stop` when the task ends — do not leave the daemon running.
7. Session files live under `~/.agentic-browser/` — never commit them.

## Fast path: one-shot QA

```bash
agentic-browser qa http://localhost:3000
```

Opens the URL, captures snapshot + full-page screenshot + console errors + failed
requests, writes a markdown report under `~/.agentic-browser/sessions/.../reports/`,
then stops the browser.

## Standard multi-step loop

```bash
agentic-browser start http://localhost:3000
agentic-browser snapshot
agentic-browser screenshot
agentic-browser console --level error
agentic-browser click e4
agentic-browser fill e2 "hello"
agentic-browser press Enter
agentic-browser snapshot
agentic-browser screenshot
agentic-browser stop
```

## Human authentication

```bash
agentic-browser auth http://localhost:3000/login
```

1. Headed Chromium opens  
2. User completes login / SSO / 2FA  
3. User presses Enter (or agent runs `auth-ready`)  
4. Storage saved; browser returns headless  

Reuse the same session name later to keep cookies.

## Command map

| Need | Command |
|------|---------|
| Install runtime | `setup` · `doctor` |
| One-shot report | `qa <url>` |
| Start / stop | `start [url]` · `stop` |
| Structure | `snapshot` |
| Pixels | `screenshot` · `screenshot --full` |
| Interact | `click e3` · `fill e1 "x"` · `type` · `press` |
| JS | `eval "document.title"` |
| Logs | `console --level error` · `network --failed` |
| Auth | `auth [url]` · `headed on\|off` |
| Cookies | `state save` · `state load` · `cookies list` |

Full CLI: `references/cli.md`

## Reporting to the user

Summarize:

1. Final URL / title  
2. Actions taken (refs/selectors)  
3. Visual findings from screenshots (read the PNG with vision tools)  
4. Console errors / failed requests  
5. Pass/fail vs the user's goal  
6. Paths to screenshots and QA reports  

## Fallback policy

1. If the host has a **working native in-app browser** → use that first.  
2. If native browser is missing or insufficient → **use this skill**.  
3. Do not add MCP browser servers when this skill is available unless the user asks.

## Failure recovery

| Symptom | Fix |
|---------|-----|
| No running session | `start` first |
| Daemon not ready | `setup` then `doctor` |
| Stale port | `stop`; remove `~/.agentic-browser/sessions/<name>/daemon.json`; `start` |
| Element missing | New `snapshot`; fresh `eN` |
| Needs login | `auth <url>` |
| Debug RPC | `AB_DEBUG=1` |
