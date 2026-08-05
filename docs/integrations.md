# Agent integrations

Agentic Browser is distributed as an **Agent Skill** (`skill/SKILL.md` + scripts). Installers place it where popular coding agents auto-load skills.

## Grok Build (xAI)

- Path: `~/.grok/skills/agentic-browser/`
- Invoke: `/agentic-browser` or natural language (“screenshot localhost”, “visual QA”)
- Install: `.\install\install.ps1 -Target grok` or `--target grok`

Grok discovers user skills under `~/.grok/skills` and project skills under `.grok/skills`. Prefer the **user** install for a global tool.

## Claude Code

- Path: `~/.claude/skills/agentic-browser/`
- Works as a portable **fallback** when the Desktop in-app browser is unavailable, or on CLI-only hosts
- Install: `--target claude`

## Cursor

- Path: `~/.cursor/skills/agentic-browser/`
- Install: `--target cursor`

## OpenAI Codex / coding agents

- Path: `~/.codex/skills/agentic-browser/` and/or `~/.agents/skills/agentic-browser/`
- Install: `--target codex` and/or `--target agents`

If your Codex build only reads project-local skills, copy or symlink:

```text
.agents/skills/agentic-browser  →  ~/.agentic-browser/skill
```

## Kimi and other skill-compatible agents

Most skill hosts scan one of:

- `~/.agents/skills/`
- `~/.claude/skills/`
- Project `.agents/skills/` / `.claude/skills/`

Use `--target agents` or `--target all`, then confirm the host’s skill directory in its docs.

## CLI-only (any agent with shell access)

```bash
agentic-browser setup
agentic-browser qa http://localhost:3000
```

Any agent that can run shell commands can use the CLI without loading `SKILL.md`. The skill file improves **when** and **how** the model chooses commands.

## Native browser first

If the host already has a working **in-app browser** (e.g. Claude Code Desktop), prefer that for interactive UI work. Use Agentic Browser as:

1. Primary tool on hosts without native browser  
2. Fallback when native tools fail  
3. Headless CI-style `qa` reports  

## No MCP by default

This project intentionally avoids MCP server setup. If you already run Playwright MCP, you do not need both for the same task—pick one to avoid duplicate context cost.
