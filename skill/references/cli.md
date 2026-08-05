# Agentic Browser CLI reference

```bash
agentic-browser <command> [args]
# short alias after install:
ab <command> [args]
# from repo / skill tree:
python skill/scripts/ab.py <command>
```

Session data: `~/.agentic-browser/sessions/<name>/`

## Lifecycle

| Command | Description |
|---------|-------------|
| `setup` | Install Playwright + Chromium |
| `doctor` | Health check |
| `version` | Print version |
| `start [url] [--headed]` | Start background daemon |
| `stop` | Save storage and exit daemon |
| `status` / `info` | URL, title, flags |

## Navigation & interaction

| Command | Description |
|---------|-------------|
| `goto <url>` | Navigate |
| `back` / `forward` / `reload` | History |
| `click <target>` | Click `eN`, CSS, `text=…`, `role=button[name=…]` |
| `fill <target> <text>` | Fill input |
| `type <text> [--target]` | Keyboard type |
| `press <key>` | Key press |
| `hover` / `check` / `uncheck` / `select` | Other actions |
| `wait --ms N` / `--selector` / `--text` / `--url` | Wait |

## Observation

| Command | Description |
|---------|-------------|
| `snapshot` | Interactive elements + `eN` refs |
| `screenshot [--full] [--path]` | PNG |
| `console [--level error]` | Console logs |
| `network [--failed]` | Network log |
| `text` / `content` | Body text / HTML |
| `eval <js>` | Run JavaScript |
| `qa <url>` | One-shot QA report + stop |

## Auth & storage

| Command | Description |
|---------|-------------|
| `auth [url]` | Headed login; save cookies |
| `auth-ready` | Signal login done (no stdin) |
| `headed on\|off` | Toggle window (keeps storage) |
| `cookies list\|save\|load\|clear` | Cookies |
| `state save\|load` | Full storage_state |

## Global flags

- `-s NAME` — session (default `default`)
- `--json` — machine-readable output
