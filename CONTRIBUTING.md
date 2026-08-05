# Contributing

Thanks for helping improve **Agentic Browser**.

## Principles

1. **English only** in code, docs, commits, and skill text (public surface).  
2. **No agent-harness pollution** — never commit `.grok/`, `AGENTS.md`, `.agents/`, session dumps, or cookies.  
3. **Skill-first** — keep `skill/SKILL.md` actionable for models; put long docs under `docs/`.  
4. **No MCP requirement** for the default path.  
5. Prefer small, reviewable PRs.

## Dev setup

```bash
python -m pip install -r skill/scripts/requirements.txt
python -m playwright install chromium
python skill/scripts/ab.py doctor
python skill/scripts/ab.py qa https://example.com
```

## Layout

| Path | Purpose |
|------|---------|
| `skill/` | What installers copy into agent skill directories |
| `skill/scripts/` | CLI + daemon |
| `install/` | Multi-platform installers |
| `docs/` | Human documentation |
| `bin/` | Dev launchers |

## Version

Bump `VERSION` in `skill/scripts/ab.py` and `daemon.py`, and `metadata.version` in `SKILL.md`, in the same PR.

## Testing checklist

- [ ] `ab.py doctor` passes  
- [ ] `ab.py qa https://example.com` writes a report and exits cleanly  
- [ ] `start` → `snapshot` → `click` → `stop` works  
- [ ] Installer dry-run from a clean temp profile (optional)
