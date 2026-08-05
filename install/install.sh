#!/usr/bin/env bash
# Agentic Browser — multi-platform skill installer (Unix/macOS/Linux)
set -euo pipefail

REPO_URL_DEFAULT="https://github.com/BrendownFerreira/agentic-browser.git"
SKILL_NAME="agentic-browser"
VERSION_TAG="${AGENTIC_BROWSER_REF:-main}"

usage() {
  cat <<'EOF'
Agentic Browser installer

Usage:
  curl -fsSL https://raw.githubusercontent.com/BrendownFerreira/agentic-browser/main/install/install.sh | bash
  ./install/install.sh [--target all|grok|claude|cursor|codex|agents|cli] [--from DIR|URL] [--ref REF]

Targets (skills directories):
  grok     ~/.grok/skills/agentic-browser
  claude   ~/.claude/skills/agentic-browser
  cursor   ~/.cursor/skills/agentic-browser
  codex    ~/.codex/skills/agentic-browser
  agents   ~/.agents/skills/agentic-browser
  cli      CLI shims only (~/.local/bin)
  all      all of the above (default)

Also installs a managed copy at ~/.agentic-browser/skill and CLI launchers.
EOF
}

TARGET="all"
FROM=""
REF="$VERSION_TAG"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --from) FROM="$2"; shift 2 ;;
    --ref) REF="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown arg: $1"; usage; exit 1 ;;
  esac
done

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing: $1"; exit 1; }; }
need python3
need git

WORKDIR="$(mktemp -d)"
cleanup() { rm -rf "$WORKDIR"; }
trap cleanup EXIT

resolve_source() {
  if [[ -n "$FROM" && -d "$FROM" ]]; then
    echo "$FROM"
    return
  fi
  if [[ -n "$FROM" ]]; then
    git clone --depth 1 --branch "$REF" "$FROM" "$WORKDIR/repo" 2>/dev/null \
      || git clone --depth 1 "$FROM" "$WORKDIR/repo"
    echo "$WORKDIR/repo"
    return
  fi
  # running from a clone
  local here
  here="$(cd "$(dirname "$0")/.." && pwd)"
  if [[ -f "$here/skill/SKILL.md" ]]; then
    echo "$here"
    return
  fi
  git clone --depth 1 --branch "$REF" "$REPO_URL_DEFAULT" "$WORKDIR/repo" 2>/dev/null \
    || git clone --depth 1 "$REPO_URL_DEFAULT" "$WORKDIR/repo"
  echo "$WORKDIR/repo"
}

SRC="$(resolve_source)"
if [[ ! -f "$SRC/skill/SKILL.md" ]]; then
  echo "No skill/SKILL.md in $SRC"
  exit 1
fi

MANAGED="${HOME}/.agentic-browser"
mkdir -p "$MANAGED"
rm -rf "$MANAGED/skill"
cp -R "$SRC/skill" "$MANAGED/skill"
# pin install meta
cat > "$MANAGED/install.json" <<EOF
{
  "skill": "$SKILL_NAME",
  "ref": "$REF",
  "source": "$SRC",
  "installed_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF

install_skill_dir() {
  local dest="$1"
  mkdir -p "$(dirname "$dest")"
  rm -rf "$dest"
  cp -R "$MANAGED/skill" "$dest"
  echo "  skill → $dest"
}

install_cli() {
  local bindir="${HOME}/.local/bin"
  mkdir -p "$bindir"
  cat > "$bindir/agentic-browser" <<'SH'
#!/usr/bin/env bash
exec python3 "${HOME}/.agentic-browser/skill/scripts/ab.py" "$@"
SH
  cat > "$bindir/ab" <<'SH'
#!/usr/bin/env bash
exec "${HOME}/.local/bin/agentic-browser" "$@"
SH
  chmod +x "$bindir/agentic-browser" "$bindir/ab"
  echo "  cli  → $bindir/agentic-browser (+ ab)"
  case ":$PATH:" in
    *":$bindir:"*) ;;
    *) echo "  note: add $bindir to PATH if needed" ;;
  esac
}

echo "Installing Agentic Browser ($REF) ..."
case "$TARGET" in
  all)
    install_skill_dir "${HOME}/.grok/skills/${SKILL_NAME}"
    install_skill_dir "${HOME}/.claude/skills/${SKILL_NAME}"
    install_skill_dir "${HOME}/.cursor/skills/${SKILL_NAME}"
    install_skill_dir "${HOME}/.codex/skills/${SKILL_NAME}"
    install_skill_dir "${HOME}/.agents/skills/${SKILL_NAME}"
    install_cli
    ;;
  grok)   install_skill_dir "${HOME}/.grok/skills/${SKILL_NAME}"; install_cli ;;
  claude) install_skill_dir "${HOME}/.claude/skills/${SKILL_NAME}"; install_cli ;;
  cursor) install_skill_dir "${HOME}/.cursor/skills/${SKILL_NAME}"; install_cli ;;
  codex)  install_skill_dir "${HOME}/.codex/skills/${SKILL_NAME}"; install_cli ;;
  agents) install_skill_dir "${HOME}/.agents/skills/${SKILL_NAME}"; install_cli ;;
  cli)    install_cli ;;
  *) echo "Unknown target: $TARGET"; exit 1 ;;
esac

echo "Installing Playwright runtime ..."
python3 "$MANAGED/skill/scripts/ab.py" setup

echo ""
echo "Done. Try:"
echo "  agentic-browser doctor"
echo "  agentic-browser qa https://example.com"
echo "Update later: re-run this installer or: agentic-browser-update (see docs)"
